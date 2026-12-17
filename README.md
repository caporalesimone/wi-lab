# Wi-Lab

Wi-Lab turns a Linux machine with multiple USB WiFi adapters into a shared, API-controlled Access Point lab. Each physical WiFi interface can be **reserved** by a user for a configurable time window, used to spin up an isolated AP with its own SSID, channel, DHCP range, and optional Internet access, then released for the next user. Everything is driven through a REST API (FastAPI + Swagger UI) and a companion Angular web frontend.

Typical use-cases: automated wireless testing, RF/antenna benchmarking, classroom labs, CI pipelines that need on-demand WiFi networks.

---

## How It Works

1. **Multiple WiFi interfaces** — every AP-capable adapter is discovered automatically (`config.yaml` can give it a display name) and managed independently.
2. **Reservation system** — before touching an interface you acquire a time-limited (or unlimited) reservation token via the API. The reservation ID is an 8-char hex string. `GET /api/v2/antennas` shows it to every API client with the token. When the reservation expires, Wi-Lab stops the access point. A device is not reassigned until cleanup succeeds. If cleanup fails, the device stays held for retry; other free devices remain available.
3. **One AP per interface** — while reserved, you can create a WiFi network (hostapd), configure DHCP (dnsmasq), and enable or disable Internet (iptables NAT) — all via REST calls. The TX power level is set only in the create, and it is not stable.
4. **Web frontend** — an Angular SPA shows every antenna as a card with its interface, total reserved time and state. You can reserve, configure and monitor access points from the browser. The card of an antenna that a different user reserved shows its access point in grey, without the password and without buttons. The auth token is entered at runtime via a login dialog.
5. **Web API** — every operation is also available programmatically (`/api/v2/…`), with full Swagger UI at `http://<host>:8080/docs`. Useful for scripting, SDKs, or CI integration.

---

## Requirements

| Category | Requirement |
|----------|-------------|
| **OS** | **Ubuntu Server 25.04 or newer is required**; the installer stops on any other system. Tested on Ubuntu Server 26.04.1 LTS (kernel 7.0.0-44-generic). The host network must be managed by systemd-networkd (netplan). |
| **NetworkManager** | Must not be installed, or must be disabled and masked. The installer detects it and offers to disable it; it never does so if NetworkManager manages the host's network. |
| **wpa_supplicant** | Not used by Wi-Lab. The installer offers to disable and mask it when the host does not use it as a Wi-Fi client. |
| **Hardware** | One or more USB WiFi adapters with AP-mode support (`iw list \| grep AP`) |
| **Network** | Ethernet interface with Internet access (for NAT uplink) |
| **Docker** | Docker must be installed and its daemon must run. The installer uses it to build the frontend. The installer does not install it. |
| **RAM** | 2 GB+ |

All system packages (hostapd, dnsmasq, iptables, iw, python3 …) are installed automatically by the installer.

**Why Ubuntu only.** Wi-Lab relies on what Ubuntu Server provides: `apt` packages, systemd-networkd
with netplan, and its unattended security upgrades with needrestart, from which the installer
excludes Wi-Lab so that an upgrade never restarts it and drops every network (`GET /status`
reports `service.restart_required` instead). Other distributions may work but are neither tested nor
supported.

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/caporalesimone/wi-lab
cd wi-lab

# 2. Copy and edit configuration
cp config.example.yaml config.yaml
nano config.yaml          # set auth_token, customize_antennas[] (interface, display_name, enable_dfs_channels), dhcp_base_network, dns_server

# 3. Install (checks the YAML syntax of config.yaml, creates venv, installs deps, builds frontend, enables systemd service)
sudo bash install.sh
```

After installation Wi-Lab is running on port **8080** and will autostart on reboot.
Open `http://<host>:8080` for the web UI or `http://<host>:8080/docs` for the Swagger API.

For retry behavior and automatic USB reset, see
[API client guide](docs/api/4.2.0/api-client-guide-4.2.0.md) and [Architecture](docs/architecture.md).

To **upgrade**, run `git pull` and then `sudo bash install.sh` again. The second run installs the
Python packages of `requirements.lock` in the existing venv and restarts the service. If access
points run, it asks first: a restart stops them.

To **uninstall** and remove the systemd service:

```bash
sudo bash uninstall.sh
```

---

## Configuration

File: `config.yaml` (copy from `config.example.yaml`).

Run `python main.py --validate-config --config config.yaml` to check configuration
without starting the service or probing antennas. It applies the same rules as the
service startup, so a file it accepts also lets the service start. Errors return exit code 1;
warnings identify ignored settings and the example token without printing secrets.

To share the current API documentation offline, run
`python scripts/export_api_docs.py --out api-docs`. The resulting ZIP contains
OpenAPI JSON, Swagger UI and ReDoc. Pinned renderer assets are downloaded when
building the bundle; the pages themselves do not require a running service.
The repository has no CI until 5.0.0: it needs a refactoring.
Run `make test-local-quick`, `make lint` and `make type-check` before each commit.

Every setting is required: the service does not start if one is missing, so each value is a
deliberate choice. Only `hostapd_debug_dir` (diagnostics), the `customize_antennas` section,
`watchdog.drivers` and `access_point_start.drivers` may be left out; `protected_commands_password` and `cors_origins` may be `null` to turn their feature off.
`config.example.yaml` documents each one.

`log_level` sets what the journal keeps. `INFO` (recommended) keeps the history: networks,
reservations and every request that changes something or fails; successful reads such as the
clients' polling of `GET /status` are written only at `DEBUG`. `WARNING` keeps errors and the
failures Wi-Lab repaired by itself, `ERROR` only what needs someone to act. Whatever the level,
`journalctl -u wi-lab -p err` (or `-p warning`) shows only the most important lines.

```yaml
log_level: "INFO"                       # DEBUG, INFO (recommended), WARNING or ERROR: see above
auth_token: "change-me"                 # Bearer token for API authentication
protected_commands_password: "change-me" # Maintenance endpoints; null disables them
api_port: 8080
captive_portal_port: 8081               # portal page on each AP gateway (not 80, not api_port)
cors_origins: null                      # or a list of trusted frontend origins

# Reservation timeouts
max_timeout: 86400                      # 24 h
min_timeout: 60                         # 1 min (hard floor: 10 s)
allow_unlimited_reservation: false      # allow duration_seconds=0
antenna_selection: least_reserved      # sequential | round_robin | least_reserved | random

# Networking
dhcp_base_network: "192.168.120.0/24"   # Starting subnet for AP allocation
upstream_interface: "auto"
dns_server: "208.67.222.222"            # DNS handed to Wi-Fi clients
country_code: "IT"                      # WiFi regulatory domain
# hostapd_debug_dir: "/var/log/wilab/hostapd"   # optional: reports of failed hostapd starts

# Watchdog: how many repairs of an antenna before its quarantine
watchdog:
  ap_restores:   {limit: 3, window_minutes: 60}
  dhcp_restarts: {limit: 3, window_minutes: 60}

# Maximum time to start an access point; a driver can have its own limits (both required)
access_point_start:
  ready_seconds: 10
  dfs_ready_seconds: 75
  # drivers:
  #   rtw88_8822bu:
  #     ready_seconds: 30
  #     dfs_ready_seconds: 90

# Optional names and DFS choice; every AP-capable Wi-Fi interface is discovered automatically
customize_antennas:
  - interface: "wlxbc071dc527d6"
    display_name: "bench-antenna-1"
  - interface: "wlx7820512451b4"
    display_name: "bench-antenna-2"
    enable_dfs_channels: true           # optional, default false: offer the DFS channels (5 GHz 52-144)
                                        # if the driver can do the radar check (docs/architecture.md)
```

Wi-Lab discovers Wi-Fi interfaces automatically (USB or built-in) and manages every radio that supports AP mode, except the upstream interface and any interface carrying a default route. `customize_antennas` assigns display names and, with the optional `enable_dfs_channels` (default false), whether the antenna offers DFS channels (5 GHz 52–144, which need about a minute of radar listening before the AP starts) if its driver can do the radar check; unlisted interfaces are shown by interface name and offer no DFS channel, and a listed interface that is missing does not stop the service. Set `disable: true` on an entry (`display_name` is then optional) to keep that radio out of Wi-Lab. USB adapters are detected automatically and are eligible for automatic port reset after repeated radio faults (see [Architecture](docs/architecture.md#8-quarantine-and-automatic-usb-recovery)).

Wi-Lab starts without antennas and a discovery service adds them: the first scan runs as soon as the API starts, then it repeats every 5 seconds while no antenna is available and every 30 seconds afterwards, for the whole life of the service. Antennas plugged in later are therefore added automatically within about 30 seconds, without a restart. Each scan re-reads `customize_antennas` from `config.yaml` (display names, `disable` and `enable_dfs_channels`) and only adds new AP-capable radios; antennas already in the pool are never renamed and their reservations are not affected. An antenna whose interface has been gone for about 2 minutes (4 scans) is removed from the pool, unless it is reserved, being recovered or still has a network or a cleanup pending; it is added again when it comes back. Disabling or renaming an antenna that is already in use requires a service restart.

Wi-Lab skips `/24` subnets that overlap the host network when starting an AP.

---

## Service Management

Everything is managed through the **Makefile**. Run `make` (no arguments) to see all targets.
The table of the targets is in [docs/readme-dev.md](docs/readme-dev.md#make-targets).

---

## API Example

All requests require the header `Authorization: Bearer <auth_token>`.

```bash
# 1. Reserve a device for 15 minutes (900 seconds)
curl -X POST http://localhost:8080/api/v2/reservations \
  -H "Authorization: Bearer change-me" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{"duration_seconds": 900, "interface": null}'

# The header Idempotency-Key is required: a new value for each new reservation.
# If the answer is lost, send the same request again with the same key.

# Response:
# {
#   "reservation_id": "a1b2c3d4",
#   "display_name": "bench-antenna-1",
#   "interface": "wlxbc071dc527d6",
#   "expires_at": "2026-04-16T15:15:00Z",
#   "expires_in": 900
# }

# 2. Create a WiFi network on the reserved device (asynchronous: answers 202, "state": "starting")
curl -X POST http://localhost:8080/api/v2/access-point/a1b2c3d4 \
  -H "Authorization: Bearer change-me" \
  -H "Content-Type: application/json" \
  -d '{"radio": {"band": "2.4ghz", "channel": 6, "channel_width": 20, "wifi_generation": 4,
                 "enable_generation_fallback": true, "enable_ht_vht_capab": true, "tx_power_level": 4},
       "wifi": {"ssid": "TestNetwork", "hidden": false,
                "security": {"encryption": "wpa2", "password": "mypassword"}},
       "internet": {"enabled": true},
       "captive_portal": {"enabled": false}}'

# 3. Poll every 1-2 s until "state" is no longer "starting" ("state": "active": the AP is up)
curl http://localhost:8080/api/v2/access-point/a1b2c3d4 \
  -H "Authorization: Bearer change-me"

# 4. Release the reservation when done (also stops the network)
curl -X DELETE http://localhost:8080/api/v2/reservations/a1b2c3d4 \
  -H "Authorization: Bearer change-me"
```

For the full endpoint reference, open **Swagger UI** at `http://<host>:8080/docs` or **ReDoc** at `http://<host>:8080/redoc`.

---

## Documentation

Detailed guides live in the `docs/` folder:

| Document | Topic |
|----------|-------|
| [4.x/4.x-implemented.md](docs/4.x/4.x-implemented.md) | What entered each 4.x release, one document for each activity |
| [api/](docs/api/) | The API documents of each version, one folder for each version. A folder has the API reference, the API client guide and `changelog-api.md`: the changes of the API since the previous version |
| [api-4.2.0.md](docs/api/4.2.0/api-4.2.0.md) | API reference: every parameter and body field of each operation, with its requirement, default, values and rules, and every field of its answer |
| [api-client-guide-4.2.0.md](docs/api/4.2.0/api-client-guide-4.2.0.md) | API client guide: the simple path (reserve, create an access point, Internet on and off), then all the rules: retry rules, error scenarios, Swagger UI |
| [architecture.md](docs/architecture.md) | Backend architecture, threads, AP pipeline, recovery, manual adapter recovery |
| Swagger UI (`/docs`) | API reference, generated from the code. See [section 17 of the API client guide](docs/api/4.2.0/api-client-guide-4.2.0.md#17-swagger-ui-and-the-openapi-schema) |
| [error-codes.md](docs/error-codes.md) | Every API error code (`detail.code`), its HTTP status and the client action |
| [networking.md](docs/networking.md) | Subnet layout, iptables, NAT internals |
| [qos.md](docs/qos.md) | QoS profiles (experimental): catalogue, playback modes, API |
| [unit-testing.md](docs/unit-testing.md) | Test suite structure and pytest usage |
| [e2e-testing.md](docs/e2e-testing.md) | End-to-end tests against the running service on real adapters |
| [troubleshooting.md](docs/troubleshooting.md) | Common issues, diagnostic commands, debugging |
| [readme-dev.md](docs/readme-dev.md) | Developer setup and contribution workflow |

---

## Troubleshooting

See [docs/troubleshooting.md](docs/troubleshooting.md) for common issues (interface compatibility, subnet conflicts, service failures, API errors) and the diagnostic scripts in `diagnostics/troubleshooting/`.

---

## Tested Hardware

| Commercial Name | Chipset | Driver | Driver Version | Kernel Version | OS | AP Mode |
|-----------------|---------|--------|----------------|----------------|----|---------|
| BrosTrend AXE3000 | MediaTek MT7921U | mt7921u | FW ____010000 | 7.0.0-15-generic | Ubuntu 26.04 LTS | ✅ Working |
| TP-Link Archer T3U Plus | Realtek RTL8822BU | rtw88_8822bu | FW 30.20.0 | 7.0.0-15-generic | Ubuntu 26.04 LTS | ❌ Broken (no beacon TX) |

> **Note:** The Realtek RTL8822BU with the in-kernel `rtw88_8822bu` driver fails to transmit beacons in AP mode (firmware reports `failed to get tx report from firmware`). This is a [known upstream issue](https://github.com/lwfinger/rtw88/issues/241). MediaTek-based adapters are recommended for reliable AP operation.

---

## License

MIT — see [LICENSE](LICENSE).
