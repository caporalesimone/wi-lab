# FS-18: No Wait of up to 2 s at Each Stop

**Release:** 4.1.0  
**Type:** correction (reliability)  

## What changed

The thread of `HostapdMonitor` (`wilab/wifi/hostapd_ctrl.py`) waits for an event of hostapd in
`receive(PING_INTERVAL)`, 2 s at most. Before, `close()` closed the sockets and then waited for the
thread. On Linux, the close of a socket from a different thread does not wake a `recv()`. Thus each
stop waited for the end of the timeout: from 0.8 s to 1.9 s (measured).

Now `ControlSocket.close()` does `shutdown(SHUT_RDWR)` before the close. The shutdown wakes the
thread immediately. `test_hostapd_ctrl.py` checks that `close()` takes less than 0.5 s with the
real `PING_INTERVAL`.

## Why

The stop, the release, the rollback and the restore keep the lock of the antenna during the
close. Each of them kept the lock approximately 1 s more than necessary.

## Not verified

The e2e tests of start and stop on the machine did not run.
