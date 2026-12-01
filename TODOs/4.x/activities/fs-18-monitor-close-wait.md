# Reliability: Each Stop Waits up to 2 s in `HostapdMonitor.close()` (FS-18)

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~2 hours  

**Severity:** Low · **Confidence:** Confirmed (measured: 0.8 s to 1.9 s) · **File:**
[wilab/wifi/hostapd_ctrl.py](../../../wilab/wifi/hostapd_ctrl.py)

**Problem.** `close()` closes the sockets, then does `join`. The thread waits in
`receive(PING_INTERVAL)`, and on Linux the close of the socket from a different thread does not wake
it. The stop, the release, the rollback and the restore keep the lock of the antenna approximately 1 s
more.

**How to correct it.** Wake the thread before the `join`: `shutdown(SHUT_RDWR)` on the event socket,
or a datagram to itself. Do the e2e tests of start and stop.
