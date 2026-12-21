# Wi-Lab End-to-End Testing

> **WARNING: these tests change a live system.**
>
> - The end-to-end tests and the long-run tests use the real service and the real antennas. They
>   reserve antennas, create access points, kill `hostapd` and `dnsmasq`, and remove `iptables`
>   rules of Wi-Lab.
> - With `WILAB_E2E_USB=1`, the tests disconnect USB antennas. A disconnection with an active
>   access point stopped the Wi-Lab VM in the past (see
>   [the warning below](#warning-usb-disconnection-with-an-active-access-point)).
> - With `WILAB_E2E_RESTART=1`, the tests kill and restart the service. Every API client loses its
>   reservations.
> - **Run these tests only on an idle system.** Make sure that no other person and no other
>   program uses the service.

The end-to-end (e2e) tests in `tests/e2e-tests/` use the real service on real antennas. Each test
sends API calls and also does actions on the server: it reads the journal, examines the radio
with `iw`, and simulates a USB disconnection through sysfs.

The unit tests in `tests/unit-tests/` mock every host command and run on any machine (see
[unit-testing.md](unit-testing.md)). The e2e tests do not replace them. They confirm on hardware
what the unit tests model.

## Where and when to run the tests

- Run the tests **on the Wi-Lab machine**, against the service that runs there. The server
  actions (`journalctl`, `iw`, `/sys/bus/usb/...`) are local.
- The service must run the code that you want to test. After a change, restart the service
  (`sudo systemctl restart wi-lab`).
- Run the tests only when no other API client uses the service. Each test first reads
  `GET /antennas`. If an antenna has a reservation, or a `state` that is not `free`, `reserved`
  or `active`, the test skips itself. Thus a test does not take an antenna from a different run.
- The tests reserve antennas, create access points and release all reservations at the end.
- The test session always connects a disconnected antenna again at its end, also when a test
  fails.
- No CI runs these tests ([readme-dev.md](readme-dev.md#make-targets)).

## How to enable the suite

Environment variables enable the suite. Without them, `pytest` skips every test of
`tests/e2e-tests/`. Thus a usual `pytest` run does not touch the hardware.

Flags (the value must be `1`):

| Variable | Default | Purpose |
|---|---|---|
| `WILAB_E2E=1` | off | Enable the suite. |
| `WILAB_E2E_USB=1` | off | Permit simulated USB disconnections (`authorized` 0 → 1). Marker `usb`. |
| `WILAB_E2E_USB_ACTIVE_AP=1` | off | Also permit a disconnection while an access point runs (see the warning below). Marker `usb_active_ap`. |
| `WILAB_E2E_SLOW=1` | off | Permit long tests (15 minutes or more). Marker `slow`. |
| `WILAB_E2E_RESTART=1` | off | Permit tests that kill and restart the service (every API client loses its reservations). Marker `service_restart`. |

Settings:

| Variable | Default | Purpose |
|---|---|---|
| `WILAB_E2E_URL` | `http://localhost:8080` | Base URL of the service. |
| `WILAB_E2E_TOKEN` | `auth_token` from the configuration | Bearer token. |
| `WILAB_E2E_CONFIG` | `<repo>/config.yaml` | Configuration file from which the tests read the token. |
| `WILAB_E2E_SUDO_FILE` | `~/.wilabsudo` | File whose first line is the sudo password, mode `600`. Necessary for each test that does a root action. |
| `WILAB_E2E_CYCLES` | `10` | Create/delete cycles for each antenna in the stability test. |
| `WILAB_E2E_EXCLUDE` | empty | Interfaces, separated by commas, that the tests do not select (for example an internal antenna: `wls16`). The check of an idle system still examines them. A test that reserves without an interface in its own request (the test of the idempotency key) can still get one of them. |

A test that needs a flag has the marker of that flag. If the flag is not set, `pytest` skips the
test.

```bash
make test-e2e                        # WILAB_E2E=1: API and server checks, no USB disconnection
make test-e2e-usb                    # also WILAB_E2E_USB=1: disconnections without an active access point
WILAB_E2E_SLOW=1 make test-e2e-usb   # also WD-4 (more than 11 minutes) and the access point of 15 minutes
WILAB_E2E_CYCLES=50 make test-e2e    # more create/delete cycles
WILAB_E2E_RESTART=1 make test-e2e    # also the test that kills the service
```

The Makefile has no target for `WILAB_E2E_USB_ACTIVE_AP` and `WILAB_E2E_RESTART`. Set them in the
environment of a `make test-e2e` or `make test-e2e-usb` command.

The tests use the sudo password with `sudo -k -S` and never print it. These actions run as root:

- `tee` on the USB `authorized` attribute;
- `iptables -S` and `ip6tables -S`, and the removal of rules and chains of Wi-Lab;
- `kill` of `hostapd` and `dnsmasq`, and `systemctl kill` of the service;
- `hostapd_cli`, `flock /run/xtables.lock`, and a process that holds UDP port 67.

## What the tests cover

In this table, "AP" in a quoted journal line or in a field name is the access point.

| File | Test | IDs | Server actions |
|---|---|---|---|
| `test_e2e_create_validation.py` | The server refuses invalid create requests with `422` and they do not get to `hostapd`. Valid requests, also with an SSID that has UTF-8, quotes, backslashes or `hidden: true`, return `200` on the first attempt, and `iw` shows the expected SSID on the radio. | BUG-1, HAP-1 | `iw dev <if> info` |
| `test_e2e_stability.py` | Create/delete cycles on every antenna in parallel: all `200`, no quarantine, no traceback in the journal. | HAP-1 | journal |
| `test_e2e_stability.py` (slow) | An access point with a non-ASCII SSID runs for 15 minutes with a `state` of `active` only and no `degraded`. | HAP-1 | `iw`, journal |
| `test_e2e_device_loss.py` (usb) | The antenna is gone at the create and comes back during the 5 s pause of the server: one create answers `200`, no quarantine. | WD-5 | USB disconnection, journal |
| `test_e2e_device_loss.py` (usb) | A free antenna is disconnected and connected again: no quarantine, the next create answers `200`. | WD-5 | USB disconnection |
| `test_e2e_device_loss.py` (usb) | The antenna is gone for a full create: the polling ends with `404` (`reservation_invalidated`) after the 5 s and 10 s pauses of the server. The antenna is `recovering` and the service is `degraded`. After the reconnection, USB recovery makes the antenna free again. | WD-5 | USB disconnection, journal |
| `test_e2e_device_loss.py` (usb, active access point) | The antenna is gone for 30 s while an access point runs: the service restores the access point, or it invalidates the reservation and the antenna recovers. The antenna is never permanently `unavailable`. | WD-5 | USB disconnection, journal |
| `test_e2e_device_loss.py` (usb, slow) | The antenna is gone for more than 11 minutes: USB recovery ends without success. At the next scan, the discovery removes the antenna from `GET /antennas`, and `/status` has no `degraded` reason for it. After the reconnection, the discovery adds it again as a free antenna, without a restart. The next create answers `200`. | WD-4, WD-5 | USB disconnection, journal |
| `test_e2e_watchdog.py` | `hostapd` is killed two times with `kill -9`: each time the watchdog restores the access point (`state: active`), with no quarantine. The reservation stays. | WD-1 | `kill`, `iw`, journal |
| `test_e2e_watchdog.py` | `hostapd` is killed with `kill -SEGV` (as the 47 crashes of the 2-hour run): the control connection sees it and wakes the watchdog. A new `hostapd` brings the access point back in less than 15 s (printed), `restarts.ap` is 1 with `hostapd_not_running`, the journal has one restore, no quarantine, and "Control connection ... lost". | PERF-4, WD-1 | `kill`, journal |
| `test_e2e_watchdog.py` | `hostapd` is killed while a process holds UDP port 67 on the interface. Thus the restore fails on `dnsmasq`: `state: restore_failed`, `active: false`, service `degraded`, no quarantine. After the port is free, a retry restores the access point. | WD-2 | `kill`, port 67 holder, journal |
| `test_e2e_watchdog.py` | The same failure, then `DELETE /access-point/{reservation_id}`: `200`, the retries stop, the reservation stays valid and a new create works. | WD-2 | `kill`, port 67 holder |
| `test_e2e_watchdog.py` | `dnsmasq` is killed two times: each time the watchdog restarts only DHCP. The access point continues to run, with no restore and no quarantine. | WD-3 | `kill`, journal |
| `test_e2e_watchdog.py` | `dnsmasq` is killed while a process holds UDP port 67: the DHCP restart fails. The watchdog restores the full access point, which also fails on DHCP (`restore_failed`). After the port is free, the access point comes back. | WD-3, WD-2 | `kill`, port 67 holder, journal |
| `test_e2e_watchdog.py` | `hostapd` is killed one time, then `dnsmasq` one time: `GET /access-point/{reservation_id}` shows `restarts.ap` 1 with `last_reason: hostapd_not_running`, then `restarts.dhcp` 1 with `dnsmasq_not_running`, and `last_at` is in the time of the test. A stop and a new create keep the counters. A new reservation starts from zero. | e2e-test-6 | `kill` |
| `test_e2e_watchdog.py` | `hostapd` is killed. Then the test sends a create with a different SSID in a loop while the watchdog restores the access point. The answers are only `409 / 1009` (one time or more, or `state: restoring_ap`), `409 / 1008` or `503 / 1006`. There is no `202` and no second `hostapd`. Then the body of the running access point answers `200`. | e2e-test-7 | `kill`, `pgrep` |
| `test_e2e_start_stop.py` | A process holds UDP port 67 on the interface before the create: the polling ends in `state: start_failed` with `error` 1013, stage `dhcp`. The reservation stays. There is no `hostapd`, no access point and no Wi-Lab rule, and `/status` is not `degraded`. `DELETE /access-point/{reservation_id}` answers `200` and a new create works. | e2e-test-1 | port 67 holder, `iw`, `iptables -S` (root) |
| `test_e2e_start_stop.py` | `DELETE /access-point/{reservation_id}` during a start (on DFS channel 52 when the antenna offers it, so that the stop comes during the radar check): `200`, or `503 / 1006` and then `200`. The reservation stays, `active: false` with `state: reserved`, nothing stays on the host, and the next create works. | e2e-test-2 | `iw`, `iptables -S` (root) |
| `test_e2e_start_stop.py` | `hostapd` is frozen with `SIGSTOP`, then `DELETE /access-point/{reservation_id}`: the answer comes in 20 s or less. It is `200` (SIGKILL ends a stopped process), or `503 / 1012` with `Retry-After: 5`, `stop_failed` in the `GET`, a create answers `409 / 1012`, and after `SIGCONT` the DELETE answers `200`. In the two cases nothing stays on the host and the next create works. | e2e-test-8 | `kill -STOP/-CONT`, `iw`, `iptables -S` (root) |
| `test_e2e_start_stop.py` | A reservation of `min_seconds` (60 s) expires while its access point runs: in approximately 10 s `GET /access-point/{reservation_id}` answers `404 reservation_expired`, the radio is not an access point, no rule stays, and `GET /antennas` shows `reservation: null` and `state: free`. Approximately 75 s. | e2e-test-9 | `iw`, `iptables -S` (root) |
| `test_e2e_captive_portal.py` | A captive portal on every antenna, created at the same time: each `captive_portal.url` is `http://<gateway>:8081/`, the nat chain `wilab-cp-<if>` sends port 80 to it, the host guard accepts 8081 and never the API port 8080, and the page answers from the gateway. The chain and the listener go away with the access point. | e2e-test-10 | `iptables -S` (root), `ss` |
| `test_e2e_firewall.py` | The test removes the jump and the chain of the host guard (IPv4 and IPv6): the network check restores the access point (`restarts.ap` 1, `last_reason: network_check_failed`), the guard is back, no quarantine, and the stop answers `200`. | e2e-test-11 | `iptables`/`ip6tables -D`, `-F`, `-X` (only the rules of Wi-Lab), journal |
| `test_e2e_network_check.py` | Internet is disabled with `PUT .../internet` (`enabled: false`): there is no MASQUERADE rule for the subnet, the `wilab-block-<if>` rules are present, `internet.enabled` is `false`. The state is the same 40 s later (one network check), and the journal has no "repaired in place". | e2e-test-12 | `iptables -S` (root), journal |
| `test_e2e_network_check.py` | `PUT .../internet` with `enabled: true`, two times: the answer is `{"enabled": true}` and the MASQUERADE rule is present. With `enabled: false`, two times: no MASQUERADE rule, the block rules are present. A wrong body is `422`; the two Internet paths of 4.0.0 are `404` or `405`. | API-7 | `iptables -S` (root) |
| `test_e2e_network_check.py` | The test removes the gateway address of the access point and its MASQUERADE rule: in 45 s or less the watchdog restores them in place. The access point stays up with `state: active` and no quarantine. | WD-7 | `ip addr del`, `iptables -D` (only the rules of Wi-Lab), journal |
| `test_e2e_unclean_restart.py` (service_restart) | Two access points run. `systemctl stop`: the journal shows "Shutting down all networks" and "All networks shut down", no "timed out" and no SIGKILL, no hostapd or dnsmasq stays, and after the start no rule of Wi-Lab stays. Then the same with `systemctl kill --signal=SIGKILL`: after the restart no hostapd, no dnsmasq, no rule, and the health is `good`. | FS-13 | `systemctl stop`, `start`, `kill` (root), journal, `iptables` |
| `test_e2e_unclean_restart.py` (service_restart) | An access point runs a QoS profile. The main process of the service gets `SIGKILL` and systemd restarts it: no netem/HTB qdisc and no IPv4 address stay on the radio, no `wilab-ifb` device, no "Existing dnsmasq PID file", and a new create returns `200`. | STAB-4 | `systemctl kill`, `tc`, `ip`, journal |
| `test_e2e_firewall.py` | Parallel create/delete on every antenna while the test reads `/status` each 0.2 s: all `200`, no quarantine, no "xtables lock" error in the journal. | NET-1 | journal |
| `test_e2e_firewall.py` | Host guard, with and without the captive portal: the `wilab-in-<if>` jump is first in IPv4 and IPv6 `INPUT`. The chain accepts DHCP and ICMP (and DNS with the portal), never the API or SSH, ends with `REJECT`, and goes away with the access point. A real client is necessary to test the connection itself (a phone test on the machine). | SEC-3 | `iptables -S`, `ip6tables -S` (root) |
| `test_e2e_firewall.py` | From the first moment that hostapd runs during a create, the host guard chain of the interface is already in `iptables`. | FS-14 | `iptables -S` (root), `pgrep` |
| `test_e2e_firewall.py` | Legacy backend only: a different process holds the xtables lock for 2 s. A create waits and returns `200`. Skipped on nf_tables. | NET-1 | `flock /run/xtables.lock` |
| `test_e2e_firewall.py` | A create that returns `200` has the firewall that it reports: with `internet_enabled: true` the MASQUERADE and FORWARD rules are in `iptables`, with `false` there is no MASQUERADE rule. The journal shows "Isolation rules applied" and never "Isolation disabled for testing". The delete removes the rules. The failure path has no safe trigger on a live system; the unit tests cover it. | NET-2, NET-4 | `iptables -S` (root), journal |
| `test_e2e_api.py` | Checks through the API from the plan of the tester. See the list below. | SEC-1, SEC-2, API-2, API-5, API-10, HAP-10, HAP-11, BUG-2, RACE-1, RACE-2, e2e-test-3, 4, 5 | `iw` (HAP-11); `sudo` for `hostapd_cli` (HAP-10, HAP-11) and `iptables -S` (e2e-test-3) |

The checks of `test_e2e_api.py`:

- Static files: a path traversal does not leave the frontend directory (SEC-1).
- `/debug` is removed and `/status` has no reservation ID (SEC-2).
- The running service answers the operations of the 4.1 contract snapshot (`tests/unit-tests/data/api-contract-4.1.json`), with the same operation IDs, and `/docs` opens.
- The server refuses an unknown create field (API-10).
- The create answers with the state of the access point (API-5).
- Asynchronous create: `202` immediately with the schema of `GET /access-point/{reservation_id}`,
  the polling ends with the access point, and the same body again answers `200`.
- Release during a start: `200` in seconds, then `404` with `reservation_released`. No `hostapd`,
  `dnsmasq`, Wi-Lab rule or IPv4 address stays, and a reserve and a create on the same antenna
  work immediately (e2e-test-3).
- Reserve with `interface`: the answer has that antenna. A second reserve answers `409 / 1005`
  with the expiry of the first one. The other antenna is free. An unknown interface answers `422`
  (e2e-test-4).
- Idempotency key: the same body with the same key answers the same `reservation_id`, and
  `free_antennas` does not change. A different body with that key answers `409 / 1014` with
  `ended_reason: null`. After the release, the same key answers `409 / 1014` with
  `ended_reason: reservation_released`.
- `404` reasons on every call with an ID, for a released ID, an expired ID (60 s wait) and an
  unknown ID (e2e-test-5). The quarantine tests of `test_e2e_device_loss.py` examine
  `reservation_invalidated`.
- Antennas API: the test reads every antenna with only the token. There is no 6 GHz channel.
- Each action without an access point answers the same status code (API-2).
- Each encryption is examined with `hostapd_cli get_config`, and `wpa` is refused with `422`
  (HAP-10).
- The channel width and the Wi-Fi generation are read back from `iw` and from
  `GET /access-point/{reservation_id}` (HAP-11). A width of 40 MHz on 2.4 GHz is accepted, and the
  answer shows the width that hostapd got (20 or 40).
- `/status` with an access point that has no Internet is not `degraded` (BUG-2).
- `/status` is read in a tight loop during create/delete and never changes to `degraded`
  (RACE-2).
- Eight threads poll `GET /access-point/{reservation_id}` during creates: each answer is `200` or
  `503 / 1006` with `Retry-After: 2` in the busy limit (RACE-1).

In the table, a create that "returns `200`" is the result that the helper `WiLab.create()` reads.
The helper sends the `POST` (answer `202`) and polls `GET /access-point/{reservation_id}` until
`state` is not `starting`. Then it returns that `GET` answer (`200` with the access point,
or `404`). If the `POST` answer is not `202`, the helper returns the `POST` answer. The helper
returns a start that ends in `start_failed` as a `500` whose `detail` is the `error` of the `GET`
(code 1013). Thus a test that expects `200` fails on it.

Most tests in `test_e2e_api.py` use only the public API, so they give the same result from an
external machine. The exceptions read the host (`iw` for HAP-11, `hostapd_cli` for HAP-10,
`pgrep`, `ip` and `iptables -S` for e2e-test-3).

To add a test for an ID that has no fix, mark it with `pending("<ID>")` (`xfail`, not
strict). `pytest` reports the test as `XFAIL` until the fix, and as `XPASS` after the fix. Then
remove the mark. No test has this mark now.

### Watchdog budgets

The watchdog budgets are in the running service: the limits are `watchdog.ap_restores` and
`watchdog.dhcp_restarts` of `config.yaml`, also by driver. The tests that kill `hostapd` or
`dnsmasq`, or remove the host guard (e2e-test-11), use these budgets.

Each of those tests reads `health.ap_restores` and `health.dhcp_restarts` of
`GET /antennas/{interface}` (the limit and the repairs used in the window). Then it reserves an
antenna that has sufficient budget. If no antenna has sufficient budget, the test skips itself.

A full run needs more restores than two antennas have in one hour. Thus the last of those tests
skip themselves. To run them, wait one hour or restart the service.

### Antenna selection

The USB tests (`test_e2e_device_loss.py`) use the first antenna of `GET /antennas` and find its
USB port from sysfs. The other tests reserve without `interface`, thus the server selects the
antenna. No port is fixed in the code.

## Warning: USB disconnection with an active access point

On the mt7921u antennas in the Wi-Lab VM, a USB authorization immediately after an active access
point lost its antenna caused these problems:

- The firmware timed out.
- The VM stopped for approximately 60 seconds.
- QEMU removed the antenna from the VM.
- The antenna needed a physical reconnection, because the Proxmox host also did not see it.

For this reason the test with an active access point needs its own flag,
`WILAB_E2E_USB_ACTIVE_AP=1`. Set the flag only when a person can go to the machine.

## Long-run stress tests

The tests in `tests/long-run/` create access points continuously through the API for a fixed time
(two hours by default) on every antenna. Then they make sure that nothing stays on the host. The
warning at the top of this document applies to them.

- They need two antennas and an idle service. If an antenna is reserved or not healthy, the test
  fails (it does not skip).
- They use the helpers and the `WILAB_E2E_URL`, `WILAB_E2E_TOKEN`, `WILAB_E2E_CONFIG` and
  `WILAB_E2E_SUDO_FILE` settings of the e2e tests.
- They kill `hostapd` and `dnsmasq` with `sudo`. They do not disconnect USB antennas.
- The Makefile has no target for them.

| Variable | Default | Purpose |
|---|---|---|
| `WILAB_LONG_RUN=1` | off | Enable the suite. Without it, `pytest` skips every test of `tests/long-run/`. |
| `WILAB_LONG_MINUTES` | `120` | Total time of the suite in minutes. Each test gets its share. |
| `WILAB_LONG_SEED` | from the time | Seed of the random selections. |

```bash
WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s
```

| Test | Share of the time | Subject |
|---|---|---|
| `test_sequential_churn` | 15% | One antenna at a time: create with random settings, use, stop. |
| `test_parallel_churn` | 20% | All antennas at the same time, each with its own API client. |
| `test_chaos` | 15% | Cancels, releases during a start, repeated creates, creates that conflict, many reservations, many requests. |
| `test_hold_while_the_other_antenna_churns` | 15% | One access point runs for the full time while the other antenna creates and stops access points. |
| `test_burst_on_every_antenna_with_fault_injection` | 35% | Every antenna in parallel: reserve, 10 to 40 random access points, release. During this, a process kills `hostapd` (SIGSEGV) or `dnsmasq` (SIGKILL) in the watchdog budgets. |
| `test_no_growth_of_memory_descriptors_or_threads` | none | Runs last: compares the memory, the open descriptors and the threads of the service with the values before the first test (PERF-7). |

Each test writes its events to `tests/long-run/results/` (JSON lines; Git ignores this folder).
An answer that the test does not expect is a failure. A start that ends the reservation with
`404` (radio fault, quarantine) is recorded and is not a failure.

## How to add a test

- Put helpers in `tests/e2e-tests/wilab_e2e.py` (`Server` for server actions, `WiLab` for the
  API) and fixtures in `tests/e2e-tests/conftest.py`.
- Reserve antennas only through `wilab.reserve()`. Then the reservations are released at the end.
- If a test needs a flag, mark it with `@pytest.mark.usb`, `@pytest.mark.usb_active_ap`,
  `@pytest.mark.slow` or `@pytest.mark.service_restart`.
- Assert on the API answer (status, `detail.code`, `Retry-After`), on `/status`, and on the
  journal lines that prove the code path, as the tests in the folder do.
