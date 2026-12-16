# RV-09: Each Time in the API Is in Whole Seconds

**Release:** 4.1.0  
**Type:** correction of the answers (found by the review of 2026-12-01)  

## What changed

Each time that the API sends has the format `YYYY-MM-DDTHH:MM:SSZ`, with 20 characters and no
fraction of a second. The time of an event is rounded down. A deadline (`expires_at`,
`frees_at`, `next_available_at`) is rounded up to the next second.

Two functions in `wilab/timestamps.py` make the conversion: `utc_timestamp` for an event and
`utc_deadline` for a deadline. They replace `format_utc_timestamp`. A test makes sure that no
other module formats a time.

The type of the fields does not change: each one is a string, or `null`.

## Why

The documents and each example showed whole seconds. But most of the answers had microseconds
(`2026-12-01T23:00:49.062288Z`), and no fraction when it was exactly 0. Thus an API client that
read the time with a fixed format failed. Only `started_at` was in whole seconds.

A deadline is rounded up: an API client that waits until it is not early, and does not get the
same refusal again.

## Where the details are

- The rule and the list of the fields: [architecture, Times in the API](../../architecture.md#times-in-the-api).
- The contract for the API client: [api-4.1.1.md, Rules for all the operations](../../api/4.1.1/api-4.1.1.md#rules-for-all-the-operations).
