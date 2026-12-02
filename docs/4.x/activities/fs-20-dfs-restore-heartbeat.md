# FS-20: A Restore on a DFS Channel Does Not Cause `loop_stalled`

**Release:** 4.1.0  
**Type:** correction (reliability)  

## What changed

The watchdog of each antenna records a heartbeat (`wilab/heartbeat.py`) one time for each check.
A restore runs inside the check, with the internal retries of a create. On a DFS channel each
attempt can wait up to 75 s for the radar check: 3 × 75 s in total, more than the 180 s of
`STALE_AFTER`.

Now the restore records the heartbeat each time the start polls `cancelled`
(`Watchdog._restore_cancelled` in `wilab/wifi/watchdog.py`). The start polls it while it waits for
hostapd, also during the radar check. This applies to the first restore and to the retry of a
failed restore. `test_watchdog.py` checks both.

The heartbeat and the restart by systemd are in [architecture.md](../../architecture.md). The
meaning of `loop_stalled` is in [error-codes.md](../../error-codes.md).

## Why

During a correct restore on DFS, `GET /status` showed `degraded` with `loop_stalled`, and the
journal had an `ERROR` that asked for an operator.

## Not verified

A restore on a DFS channel on the machine did not run.
