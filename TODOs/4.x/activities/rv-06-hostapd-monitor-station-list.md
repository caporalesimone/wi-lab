# Wi-Fi: The Station List of the hostapd Monitor Has No Reader (RV-06)

**Priority:** 4.1.2  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** A: ~1 hour. B: ~4 hours, with an e2e check  

**Severity:** Medium · **Confidence:** Confirmed · **Files:** `wilab/wifi/hostapd_ctrl.py` (`stations`, `enabled`, `_read_stations`), `wilab/wifi/hostapd.py` (`HostapdManager.stations`, `control_connected`), `wilab/wifi/clients.py` (`ClientLister._read`)

## What the review found

`HostapdMonitor` follows the events `AP-STA-CONNECTED` and `AP-STA-DISCONNECTED` and keeps the
list of the stations. After each connection it reads the full list with `STA-FIRST` and
`STA-NEXT`.

No production code reads this list. `HostapdManager.stations()` and `control_connected()` have no
caller in `wilab/` or in `tests/`. Only `tests/unit-tests/test_hostapd_ctrl.py` calls
`HostapdMonitor.stations()`, `enabled()` and `wait_connected()`. The only production reader of the
monitor is `probe()`, through `status()`. The docstring of the module tells about readers that do
not exist.

At the same time, `ClientLister._read` runs `iw dev <interface> station dump` under the antenna
lock for each read that is not in the cache. This is the pressure on the lock that FS-17
decreased.

## Why it is important

Code without a reader is a cost at each change. And the data that can remove one `iw` call from each read is already there.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Remove the station tracking, the two methods of `HostapdManager` and their tests. | Less code. No change of behavior. |
| B | `ClientLister` uses the list of the monitor, and `iw` only when the monitor is not connected. | One `iw` command less under the lock for each read. The source of the client list changes: it needs an e2e check with a real client. |

## Recommendation

Option B if the lock pressure of the polling is still a problem after FS-17; else option A.

## After the decision

With B: run `tests/e2e-tests` and a test with a real client (the list must agree with `iw station dump`).
