# Reliability: The Watchdog Stays Without the Lock While `GET` Requests Wait for `iw` (FS-17)

**Priority:** 4.1.0  
**Status:** HYPOTHESIS (reproduce it first)  
**Estimated Effort:** ~4 hours  

**Severity:** Medium · **Confidence:** Hypothesis · **Files:**
[wilab/wifi/watchdog.py](../../../wilab/wifi/watchdog.py) (`tick`: `lock.acquire(blocking=False)`),
[wilab/wifi/manager.py](../../../wilab/wifi/manager.py) (`get_status`)

**Problem.** `GET /access-point/{reservation_id}` runs up to three `iw` commands under the lock of the
antenna. With a driver that hangs, each one can take up to 10 s. The API client polls each 1 s to
2 s, and the `GET` requests pass the lock from one to the next. The watchdog and the expiry try the
lock only one time each 5 s. They can always find it busy, on the access point that needs a restore.

**How to reproduce it.** A unit test with a slow fake `iw` and a thread that polls.

**How to correct it.** In `tick()`, wait for the lock for 1 s to 2 s, not zero. Keep the reads of the
channel width and of the TX power for 1.5 s, as the list of the clients does (PERF-2).
