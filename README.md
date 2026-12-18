# Wi-Lab

Wi-Lab turns a Linux machine with multiple USB Wi-Fi antennas into a shared, API-controlled access point lab. Each antenna can be **reserved** by a user for a configurable time window, used to spin up an isolated access point with its own SSID, channel, DHCP range and optional Internet access, then released for the next user. Everything is driven through a REST API (FastAPI + Swagger UI) and a companion Angular web frontend.

Typical use-cases: automated wireless testing, RF and antenna benchmarking, classroom labs, CI pipelines that need on-demand Wi-Fi access points.

---

## How It Works

1. **Antennas.** Wi-Lab finds each antenna that supports AP mode and manages each antenna
   separately. `config.yaml` can give an antenna a display name.
2. **Reservations.** Before you use an antenna, reserve it through the API, for a limited time or
   without a limit. The reservation ID has 8 hexadecimal characters.
   - `GET /api/v2/antennas` shows the ID to each API client with the token.
   - When the reservation expires, Wi-Lab stops the access point.
   - Wi-Lab gives the antenna to a new reservation only after a successful cleanup. If the cleanup
     fails, Wi-Lab holds the antenna and does the cleanup again. The other free antennas stay
     available.
3. **One access point on each antenna.** During the reservation, the API creates the access point
   (`hostapd`) with its DHCP server (`dnsmasq`). It also sets the Internet access on or off
   (`iptables` NAT). The TX power level is set only at the create, and it is not stable.
4. **Web UI.** An Angular application shows each antenna as a card, with its interface, its total
   reserved time and its state. In the browser, you can reserve an antenna and create and monitor
   an access point.
   - The card of an antenna that a different user reserved shows its access point in grey,
     without the password and without buttons.
   - You type the token in a login dialog.
5. **API.** Each operation is available below `/api/v2/`. Swagger UI is at
   `http://<host>:8080/docs`. Use the API for scripts, client libraries and CI.

---

## Requirements

| Category | Requirement |
|----------|-------------|
| **OS** | Ubuntu Server 25.04 or newer. The installer stops on a different system. Tested on Ubuntu Server 26.04.1 LTS (kernel 7.0.0-44-generic). systemd-networkd (netplan) must manage the host network. |
| **NetworkManager** | Not installed, or disabled and masked. The installer finds it and offers to disable it. If NetworkManager manages the host network, the installer does not disable it. |
| **wpa_supplicant** | Wi-Lab does not use it. If the host does not use it as a Wi-Fi client, the installer offers to disable and mask it. |
| **Hardware** | One or more USB Wi-Fi antennas that support AP mode (`iw list \| grep AP`). |
| **Network** | An Ethernet interface with Internet access, for the NAT uplink. |
| **Docker** | Docker must be installed and its daemon must run. The installer uses it to build the web UI. The installer does not install Docker. |
| **RAM** | 2 GB or more. |

The installer installs all the system packages (hostapd, dnsmasq, iptables, iw, python3 and the
others).

**Why only Ubuntu.** Wi-Lab uses these parts of Ubuntu Server:

- the `apt` packages;
- systemd-networkd with netplan;
- the unattended security upgrades with needrestart.

The installer excludes Wi-Lab from needrestart. Thus an upgrade does not restart Wi-Lab and does
not stop the access points. `GET /status` shows `service.restart_required` instead. Other
distributions are not tested and not supported.

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/caporalesimone/wi-lab
cd wi-lab

# 2. Copy and edit the configuration
cp config.example.yaml config.yaml
nano config.yaml          # set auth_token, customize_antennas[] (interface, display_name, enable_dfs_channels), dhcp_base_network, dns_server

# 3. Install (it checks the YAML syntax of config.yaml, makes the venv, installs the packages, builds the web UI and enables the systemd service)
sudo bash install.sh
```

After the installation, Wi-Lab listens on port **8080**. It starts again after each reboot.
Open `http://<host>:8080` for the web UI, or `http://<host>:8080/docs` for Swagger UI.

The retry rules are in the [API client guide](docs/api/4.2.0/api-client-guide-4.2.0.md). The
automatic USB reset is in [Architecture](docs/architecture.md).

**Upgrade.** Run `git pull`, then run `sudo bash install.sh` again. The second run installs the
Python packages of `requirements.lock` in the venv that exists, and restarts the service. A
restart stops the access points. Thus, if access points run, the installer asks first.

**Uninstall.** This command also removes the systemd service:

```bash
sudo bash uninstall.sh
```

---

## Configuration

The file is `config.yaml`. Make it from a copy of `config.example.yaml`.

Each setting is necessary. If a setting is missing, the service does not start. These are the
exceptions:

- You can omit `hostapd_debug_dir` (diagnostics), the `customize_antennas` section,
  `watchdog.drivers` and `access_point_start.drivers`.
- `protected_commands_password` and `cors_origins` can be `null`. Then their function is off.

`config.example.yaml` tells the meaning of each setting.

To check the configuration, run `python main.py --validate-config --config config.yaml`. This
command does not start the service and does not examine the antennas.

- It uses the same rules as the start of the service. Thus, if it accepts a file, the service
  can start with that file.
- If it finds an error, its exit code is 1.
- Its warnings tell the settings that the service ignores, and the example token. It does not
  show the secrets.

`log_level` sets what the journal keeps:

| Value | The journal keeps |
|---|---|
| `DEBUG` | All the lines, also the successful reads (for example the polling of `GET /status`). |
| `INFO` (recommended) | The history: access points, reservations, and each request that changes something or fails. |
| `WARNING` | The errors, and the failures that Wi-Lab repaired. |
| `ERROR` | Only what a person must repair. |

At each level, `journalctl -u wi-lab -p err` (or `-p warning`) shows only the most important
lines.

```yaml
log_level: "INFO"                       # DEBUG, INFO (recommended), WARNING or ERROR: see above
auth_token: "change-me"                 # Bearer token for the API
protected_commands_password: "change-me" # Maintenance operations; null disables them
api_port: 8080
captive_portal_port: 8081               # portal page on the gateway of each access point (not 80, not api_port)
cors_origins: null                      # or a list of trusted origins of the web UI

# Reservation limits
max_timeout: 86400                      # 24 h
min_timeout: 60                         # 1 min (the minimum value is 10 s)
allow_unlimited_reservation: false      # permits duration_seconds=0
antenna_selection: least_reserved      # sequential | round_robin | least_reserved | random

# Network
dhcp_base_network: "192.168.120.0/24"   # first subnet for the access points
upstream_interface: "auto"
dns_server: "208.67.222.222"            # DNS server that DHCP gives to the clients
country_code: "IT"                      # Wi-Fi regulatory domain
# hostapd_debug_dir: "/var/log/wilab/hostapd"   # optional: reports of the failed hostapd starts

# Watchdog: the number of repairs of an antenna before its quarantine
watchdog:
  ap_restores:   {limit: 3, window_minutes: 60}
  dhcp_restarts: {limit: 3, window_minutes: 60}

# Maximum time to start an access point; a driver can have its own limits (both are necessary)
access_point_start:
  ready_seconds: 10
  dfs_ready_seconds: 75
  # drivers:
  #   rtw88_8822bu:
  #     ready_seconds: 30
  #     dfs_ready_seconds: 90

# Optional names and DFS channels; Wi-Lab finds each antenna that supports AP mode
customize_antennas:
  - interface: "wlxbc071dc527d6"
    display_name: "bench-antenna-1"
  - interface: "wlx7820512451b4"
    display_name: "bench-antenna-2"
    enable_dfs_channels: true           # optional, default false: offer the DFS channels (5 GHz 52-144)
                                        # if the driver can do the radar check (docs/architecture.md)
```

**Antennas.** Wi-Lab finds the antennas (USB or internal) and manages each one that supports AP
mode. It does not use the upstream interface or an interface with a default route.

- `customize_antennas` gives display names. An antenna that is not in the list shows its interface
  name.
- `enable_dfs_channels: true` (default `false`) lets the antenna offer the DFS channels (5 GHz 52
  to 144), if its driver can do the radar check. Before the access point starts on a DFS channel,
  the radar check takes approximately one minute.
- `disable: true` on an entry keeps that antenna out of Wi-Lab. Then `display_name` is optional.
- If an antenna of the list is missing, the service starts.
- Wi-Lab can reset the USB port of a USB antenna after repeated radio failures
  ([Architecture](docs/architecture.md#8-quarantine-and-automatic-usb-recovery)).

The service starts without antennas. A discovery thread adds them while the service runs: an
antenna that you connect later is added in approximately 30 s, without a restart. The scan
intervals, the removal of an antenna that goes away and the effect of `config.yaml` changes are in
[Architecture](docs/architecture.md#discovery-service).

Wi-Lab does not use a `/24` subnet that overlaps the host network.

To share the API documents offline, run `python scripts/export_api_docs.py --out api-docs`
([readme-dev.md](docs/readme-dev.md#documentation)).

---

## Service Management

The **Makefile** has all the commands. Run `make` without arguments to show all the targets. The
table of the targets is in [docs/readme-dev.md](docs/readme-dev.md#make-targets). The checks
before a commit are in [docs/readme-dev.md](docs/readme-dev.md#before-a-commit).

---

## API Example

Each request needs the header `Authorization: Bearer <auth_token>`. The rules for an API client
(retries, errors, polling) are in the
[API client guide](docs/api/4.2.0/api-client-guide-4.2.0.md).

```bash
# 1. Reserve an antenna for 15 minutes (900 seconds)
curl -X POST http://localhost:8080/api/v2/reservations \
  -H "Authorization: Bearer change-me" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"duration_seconds": 900, "interface": null}'

# The header Idempotency-Key is necessary: a new value for each new reservation.
# If the answer is lost, send the same request again with the same key.

# Response:
# {
#   "reservation_id": "a1b2c3d4",
#   "display_name": "bench-antenna-1",
#   "interface": "wlxbc071dc527d6",
#   "expires_at": "2026-04-16T15:15:00Z",
#   "expires_in": 900
# }

# 2. Create an access point on the reserved antenna (asynchronous: the answer is 202, "state": "starting")
curl -X POST http://localhost:8080/api/v2/access-point/a1b2c3d4 \
  -H "Authorization: Bearer change-me" \
  -H "Content-Type: application/json" \
  -d '{"radio": {"band": "2.4ghz", "channel": 6, "channel_width": 20, "wifi_generation": 4,
                 "enable_generation_fallback": true, "enable_ht_vht_capab": true, "tx_power_level": 4},
       "wifi": {"ssid": "TestNetwork", "hidden": false,
                "security": {"encryption": "wpa2", "password": "mypassword"}},
       "internet": {"enabled": true},
       "captive_portal": {"enabled": false}}'

# 3. Read the access point each 1 s to 2 s, until "state" is not "starting" ("active": the access point runs)
curl http://localhost:8080/api/v2/access-point/a1b2c3d4 \
  -H "Authorization: Bearer change-me"

# 4. Release the reservation at the end (this also stops the access point)
curl -X DELETE http://localhost:8080/api/v2/reservations/a1b2c3d4 \
  -H "Authorization: Bearer change-me"
```

The full reference of the operations is in **Swagger UI** at `http://<host>:8080/docs` and in
**ReDoc** at `http://<host>:8080/redoc`.

---

## Documentation

The `docs/` folder has these documents:

| Document | Topic |
|----------|-------|
| [4.x/4.x-implemented.md](docs/4.x/4.x-implemented.md) | What entered each 4.x release, one document for each activity |
| [api/](docs/api/) | The API documents, one folder for each version. A folder has the API reference, the API client guide and `changelog-api.md` (the changes of the API since the previous version) |
| [api-4.2.0.md](docs/api/4.2.0/api-4.2.0.md) | API reference: each parameter and body field of each operation (requirement, default, values, rules), and each field of its answer |
| [api-client-guide-4.2.0.md](docs/api/4.2.0/api-client-guide-4.2.0.md) | API client guide: the simple procedure (reserve, create an access point, Internet on and off), then all the rules: retries, errors, Swagger UI |
| [architecture.md](docs/architecture.md) | Backend architecture, threads, start of an access point, recovery, manual recovery of an antenna |
| Swagger UI (`/docs`) | API reference, generated from the code. See [section 17 of the API client guide](docs/api/4.2.0/api-client-guide-4.2.0.md#17-swagger-ui-and-the-openapi-schema) |
| [error-codes.md](docs/error-codes.md) | Each API error code (`detail.code`), its HTTP status and the action of the API client |
| [networking.md](docs/networking.md) | Subnets, iptables, NAT |
| [qos.md](docs/qos.md) | QoS profiles (experimental): catalogue, playback modes, API |
| [unit-testing.md](docs/unit-testing.md) | Structure of the unit tests and use of pytest |
| [e2e-testing.md](docs/e2e-testing.md) | End-to-end tests on the service that runs, with real antennas |
| [troubleshooting.md](docs/troubleshooting.md) | Frequent problems, diagnostic commands, debug |
| [readme-dev.md](docs/readme-dev.md) | Development environment and contribution procedure |

---

## Troubleshooting

[docs/troubleshooting.md](docs/troubleshooting.md) has the frequent problems (antennas that do
not work, subnet conflicts, failures of the service, API errors) and the diagnostic commands.

---

## Tested Hardware

| Commercial Name | Chipset | Driver | Driver Version | Kernel Version | OS | AP Mode |
|-----------------|---------|--------|----------------|----------------|----|---------|
| BrosTrend AXE3000 | MediaTek MT7921U | mt7921u | FW ____010000 | 7.0.0-15-generic | Ubuntu 26.04 LTS | ✅ Works |
| TP-Link Archer T3U Plus | Realtek RTL8822BU | rtw88_8822bu | FW 30.20.0 | 7.0.0-15-generic | Ubuntu 26.04 LTS | ❌ Does not work (no beacon TX) |

> **Note:** In AP mode, the Realtek RTL8822BU with the kernel driver `rtw88_8822bu` does not
> transmit beacons. The firmware reports `failed to get tx report from firmware`. This is a
> [known upstream issue](https://github.com/lwfinger/rtw88/issues/241). Use a MediaTek antenna for
> a reliable access point.

---

## License

MIT. See [LICENSE](LICENSE).
