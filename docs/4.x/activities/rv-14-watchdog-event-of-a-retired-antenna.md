# RV-14: The Watcher of a Retired Antenna Removes Its Wake-up

**Release:** 4.2.0  
**Type:** correction of a small memory leak (found by the review of 2026-12-01)  

## What changed

Option A of the review. When the watcher thread of a retired antenna ends
(`NetworkWatchdog._watch`), it calls `_drop_wakeup`. This removes the wake-up `Event` of the
interface name, under the lock of the wake-ups, only if the registry has no device with this name.
If the antenna came back, its new watcher uses the `Event`, and it stays.

The behavior that the API client sees does not change.

## Why

`retire` removes the antenna from `_watches`, `_pending` and `states`, then wakes the watcher.
`wake` makes the `Event` again with `setdefault`. Thus one `Event` stayed for each interface name
that was retired. It matters only for a service that runs for months, with antennas that come and
go with new names.

## Tests

`test_the_watcher_of_a_retired_antenna_removes_its_wakeup` (it fails on the code of 4.1.1) and
`test_the_wakeup_stays_when_the_antenna_came_back` in `tests/unit-tests/test_watchdog.py`.
