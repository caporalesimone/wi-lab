# RV-07: The Stop After a Start Cleans the Antenna Inside the Hold of the Reservation

**Release:** 4.1.2  
**Type:** correction of a defect (found by the review of 2026-12-01)  

## What changed

In `stop_network`, the branch for a start job (`start_failed`, or a start that the stop cancelled)
cleans the leftovers inside `hold_reservation`, as each other change of an antenna. If the
reservation ended meanwhile, the stop answers `404` with the reason. If the antenna is busy, it
answers `503 / 1006` with `Retry-After`. Both answers were already documented for the stop.

The API contract does not change.

## Why

`_release_leftovers` ran outside `hold_reservation`. `manager.release_device` takes the antenna lock
without a time limit and stops the access point in `manager.active`. If the reservation ended
between its read and this line, and another API client reserved the antenna and started an
access point, the stop waited for that start (up to about 40 s) and then stopped the access point
of the other API client. The window was very narrow.

## Tests

`test_the_stop_after_a_start_does_not_clean_an_antenna_of_another_reservation` in
`tests/unit-tests/test_async_create.py`. It fails on the code of 4.1.1.

## Where the details are

- The effect on an API client: [changelog-api.md of 4.1.2, 3.2](../../api/4.1.2/changelog-api.md#32-rv-07-the-stop-after-a-start).
- The answers of the stop: [API client guide, 10.6](../../api/4.1.2/api-client-guide-4.1.2.md#106-stop-the-access-point).
