# API: The Stop Cleans the Antenna Without the Hold of the Reservation (RV-07)

**Priority:** 4.1.2  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Probable (read from the code, not reproduced) · **Files:** `wilab/api/routes/network.py` (`stop_network`, lines near 777), `wilab/wifi/manager.py` (`release_device`)

## What the review found

In the branch `job is not None` of `stop_network`, `_release_leftovers(manager, device_id)` runs
outside `hold_reservation`. Each other change in this file runs inside it.

`manager.release_device` takes the antenna lock without a time limit and stops what is in
`manager.active` for the antenna. If the reservation ends between `resolve_reservation` and this
line, and a different API client reserves the antenna and starts an access point, this request:

- waits for that start (up to about 40 s, against the rule of 5 s), and then
- stops the access point of the other API client.

The window is very narrow.

## Why it is important

It is the only change of an antenna that the reservation does not protect.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Put the lines inside `with hold_reservation(reservation_mgr, reservation):`. | The stop can answer `404` or `503 / 1006` here. The two answers are already documented for the stop. |
| B | Keep the code and write a comment about the window. | No change. |

## Recommendation

Option A.
