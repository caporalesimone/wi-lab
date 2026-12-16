# RV-06: The hostapd Monitor Does Not Keep the List of the Stations

**Release:** 4.1.2  
**Type:** removal of code without a reader (found by the review of 2026-12-01)  

## What changed

Option A of the review: the station tracking goes away.

- `HostapdMonitor` (`wilab/wifi/hostapd_ctrl.py`) does not read `STA-FIRST`/`STA-NEXT` after a
  connection, and it does not follow `AP-STA-CONNECTED` and `AP-STA-DISCONNECTED`. It keeps only
  the state of the access point (`STATUS`, `AP-ENABLED`, `AP-DISABLED`).
- `HostapdManager.stations()` and `control_connected()` go away.

The behavior does not change. The client list still reads `iw dev <interface> station dump`
(`wilab/wifi/clients.py`).

## Why

No production code read the list. Only the unit tests of the monitor called it. Code without a
reader is a cost at each change.

Option B (the client list uses the list of the monitor, and `iw` only when the monitor is not
connected) removes one `iw` command under the antenna lock for each read. It changes the source of
the client list. It is not done: no measurement shows that the lock pressure is still a problem
after FS-17.

## Tests

`tests/unit-tests/test_hostapd_ctrl.py`: the monitor connects without `STA-FIRST`, station events
change nothing, `AP-ENABLED` and `AP-DISABLED` change the state, and the reconnection reads `STATUS`
again.

## Where the details are

- The control connection: [architecture.md, Control connection to hostapd](../../architecture.md#control-connection-to-hostapd-perf-4).
