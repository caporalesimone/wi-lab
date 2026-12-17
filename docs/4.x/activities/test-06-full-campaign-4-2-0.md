# TEST-06: The Full Test Campaign of 4.2.0

**Release:** 4.2.0  
**Type:** test on the machine (2026-12-17, 00:58Z to 04:40Z)  
**Code:** the last code of 4.2.0, after a restart of the service. The checks before the first
restart (H-06 and NET-14 step 5) used the code before RV-10.  
**Antennas:** `wlx7419f8176286` (antenna-1, `mt7921u`), `wlx7419f817651c` (antenna-2, `mt7921u`),
`wls16` (internal, `rtw89_8852be`).

## Results

| Test | Command | Result |
|---|---|---|
| H-06, NET-14 step 5 | `systemctl kill -s SIGKILL wi-lab` with two active access points, then a start | Passed. The precheck found 9 old rules and removed them. After the start: no Wi-Lab rule in `iptables` (filter and nat) or `ip6tables`, no hostapd or dnsmasq, `/run/wilab` empty, no address on the antennas, `health: good`. |
| e2e | `WILAB_E2E_SLOW=1 WILAB_E2E_RESTART=1 make test-e2e` (3 antennas) | 76 passed, 0 failed, 6 skipped (5 USB disconnection, 1 no xtables lock with nf_tables). 23.5 min. |
| Long run | `WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s` | 6 passed, `failures=0` in each test. 2 h 1 min. See "The long run". |
| ARCH-11 D1 | `make stop`, `make reload-drivers`, `make start` | Passed. `OK mt7921u: reloaded (wlx7419f8176286, wlx7419f817651c)` and `OK rtw89_8852be: reloaded (wls16)`. After the start: 3 free antennas, `health: good`. `test_create_delete_cycles_on_all_antennas` passed. |
| USB disconnection | `WILAB_E2E=1 WILAB_E2E_USB=1 .venv/bin/pytest tests/e2e-tests/test_e2e_device_loss.py` | 3 passed. |
| WD-4, slow | The same, with `WILAB_E2E_SLOW=1`, `test_unavailable_antenna_is_reprobed_without_restart` | Failed: a defect of the test. See "The failed test". |

## The long run

| Test | Time | Result |
|---|---|---|
| `test_sequential_churn` | 18.2 min | 79 access points up, 0 failures. |
| `test_parallel_churn` | 24.2 min | 324 up, 0 failures. |
| `test_chaos` | 18.1 min | 1648 chaos actions, 824 up, 0 failures. |
| `test_hold_while_the_other_antenna_churns` | 18.2 min | 68 holds correct, 86 up, 0 failures. |
| `test_burst_on_every_antenna_with_fault_injection` | 42.6 min | 953 up, 12 hostapd kills, 12 recovered by the watchdog, 1 reservation lost, 0 failures. |
| `test_no_growth_of_memory_descriptors_or_threads` | — | Threads 14 → 14, file descriptors 14 → 15, RSS 69.5 MB → 97.6 MB (in the limit of the test). |

The lost reservation was a real fault of the firmware. At 03:40:50Z, hostapd on antenna-1 did not
start in 10 s, and it stayed stuck in the kernel after `SIGKILL`. The server invalidated the
reservation (`404 reservation_invalidated`) and started the USB recovery. The first attempt
recovered the antenna in 5 s. This is the correct behavior for a radio failure.

## The failed test

`test_unavailable_antenna_is_reprobed_without_restart` (WD-4) disconnects antenna-1 until the USB
recovery stops, and then waits for a re-probe. The server did this:

1. 04:29:35Z: "USB recovery exhausted", the antenna is `unavailable`.
2. 04:29:46Z: the discovery retired the antenna, because its interface was gone for 4 scans (WD-5,
   since 4.0.0).
3. The test waited 60 s for a line of the re-probe. A retired antenna has no re-probe: the test
   failed.
4. 04:30:46Z: after the test connected the antenna again, the discovery added it again as a free
   antenna.

The server obeys the design of WD-5: an antenna that goes away is removed, and it is added again
when it comes back. The test was written for WD-4, before WD-5, and was not run with
`WILAB_E2E_USB=1` and `WILAB_E2E_SLOW=1` after WD-5. The test must change. The server does not.
