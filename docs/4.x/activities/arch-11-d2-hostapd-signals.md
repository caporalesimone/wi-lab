# ARCH-11 D2: A hostapd That a Crash Signal Stops Is a Radio Failure

**Release:** 4.2.0  
**Type:** correction of a defect  
**File:** [wilab/wifi/hostapd.py](../../../wilab/wifi/hostapd.py) (`HostapdManager._check_process`)

## What changed

Before, `_check_process` knew only `SIGSEGV`. A hostapd that stopped with `SIGABRT` (an internal
`assert`), `SIGBUS` or `SIGILL` went to the generic branch: a configuration error, thus
`start_failed` with `stage: hostapd`, no retry, no quarantine, and the message
"hostapd exited with code -6".

Now:

| Exit of hostapd | Exception | Result |
|---|---|---|
| `SIGSEGV` | `HostapdSegfault`, a subclass of the new `HostapdCrash` | Radio failure, as before. |
| `SIGABRT`, `SIGBUS`, `SIGILL`, `SIGFPE` | `HostapdCrash` (a subclass of `HostapdRadioFailure`) | Radio failure: retries, then quarantine. |
| `SIGTERM`, `SIGKILL`, `SIGINT`, `SIGHUP` | `HostapdError` ("stopped by signal ...") | Not a radio failure. These signals come from a stop (Wi-Lab, systemd, an administrator), not from the radio. |

Each message of a death by a signal gives the name of the signal (`describe_exit`), with a hint for
a crash: driver or firmware, `journalctl -k`, `make reload-drivers`. The journal lines of a
hostapd that died on an active access point (watchdog) give the same name.

## Why

A crash of hostapd is a symptom of a driver or firmware failure, not of the request. The API
client guide already told that a hostapd crash is a radio failure.

## Where the facts are

- The effect on an API client: [changelog-api.md of 4.2.0, 3.5](../../api/4.2.0/changelog-api.md#35-arch-11-d2-a-hostapd-crash-by-a-signal-other-than-sigsegv).
- The classification of each exit: [architecture.md](../../architecture.md), the table of the results of hostapd.
- The rules for an API client: [API client guide, 11](../../api/4.2.0/api-client-guide-4.2.0.md#11-radio-failures-such-as-a-hostapd-crash).

## Tests

`tests/unit-tests/test_wifi.py`: each crash signal is a radio failure with its name; each stop
signal is not; `describe_exit`; the journal line of a dead hostapd. They fail on the code of 4.1.1.
