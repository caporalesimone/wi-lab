# TEST-02: The Stop of the Service With Two Active Access Points (STAB-8)

**Release:** 4.1.0  
**Type:** test on the machine  
**Date:** 2026-12-01  

## What was tested

Two access points were active. `systemctl stop wi-lab` must take less than 60 s, and the journal
must not show "stop-sigterm timed out".

The e2e test `test_service_stop_stops_the_access_points_itself`
(`tests/e2e-tests/test_e2e_unclean_restart.py`) did the stop in the run of
[TEST-01](test-01-e2e-run.md). The duration comes from the journal.

## Result

**Passed.**

| Journal line | Time |
|---|---|
| `Stopping wi-lab.service` | 19:30:16.391 |
| `Shutting down all networks` | 19:30:16.590 |
| `All networks shut down` | 19:30:16.965 |
| `Stopped wi-lab.service` | 19:30:16.971 |

The stop took 0.58 s. The journal has no "timed out" and no `SIGKILL`. No hostapd and no dnsmasq
stayed.

The stop of the service is in [architecture.md](../../architecture.md).
