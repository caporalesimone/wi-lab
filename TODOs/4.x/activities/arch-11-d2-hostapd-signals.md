# Reliability: A hostapd That a Signal Stops Is a Radio Fault (ARCH-11 D2)

**Priority:** 4.3.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed · **File:** [wilab/wifi/hostapd.py](../../../wilab/wifi/hostapd.py)
(`HostapdManager._check_process`)

**What exists.** `HostapdSegfault` is a radio fault: retries, then quarantine and USB reset.
`docs/troubleshooting.md` Issue 7 gives the cause, the core dump and `make reload-drivers`.

**Problem.** `_check_process` knows only `-SIGSEGV`. A hostapd that stops with SIGABRT (an internal
`assert`), SIGBUS or SIGILL exits with `-6`, `-7` or `-4`. It goes to the generic branch
`HostapdError("hostapd exited with code -6")`: a configuration error, thus `start_failed` with
`stage: hostapd`, no retry, no quarantine, and a message without information. The watchdog shows
the same raw number for an active access point ("exited with code -11 on an active network").

**How to correct it.**

| # | Change | Effect |
|---|---|---|
| a | In `_check_process`, each negative code (death by a signal) becomes `HostapdCrash(HostapdRadioFailure)`. `HostapdSegfault` becomes a special case of it. The signals that Wi-Lab sends (stop, cancel) stay `HostapdCancelled`. | SIGABRT, SIGBUS and SIGILL get retries and then quarantine, as SIGSEGV. |
| b | The message gives the name of the signal (`signal.Signals(-code).name`) and a hint: driver or firmware, `dmesg`, `make reload-drivers`. | The journal and `restarts.last_reason` are clear. No more "code -11". |
| c | The same name of the signal in the message of the watchdog for an active access point. | The same diagnosis for the start and the repair. |
| d | Unit tests: SIGSEGV, SIGABRT, and the SIGKILL of a cancel (it must not become a radio fault). | — |

Approximately one hour. Change (a) changes the behavior that the API client sees in a rare case
(`start_failed` becomes retries, then `404 reservation_invalidated`), but no endpoint, field or code
changes.
