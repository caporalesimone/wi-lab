# RV-13: The Thread of the hostapd Monitor Survives an Unexpected Error

**Release:** 4.2.0  
**Type:** correction of a defect (found by the review of 2026-12-01)  

## What changed

Option A of the review, with option B inside it:

- `HostapdMonitor._run` (`wilab/wifi/hostapd_ctrl.py`) puts the body of its loop in
  `try/except Exception`, as the other background loops (WD-9). After an unexpected error, it logs
  the traceback one time for the same error, marks the connection lost (this wakes the watchdog),
  waits 0.2 s and connects again.
- `_handle` uses `partition(">")`, not `split(">", 1)[1]`: a message that starts with `<` and has no
  `>` gives no event and no `IndexError`.

The behavior that the API client sees does not change.

## Why

If the thread ended, `_connected` stayed set, the `PING` stopped, and nobody connected again after
the next failed request. The probes then used `hostapd_cli` for the life of the access point, and
the early wake of the watchdog was lost. Nobody saw it, because the API client got no failure.

## Tests

`test_a_message_without_the_end_of_the_level_is_ignored` and
`test_an_unexpected_error_does_not_end_the_thread` in `tests/unit-tests/test_hostapd_ctrl.py`. They
fail on the code of 4.1.1.

## Where the details are

- The control connection: [architecture.md, Control connection to hostapd](../../architecture.md#control-connection-to-hostapd-perf-4).
