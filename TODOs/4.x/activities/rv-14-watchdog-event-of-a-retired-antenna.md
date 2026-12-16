# Wi-Fi: One `Event` Stays for Each Retired Antenna Name (RV-14)

**Priority:** 4.1.2 (moved from 4.4.0 on 2026-12-16: no change of the API contract)  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `wilab/wifi/watchdog.py` (`retire` lines 179 to 184, `_wakeup`)

## What the review found

`retire` removes the antenna from `_watches`, `_pending` and `states`, then calls
`self.wake(device)`. `_wakeup` makes the `threading.Event` in `_wakeups` again with `setdefault`.
Thus one `Event` stays for each interface name that was retired.

The other dictionaries of each antenna are clean after a retirement (the review examined 12 of
them).

The removal is not mechanical: the watcher thread that ends cannot simply remove the `Event`,
because a new watcher for the same name can already use it.

## Why it is important

A very small leak: one object for each antenna name, only when antennas come and go with new names. It matters only for a service that runs for months.

## Options

| Option | Change | Effect |
|---|---|---|
| A | The watcher that ends removes the `Event` only if it is still the same object that it used. | No leak. |
| B | Keep the code and write a comment. | No change. |

## Recommendation

Option B is acceptable. Take option A only with a unit test of a retire followed by a new antenna with the same name.
