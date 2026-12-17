# Wi-Lab troubleshooting guide

Replace `<interface>` in the commands with the interface name of your antenna (`wlx...`).

---

## Quick diagnostics

```bash
systemctl status wi-lab --no-pager                    # the state of the service
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8080/docs   # 200: Swagger UI answers
journalctl -u wi-lab -n 100 --no-pager                # the last lines of the journal
journalctl -u wi-lab -f                               # follow the journal
journalctl -u wi-lab -p warning --since '1 hour ago'  # the warnings and the errors of the last hour
```

`GET /api/v2/status` gives the health of the service and of each check
([API reference, `get_status`](api/4.2.0/api-4.2.0.md#get_status)).

### Find the server errors of the API

```bash
journalctl -u wi-lab.service --no-pager -g 'API failure operation='
```

Example: `API failure operation=stop_network http_status=503 detail_code=1012` shows a
`DELETE /access-point/{reservation_id}` that did not complete (hostapd was blocked in the
kernel).

- The service writes this line only for the `5xx` answers of the API.
- The line does not contain request paths, reservation IDs, tokens, or answer bodies.
- A failed asynchronous create is not a `5xx` answer. The create job writes its result as
  `AP start on <interface> failed: ...` or `AP start on <interface> ended its reservation (...)`.

---

## Service management

```bash
sudo systemctl start|stop|restart|status wi-lab      # make start, make stop, make restart do the same
sudo systemctl enable|disable wi-lab                 # the automatic start at boot
```

A restart stops each access point, and each reservation ends.

---

## Common issues

### Issue 1: The service does not start

Symptoms:

- `wi-lab.service` is failed or inactive.
- Swagger UI is not available.

```bash
journalctl -u wi-lab -n 50 --no-pager -p warning     # the reason of the stop
sudo ss -ltnp 'sport = :8080'                        # another program on the port of the API
/opt/wilab-venv/bin/python main.py --validate-config # the configuration (from the repository root)
```

Read the startup prechecks: `journalctl -u wi-lab | grep "Startup precheck"`.

If the log shows `CRITICAL ... Startup precheck root` or `... commands`, the service stopped with
exit code `78`. systemd does not start it again. Do these steps:

1. Run the installer again. It installs the missing commands.
2. Run `sudo systemctl restart wi-lab`.

If the log shows a `CRITICAL` line about the configuration (for example `Configuration validation
failed`, `is not valid YAML` or `cannot be read`), the service also stopped with exit code `78`.
Do these steps:

1. Correct `config.yaml`. To find the errors, run
   `/opt/wilab-venv/bin/python main.py --validate-config --config config.yaml`. The output shows
   the line and the column of a YAML error.
2. Run `sudo systemctl restart wi-lab`.

### Issue 1b: `WARNING ... Startup precheck network_manager` or `... wpa_supplicant`

NetworkManager or `wpa_supplicant` can take an antenna back and stop its access point.

- Wi-Lab needs NetworkManager disabled.
- The warning for `wpa_supplicant` appears only when it manages a Wi-Lab antenna.

```bash
systemctl is-active NetworkManager wpa_supplicant
nmcli device status          # NetworkManager must manage no interface of the host
networkctl list              # the host interface must be "configured" by systemd-networkd
ls /run/wpa_supplicant/      # a socket with the name of a Wi-Lab antenna: wpa_supplicant holds it
```

Make sure that NetworkManager manages no interface of the host (the installer also does this
check). Then run these commands:

```bash
sudo systemctl disable --now NetworkManager && sudo systemctl mask NetworkManager
sudo systemctl disable --now wpa_supplicant && sudo systemctl mask wpa_supplicant
sudo systemctl restart wi-lab
```

### Issue 2: An access point cannot be created

Symptoms:

- Swagger UI is available.
- The create of an access point fails.

Help:

- Read `error.stage` and `error.message` in `GET /access-point/{reservation_id}`, and the journal:
  `journalctl -u wi-lab -n 100 --no-pager`.
- Make sure that the antenna has AP mode and that systemd-networkd does not manage it:
  `iw dev`, `iw phy <phy> info | grep -A6 'Supported interface modes'`, `networkctl list`.
- For a blocked interface, do the
  [manual recovery procedure](architecture.md#82-manual-recovery) of the USB antenna.
- For the meaning of each answer of the create, refer to
  [API client guide](api/4.2.0/api-client-guide-4.2.0.md).

### Issue 3: Clients cannot connect

Symptoms:

- The SSID is visible.
- The clients get no IP address or no Internet access.

```bash
pgrep -a hostapd; pgrep -a dnsmasq                   # one hostapd and one dnsmasq for each access point
ip -4 addr show dev <interface>                      # the gateway address of the access point
sudo ss -ulpn 'sport = :67'                          # dnsmasq has 0.0.0.0%<interface>:67
journalctl -t dnsmasq -n 50 --no-pager               # the DHCP requests and answers of the clients
sudo iptables -S FORWARD | grep wilab                # the NAT and the Internet block rules
```

The rules of each access point are in [Networking](networking.md).

### Issue 4: SSH is lost after a network change

From the console of the host:

1. Stop the service: `sudo systemctl stop wi-lab`. The stop removes the access points and the
   Wi-Lab rules.
2. Compare the address of the host (`ip -4 addr show`) with `dhcp_base_network` in `config.yaml`. If
   they overlap, change `dhcp_base_network` ([Networking, Subnet conflicts](networking.md#subnet-conflicts)).
3. Make sure that no Wi-Lab rule stays: `sudo iptables -S | grep wilab`,
   `sudo iptables -t nat -S | grep wilab`. The next start of the service removes the rules that stay.

**Do not flush a chain of the host** (`iptables -F`): Wi-Lab never does it, and the chains can have
rules of other programs.

### Issue 5: The TX power is not applied

The API has no operation to change the TX power of an access point that runs. The only setting
is `radio.tx_power_level` in the body of the create. This field is not stable.
`GET /access-point/{reservation_id}` shows the requested level and the reported value in
`radio.tx_power`.

On the MT7921U, the driver ignores the level in AP mode:

- The antenna always transmits at its calibrated maximum (approximately 18 dBm), for each value
  of `radio.tx_power_level`.
- `iw dev <interface> info` always shows 3 dBm.
- The real values of the driver are in `/sys/kernel/debug/ieee80211/<phy>/mt76/txpower_sku`. The
  unit is 0.5 dBm. `user` is the requested limit. `tmac` is the value that the driver gives to
  the antenna.

**WARNING: do not use `iw` to change the TX power of an access point that runs.** On 2026-11-28
this disconnected the antenna from USB and stopped the VM.

```bash
iw dev <interface> info | grep txpower                                    # always 3 dBm on the MT7921U
sudo cat /sys/kernel/debug/ieee80211/<phy>/mt76/txpower_sku               # the real values (0.5 dBm)
```

### Issue 6: An antenna stays `unavailable` (the service is `degraded`)

Symptoms:

- `GET /api/v2/status` shows `service.health: degraded` with the reason `antenna_quarantined`.
- `GET /api/v2/antennas` shows the antenna with `state: unavailable`, or `recovering`
  for a long time.
- A create ended with `404` and `reason: reservation_invalidated`.
- Fewer antennas can be reserved.

Do these checks in sequence:

1. Read the kernel log near the time of the failure: `journalctl -k --since "<time>"`. Look for
   `USB disconnect`, `mt7921u ... Message ... timeout`, and
   `USB transport access failed, queueing device reset`. Look for `renamed from wlan0`: it shows
   that the antenna came back.
2. Make sure that the antenna is present: `ip -br link`, `lsusb`. If `lsusb` does not show it, no
   software recovery is possible. Disconnect and connect the antenna, or attach the USB
   passthrough to the VM again.
3. Read the Wi-Lab log:
   `journalctl -u wi-lab | grep -E "re-probe|allocatable again|USB recovery|disappeared"`.
   Wi-Lab examines an `unavailable` antenna again after 30 s, then at longer intervals, up to
   15 min. The text `passed the probe and is allocatable again` shows that the antenna is back.
4. Look for `hostapd startup failure on <interface>` in the Wi-Lab log. If each failure has
   `elapsed` equal to `budget` and `last_probe=timed_out`, the antenna needs more time to start
   than the time limit. Do these steps:
   1. Find the time that the antenna needs: the time from `Preparing interface` to
      `hostapd started` in a start that was successful, or in the log of an older version.
   2. Read the driver of the antenna: `device.driver` in `GET /api/v2/antennas/{interface}`.
   3. Add the driver to `access_point_start.drivers` in `config.yaml`, with a limit of
      approximately 2 times the time that the antenna needs. Refer to `config.example.yaml`.
   4. Restart Wi-Lab: `sudo systemctl restart wi-lab`.
   5. Make sure that the journal shows the new limits in the line `Added <interface>`.
5. If the antenna is present but the probe continues to fail, do the
   [manual recovery procedure](architecture.md#82-manual-recovery).

Observed on 2026-11-23:

- The USB antenna disconnected during a create (firmware timeout, then a USB reset by the
  driver). It came back 6 s later. Before the WD-4 and WD-5 corrections, it stayed `unavailable`
  until a restart of the service.
- Later, a stall of the VM (`rcu_preempt ... starved`) removed the antenna from the guest. In
  this condition, you must attach the antenna to the VM again.

Observed from 2026-12-04 to 2026-12-08:

- An `rtw88_8822bu` antenna on a USB 2.0 port of a VMware guest needed about 14 s to start.
  hostapd was still at `nl80211: Set beacon` when the time limit of 10 s ended. Each start
  failed and the antenna stayed `unavailable`. A limit of 30 s for the driver corrected it.

### Issue 7: hostapd crashes at the start (`hostapd segfault`)

Symptoms:

- The journal shows `Failed to start AP for <interface> (attempt N/M): hostapd segfault: crashed with signal SIGSEGV on <interface>`.
  Another crash signal (`SIGABRT`, `SIGBUS`, `SIGILL`, `SIGFPE`) shows
  `hostapd crashed with signal <name> on <interface>`, and Wi-Lab handles it in the same way.
- The kernel log shows `hostapd[...]: segfault at 0 ... in hostapd[aaf3a,...]`.

Wi-Lab classifies this crash as a radio failure and starts the access point again. Thus a create
is usually successful.

Cause, found in November 2026 with hostapd `2:2.11-0ubuntu5`:

- When the initialization of the nl80211 driver fails early, hostapd 2.11 does its cleanup
  through `wpa_driver_nl80211_del_beacon()` with a NULL link. It crashes and does not exit with
  an error.
- Upstream corrected this after 2.11 (hostap commit `015f6a5a`, "nl80211: NULL pointer check for
  link before use").
- Thus the crash is a symptom. The initialization of the driver failed first, frequently during
  a timeout of the mt7921u firmware (`mt7921u ...: Message ... timeout` in `journalctl -k`).

To find why the initialization fails:

1. Set `hostapd_debug_dir: "/var/log/wilab/hostapd"` in `config.yaml` and restart Wi-Lab. Each
   failed start of hostapd writes a report in that directory. The report contains the hostapd
   configuration (no passwords) and the last 400 lines of `hostapd -d`. The last lines before
   the crash show the nl80211 command that failed.
2. If `systemd-coredump` is installed, each crash is saved: `coredumpctl list hostapd`. For a
   backtrace, get the debug symbols of the installed version
   (`hostapd-dbgsym_<version>_amd64.ddeb` from Launchpad) and extract them into a directory with
   `dpkg-deb -x`. Then run `coredumpctl gdb hostapd` with
   `set debug-file-directory <dir>/usr/lib/debug`.
3. If there is no core file, the kernel line gives the file offset (`hostapd[aaf3a,...]`). Run
   `gdb -batch -ex "info symbol 0xaaf3a" /usr/sbin/hostapd` with the same debug directory. The
   output gives the name of the function.

If one antenna fails at each start and its firmware continues to time out (the kernel log
repeats `Message ... timeout` for it), load its driver again. The service must be stopped:

```bash
make stop
make reload-drivers      # sudo bash scripts/reload-drivers.sh
make start
```

What `make reload-drivers` does:

- It unloads and loads the kernel module of each antenna that Wi-Lab manages, one time for each
  module. Then it waits until the interfaces come back.
- It does not run while the service runs (exit code 3).
- It does not load again a module that also drives the network of the host (the interface of the
  default route, or `upstream_interface`).
- **WARNING:** it resets each interface that uses the module, also the interfaces that Wi-Lab
  does not manage.

### Issue 8: Red bar "Security updates installed" (`service.restart_required` in `/status`)

The unattended upgrades installed security updates, and the service still runs the old code.
`service.restart_required` gives the cause:

- `service`: an update replaced a library that the service had loaded.
- `system`: an update needs a reboot (`/run/reboot-required`), or a kernel newer than the kernel
  that runs is installed.

Wi-Lab does not restart automatically, because a restart stops each active access point. The
installer excludes Wi-Lab from needrestart (`/etc/needrestart/conf.d/wilab.conf`).

When no access point is in use, run the applicable command:

```bash
sudo systemctl restart wi-lab     # service.restart_required.service
sudo reboot                       # service.restart_required.system
```

`GET /api/v2/status` shows the replaced libraries and the packages in `checks.os_updates`.
Before 4.0.0, needrestart restarted Wi-Lab after such an upgrade, and all the access points
stopped.

---

## Performance issues

### The Wi-Fi is slow or not stable

- Use a channel with few other access points: `sudo iw dev <interface> scan | grep -E 'freq|SSID'`
  on a free antenna.
- Read the clients of the access point (signal, rates): `GET /access-point/{reservation_id}`.
- Read the USB errors and the firmware timeouts: `journalctl -k --since '1 hour ago' | grep -iE 'usb|mt79'`.

---

## Tests and validation

| Task | Tool |
|---|---|
| Health of the service and of each check | `GET /api/v2/status` |
| Interactive test of the API | Swagger UI: `http://localhost:8080/docs` |
| Tests on the real antennas | [e2e-testing.md](e2e-testing.md) |

---

## Debug mode

Set `log_level: DEBUG` in `config.yaml` and restart the service. To run the service in the
foreground (stop it first, from the repository root):

```bash
sudo systemctl stop wi-lab
sudo /opt/wilab-venv/bin/python main.py
```

---

## Networking reference

For the networking model and its protections, refer to [Networking](networking.md):

- [System modifications](networking.md#system-modifications)
- [Subnet conflicts](networking.md#subnet-conflicts)
- [Diagnostics and monitoring](networking.md#diagnostics-and-monitoring)

---

## How to get help

1. Do the [quick diagnostics](#quick-diagnostics).
2. Read the warnings and the errors of the journal: `journalctl -u wi-lab -p warning --since today`.
3. Do the commands for your issue in this document.
4. Read the API reference in Swagger UI (`http://localhost:8080/docs`) and the
   [API client guide](api/4.2.0/api-client-guide-4.2.0.md).
5. If the problem continues, open a GitHub issue and attach the output of the commands.
