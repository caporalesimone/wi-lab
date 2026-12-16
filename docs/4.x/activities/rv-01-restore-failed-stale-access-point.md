# RV-01: A Stop During `restore_failed` Stops the Retries of the Watchdog

**Release:** 4.1.2  
**Type:** correction of a defect (found by the review of 2026-12-01)  

## What changed

When the cleanup of the watchdog fails and the antenna is present, the old access point stays
in `manager.active` while the watchdog owes a restore. The server now treats this access point as
"not running":

- `NetworkWatchdog.stale()` gives this access point.
- `GET /access-point/{reservation_id}` answers `restore_failed` with `active: false` and the sections
  `null`.
- `DELETE /access-point/{reservation_id}` calls `watchdog.forget` before the stop, in each branch. The
  device lock that the stop holds keeps the watchdog out until the stop ends.
- A create answers `202`. The start job cleans the old access point first. If this cleanup fails
  too, the antenna goes to quarantine (`reservation_invalidated`), as for the second failed cleanup
  of the watchdog (ARCH-10).
- Internet and the QoS profile answer `409 / 1007` (`manager.active_status` gives `None`).

The API contract does not change.

## Why

The documents tell that `restore_failed` has `active: false`, that a stop stops the retries of the
watchdog, and that a create is possible. In this case the stop took the branch "active" without
`watchdog.forget`. After the `200`, the watchdog started the access point again, and the API
client did not know.

## Tests

Unit tests in `tests/unit-tests/test_watchdog.py` (section RV-01): the read, the stop and the ticks
after it, Internet, the create, and the create when the cleanup fails again. The tests fail on
the code of 4.1.1.

## Where the details are

- The effect on an API client: [changelog-api.md of 4.1.2, 3.1](../../api/4.1.2/changelog-api.md#31-rv-01-restore_failed-after-a-cleanup-that-failed).
- The rules of `restore_failed`: [API client guide, 8.7](../../api/4.1.2/api-client-guide-4.1.2.md#87-read-the-access-point-and-the-watchdog).
