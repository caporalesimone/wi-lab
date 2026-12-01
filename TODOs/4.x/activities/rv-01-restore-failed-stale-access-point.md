# Reliability: A Stop During `restore_failed` Does Not Always Stop the Retries of the Watchdog (RV-01)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~4 hours, with unit tests  

**Severity:** Medium · **Confidence:** Probable (read from the code, not reproduced) · **Files:** `wilab/wifi/watchdog.py` (`_restore_ap`, `_owe`, `_retry_pending`), `wilab/api/routes/network.py` (`stop_network`, `get_network`)

## What the review found

The documents tell three things about `state: restore_failed`: `active` is `false`,
`DELETE /access-point/{reservation_id}` stops the retries of the watchdog, and a new create is
possible (API client guide 8.7 and 10.6, `docs/error-codes.md`).

One path of the code does not agree. When the cleanup of the watchdog fails and the antenna is
present (for example a hostapd that stays in the kernel), `_restore_ap` calls
`_owe(..., stale=network)`. The old access point stays in `manager.active`. Then:

- `GET /access-point/{reservation_id}` answers `state: restore_failed` with `active: true` and all
  the sections.
- `DELETE /access-point/{reservation_id}` takes the branch "active" of `stop_network`. This branch
  does not call `watchdog.forget`. After the `200`, the restore is still owed, and
  `_retry_pending` starts the access point again.
- A create answers `200` (same body) or `409 / 1008`, not `202`.

The review found this by reading. No test reproduces it.

## Why it is important

An API client that stops an access point must find it stopped. In this case the watchdog starts it
again some seconds later, and the API client does not know.

## Options

| Option | Change | Effect |
|---|---|---|
| A | The stop calls `watchdog.forget` in each branch. A stale access point counts as "not running" for the read and for the create. | The server agrees with the documents. A change of behavior in a rare case; no change of the contract. |
| B | Keep the code. Write the sub-case in the guide and in `error-codes.md`. | No change of the code. The API client must handle one more case. |

## Recommendation

Option A. First write a unit test that reproduces the case (a cleanup that fails with the antenna present, then a stop).

## After the decision

Run the unit tests of the watchdog and the e2e test `test_delete_stops_the_retries_and_keeps_the_reservation`.
