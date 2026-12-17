# Testing: Tests on the Machine

**Priority:** 4.1.0 to 4.8.0 (the column "Release" gives the release of each test)  
**Status:** OPEN  
**Estimated Effort:** it depends on the test  

The automatic tests of the closed items exist (unit in `tests/unit-tests/`, e2e in
`tests/e2e-tests/`, long run in `tests/long-run/`). These tests need the machine, a person or a VM.
Before each test, get the confirmation of the user, and make sure that the system is idle.

<a id="hardware-tests"></a>
## Hardware tests (manual; put the results in `docs/4.x/activities/`)

Do each test one time to confirm a hypothesis. Then do it again after each change of kernel, driver
or adapter.

| ID | Test | Confirms | Release |
|---|---|---|---|
| H-11 | `systemd-tmpfiles --cat-config`, and an access point active for longer than the age limit. | STAB-2 | 4.5.0 |
| H-12 | An access point active for 7 days. Each minute, a client connects, gets an address, reaches the Internet and records the result. See [h-12-acceptance-test.md](h-12-acceptance-test.md). | General target | 4.8.0 |

H-12 is the acceptance test of the series 4: no correction is sufficient if an access point does not
stay up for one week.

<a id="machine-tests"></a>
## Tests on the machine: root or a person near the machine

These tests use `sudo`. The phone tests and a new connection of an antenna need a person near the
machine. **Warning:** a simulated USB disconnection with an active access point can stop the VM for
approximately 60 s and disconnect the USB device from the VM (2026-11-23).

Done in 4.2.0 (TEST-06, 2026-12-17): H-06, ARCH-11 D1, and step 5 of NET-14 (`kill -9` and the rules after the restart).

| ID | Action | Expected result | Release |
|---|---|---|---|
| FS-1, FS-2 | With an active access point, hold the xtables lock (`flock /run/xtables.lock sleep 20`), then send Internet off, then Internet on. | `500`, no single `wilab-block-` rule in `iptables -S FORWARD`, and the state does not change. The repeat after the lock works. | No release: it needs a host with `iptables-legacy`. With `nf_tables` (this machine, `iptables v1.8.11 (nf_tables)`), `iptables` does not use `/run/xtables.lock` (examined on 2026-12-01). |
| NET-14 | A real client: download and `ssh` open, then Internet off; `kill -9` of the service and the rules after the restart. | See [NET-14](net-14-firewall-client-test.md). | 4.5.0 |
| Phone | SSIDs `Caffè ☕` and `my"net\` are visible; a hidden SSID that is not ASCII; passwords of 8 and 63 characters; `wpa2-wpa3` with a WPA3 client, a WPA2 client and `wpa1`; speed at 20, 40 and 80 MHz on 5 GHz with a Wi-Fi 5 client and a Wi-Fi 6 client; `nslookup`; `/docs` and `ssh` to the gateway refused; isolation between access points; captive portal on `http://<gateway>:8081/`. | The connection and DHCP work. The test network cannot reach the host. | 4.5.0 |
| BUG-5 | Connect a new antenna while the service runs. | It is in `/status` in 30 s, or the journal gives the reason why the service ignores it. | 4.5.0 |
| WD-5 | Disconnect an antenna without a reservation for more than 2 minutes, then connect it again (with the same name and, if it occurs, with a different name). | The entry goes out of `/status` after approximately 2 minutes, and `degraded` stops. The antenna comes back as a new antenna. | 4.5.0 |
| WD-5 (active access point) | `WILAB_E2E=1 WILAB_E2E_USB=1 WILAB_E2E_USB_ACTIVE_AP=1 .venv/bin/pytest tests/e2e-tests/test_e2e_device_loss.py::test_antenna_gone_with_active_network`. Ran on 2026-12-17 (TEST-06): passed, but the host stopped for 65 s and the VM lost the USB device. Run it again after a change of kernel or firmware. | It can stop the VM and disconnect the USB device: a person must connect it again. | 4.5.0 |
| WD-4 (test defect) | Change `test_unavailable_antenna_is_reprobed_without_restart`: since WD-5 the discovery retires the antenna 4 scans after "USB recovery exhausted", so no re-probe comes. The test must expect the retirement and the new add, then run again with `WILAB_E2E_USB=1 WILAB_E2E_SLOW=1`. Found on 2026-12-17 (TEST-06). | The test passes. | 4.5.0 |

## Runs on the machine through the API

- **Monitoring in each run:** `GET /api/v2/status` each 10 s to 30 s (`health`, each entry of
  `degraded_reasons`, the `state` of the antennas). Read `restarts` of
  `GET /access-point/{reservation_id}` before and after each test: each increase agrees with a
  `restoring_ap` that the monitoring saw.
- **Long run** (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`, 2 hours): do it again before
  each release. It ends with a comparison of the memory, the file descriptors and the threads of the
  service (PERF-7).
