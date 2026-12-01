# Testing: Tests on the Machine

**Priority:** 4.1.0 to 4.4.0 (the column "Release" gives the release of each test)  
**Status:** OPEN  
**Estimated Effort:** it depends on the test  

The automatic tests of the closed items exist (unit in `tests/unit-tests/`, e2e in
`tests/e2e-tests/`, long run in `tests/long-run/`). These tests need the machine, a person or a VM.
Before each test, get the confirmation of the user, and make sure that the system is idle.

<a id="hardware-tests"></a>
## Hardware tests (manual; put the results in `diagnostics/`)

Do each test one time to confirm a hypothesis. Then do it again after each change of kernel, driver
or adapter.

| ID | Test | Confirms | Release |
|---|---|---|---|
| H-06 | `kill -9` of the service with active access points. After the restart, examine the files, the addresses, the subnets and the rules. | NET-9, NET-14 | 4.2.0 |
| H-11 | `systemd-tmpfiles --cat-config`, and an access point active for longer than the age limit. | STAB-2 | 4.2.0 |
| H-12 | An access point active for 7 days. Each minute, a client connects, gets an address, reaches the Internet and records the result. See [h-12-acceptance-test.md](h-12-acceptance-test.md). | General target | 4.4.0 |

H-12 is the acceptance test of the series 4: no correction is sufficient if an access point does not
stay up for one week.

<a id="machine-tests"></a>
## Tests on the machine: root or a person near the machine

These tests use `sudo`. The phone tests and a new connection of an antenna need a person near the
machine. **Warning:** a simulated USB disconnection with an active access point can stop the VM for
approximately 60 s and disconnect the USB device from the VM (2026-11-23).

| ID | Action | Expected result | Release |
|---|---|---|---|
| FS-1, FS-2 | With an active access point, hold the xtables lock (`flock /run/xtables.lock sleep 20`), then send Internet off, then Internet on. | `500`, no single `wilab-block-` rule in `iptables -S FORWARD`, and the state does not change. The repeat after the lock works. | 4.1.0 |
| STAB-8 | Two active access points; `time systemctl stop wi-lab`. | The stop takes less than 60 s. No "stop-sigterm timed out" in the journal. | 4.1.0 |
| STAB-5 | Move the clock of the VM +2 h with an active reservation, then create an access point. | The reservation does not expire early, and the new access point stays active (FS-3). | 4.1.0 |
| NET-14 | A real client: download and `ssh` open, then Internet off; `kill -9` of the service and the rules after the restart. | See [NET-14](net-14-firewall-client-test.md). | 4.2.0 |
| Phone | SSIDs `Caffè ☕` and `my"net\` are visible; a hidden SSID that is not ASCII; passwords of 8 and 63 characters; `wpa2-wpa3` with a WPA3 client, a WPA2 client and `wpa1`; speed at 20, 40 and 80 MHz on 5 GHz with a Wi-Fi 5 client and a Wi-Fi 6 client; `nslookup`; `/docs` and `ssh` to the gateway refused; isolation between access points; captive portal on `http://<gateway>:8081/`. | The connection and DHCP work. The test network cannot reach the host. | 4.2.0 |
| ARCH-11 D1 | `make stop`, `make reload-drivers`, `make start`. | `OK mt7921u: reloaded (...)`; the two antennas come back in the discovery. | 4.3.0 |
| BUG-5 | Connect a new antenna while the service runs. | It is in `/status` in 30 s, or the journal gives the reason why the service ignores it. | 4.3.0 |
| WD-5 | Disconnect an antenna without a reservation for more than 2 minutes, then connect it again (with the same name and, if it occurs, with a different name). | The entry goes out of `/status` after approximately 2 minutes, and `degraded` stops. The antenna comes back as a new antenna. | 4.3.0 |
| WD-5 (active access point) | `WILAB_E2E=1 WILAB_E2E_USB=1 WILAB_E2E_USB_ACTIVE_AP=1 .venv/bin/pytest tests/e2e-tests/test_e2e_device_loss.py::test_antenna_gone_with_active_network`. It never ran. | It can stop the VM and disconnect the USB device: a person must connect it again. | 4.3.0 |

## Runs on the machine through the API

- **Monitoring in each run:** `GET /api/v2/status` each 10 s to 30 s (`health`, each entry of
  `degraded_reasons`, the `state` of the antennas). Read `restarts` of
  `GET /access-point/{reservation_id}` before and after each test: each increase agrees with a
  `restoring_ap` that the monitoring saw.
- **Long run** (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`, 2 hours): do it again before
  each release. It ends with a comparison of the memory, the file descriptors and the threads of the
  service (PERF-7).
