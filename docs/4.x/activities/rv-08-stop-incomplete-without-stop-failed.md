# RV-08: Each `503 / 1012` of the Stop Sets `stop_failed`

**Release:** 4.2.0  
**Type:** correction of a defect (found by the review of 2026-12-01)  

## What changed

The stop of the leftovers of a start (a cancelled start, or a start whose rollback failed) uses the
same stop as an active access point: `_stop_repeating` in `wilab/api/routes/network.py`.

- The server repeats the stop every 2 s for 15 s. Then it answers `503 / 1012` with
  `Retry-After: 5`.
- `stop_network(client=True)` marks the antenna `stop_failed`. `GET /access-point/{reservation_id}`
  shows `state: stop_failed`.
- A create answers `409 / 1012` while the antenna is `stop_failed`, also when the access point is
  not in `manager.active`.
- A repeated stop after `stop_failed` stops again, also if nothing is left. Then it answers `200`.

The API contract does not change.

## Why

The documents tell that each `503 / 1012` comes after 15 s of server repeats, sets
`state: stop_failed`, and makes a create answer `409 / 1012`. `_release_leftovers` answered
`503 / 1012` immediately and did not set `stop_failed`. Then the read showed `reserved`, and a create
answered `202`: if the leftovers were still there, the antenna went to quarantine.

## Tests

`test_the_1012_of_the_leftovers_sets_stop_failed_as_each_1012` in
`tests/unit-tests/test_async_create.py`. It fails on the code of 4.1.1.

## Where the details are

- The effect on an API client: [changelog-api.md of 4.2.0, 3.3](../../api/4.2.0/changelog-api.md#33-rv-08-503--1012-on-the-stop-of-the-leftovers-of-a-start).
- The answers of the stop: [API client guide, 10.6](../../api/4.2.0/api-client-guide-4.2.0.md#106-stop-the-access-point).
