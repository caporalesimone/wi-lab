# API Client Guide: The Repeat Counts Do Not Give the Times That the Guide Tells (RV-03)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~2 hours (documents and the reference client)  

**Severity:** Medium · **Confidence:** Confirmed (calculation from the constants) · **Files:** `docs/api-client-guide-4.1.0.md` (chapters 10, 12, 14, 15), `wilab/api/dependencies.py` (`DEVICE_BUSY_TIMEOUT`), `wilab/reservation.py` (`KEY_WAIT_TIMEOUT`), `wilab/api/routes/network.py` (`STOP_RETRY_BUDGET`)

## What the review found

The answer tables of chapter 10 give a number of repeats with a time: "30 times (60 s)" for
`503 / 1006`, "12 times (60 s)" for `503 / 1012`. The time counts only the `Retry-After` waits.

Each `503 / 1006` answer comes after a wait in the server: 5 s for the antenna lock, 10 s for a
request with the same `Idempotency-Key`, up to 30 s for a stop that cancels a start. Each
`503 / 1012` comes after 15 s of server repeats. The real times are approximately:

| Case | Guide | Real |
|---|---|---|
| `503 / 1006`, 30 repeats | 60 s | about 3.5 minutes (30 x 7 s) |
| Reserve with the same key | 60 s | about 6 minutes |
| Stop during a start | 60 s | up to 16 minutes |
| `503 / 1012`, 12 repeats | 60 s | about 4 minutes |

Chapter 14 gives the server waits, thus chapters 10 and 14 do not agree. The reference client of
chapter 15 (`send()`) repeats 30 times for each code, while the tables tell 60 for `1002` and 12
for `1012`.

## Why it is important

An API client that implements the counts waits much longer than its developer expects. A test can stay blocked for minutes.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Keep the counts. Correct the times in the tables. | The documents become true. The API client waits some minutes in the worst case. |
| B | Give the limit as elapsed time (for example 60 s or 120 s) and remove the counts. | The simplest rule for the API client. The reference client uses a deadline. |
| C | Lower the counts (about 9 repeats) to stay near 60 s. | The times of today stay true. More small numbers to maintain. |

## Recommendation

Option B: one deadline for each operation is easy to implement and does not depend on the server waits. Change `send()` in chapter 15 in the same commit.
