# RV-03: The Repeats Have a Time Limit, Not a Number

**Release:** 4.1.0  
**Type:** correction of the API client guide (found by the review of 2026-12-01)  

## What changed

The API client guide gives a time limit for each operation, not a number of repeats:

- 10 minutes for the reserve (`503 / 1002`, `503 / 1006`).
- 2 minutes for the create, the read, Internet and the QoS profile (`503 / 1006`).
- 2 minutes for the stop (`503 / 1006`, `503 / 1012`). Then the API client releases the
  reservation.

The API client does not start a repeat that goes after the limit. The longest block of an
operation is the limit plus the longest time before the server answers.

The recommended HTTP timeout for the stop and the release is 120 s (before: 60 s). The guide
tells that the server does not limit the stop and the release to a fixed time.

`send()` of the reference client uses a deadline (`monotonic()`) and the same limits.

The server does not change.

## Why

The guide gave "30 times (60 s)" and "12 times (60 s)". The 60 s counted only the `Retry-After`
waits. Each `503` comes after a wait in the server (5 s for the antenna lock, 10 s for the same
`Idempotency-Key`, up to 30 s to cancel a start, 15 s of stop repeats). Thus the real time was
up to some minutes. Also, `send()` repeated 30 times for each code, against the tables.

A time limit does not depend on the waits in the server. The team of the API client agreed the
limits (one limit for each operation, not for each code).

## Where the details are

- The limits and the rules: [API client guide, 14](../../api/4.1.1/api-client-guide-4.1.1.md#14-times-and-timeouts).
