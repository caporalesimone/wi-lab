# Testing: Acceptance Test of the Series 4 (H-12)

**Priority:** 4.4.0  
**Status:** NOT STARTED  
**Estimated Effort:** 7 days on the machine, plus the preparation  

## Description

An access point is active for 7 days. Each minute, a client connects, gets an address, reaches the
Internet and records the result.

H-12 is the acceptance test of the series 4: no correction is sufficient if an access point does not
stay up for one week.

## What is necessary

- A client near the machine that can connect each minute (for example a small computer with a
  Wi-Fi adapter and a script).
- A reservation without limit, or a reservation of 7 days (`allow_unlimited_reservation` or
  `max_timeout` in `config.yaml`).
- The monitoring of [machine-tests.md](machine-tests.md) (runs through the API) for all the test.

## Result

- The list of the connections that failed, with the time and the cause.
- `restarts` of the access point, and each `degraded` state of `GET /status`.
- The memory, the file descriptors and the threads of the service at the start and at the end.
