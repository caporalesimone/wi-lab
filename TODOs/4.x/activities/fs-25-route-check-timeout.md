# Reliability: A Timeout of `ip route` Ends a Create (FS-25)

**Priority:** 4.1.0 (found by the long run of 2026-12-01)  
**Status:** NOT STARTED (a decision of the user is necessary)  
**Estimated Effort:** ~2 hours  

**Severity:** Medium · **Confidence:** Confirmed (long run, test `test_chaos`) · **File:**
[wilab/network/subnet.py](../../../wilab/network/subnet.py) (`host_ipv4_networks`)

## What occurred

In the long run of 2026-12-01, 2 of 796 creates of `test_chaos` ended in `start_failed`:

```
code 1013, reason startup_failed, stage null
Cannot check AP subnet against host IPv4 routes: Command timed out: ip -j -4 route show table all
```

Both were on `wls16` (`rtw89_8852be`), at 20:22:37 and 20:24:01 UTC. At the same time:

- At 20:20:31 a hostapd on `wls16` did not stop after `SIGKILL`: it stayed in the kernel.
- The kernel showed firmware timeouts: `mt7921u ... Message ... timeout`,
  `rtw89_hw_scan_offload failed ret -110`, `Polling beacon packet empty fail`.

A driver that waits for its firmware can hold the lock of the kernel network configuration
(RTNL). `ip route` waits for the same lock, and after 5 s Wi-Lab stops it.

The 7 chaos runs before (2026-11-27 to 2026-11-29) had no failure. The code of the check did not
change in 4.1.0.

## Problem

`host_ipv4_networks()` changes the timeout into a `ValueError`. The create fails at once, without a
retry and with `stage: null`. The API client gets `start_failed` for a transient condition of the
host.

## Decision of the user

| Option | Change | Effect for the API client |
|---|---|---|
| A | A timeout of the command is a transient failure: the start retries it (internal retries of a create). | Fewer `start_failed`; the start can be longer. |
| B | A longer timeout for `ip route` (for example 15 s). | Fewer failures, but a slow start when the lock is held. |
| C | Keep the behavior, and give the failure a `stage` and a clear message. | The same failures, easier to read. |

## After the correction

Run the long run again (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`).
