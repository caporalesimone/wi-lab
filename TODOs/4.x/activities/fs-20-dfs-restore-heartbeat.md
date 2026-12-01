# Reliability: A Restore on a DFS Channel Can Be Longer Than `STALE_AFTER` (FS-20)

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed (calculation) · **Files:**
[wilab/heartbeat.py](../../../wilab/heartbeat.py), [wilab/wifi/watchdog.py](../../../wilab/wifi/watchdog.py)

**Problem.** The watchdog restores with `allow_internal_retry=True` inside `tick()`. On DFS this can
take up to 3 × 75 s, more than the 180 s of `STALE_AFTER`. `/status` becomes `degraded` with
`loop_stalled`, and the journal has an `ERROR` for a correct restore.

**How to correct it.** Record the heartbeat inside the restore, at each attempt.
