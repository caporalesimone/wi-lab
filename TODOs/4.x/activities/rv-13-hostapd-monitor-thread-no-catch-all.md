# Wi-Fi: The Thread of the hostapd Monitor Has No Catch-All (RV-13)

**Priority:** 4.1.2 (moved from 4.4.0 on 2026-12-16: no change of the API contract)  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Hypothesis for the cause (hostapd does not send such a message) · **Files:** `wilab/wifi/hostapd_ctrl.py` (`_run` lines 185 to 197, `_handle` line 267)

## What the review found

Each other background loop of Wi-Lab survives an unexpected exception (WD-9). `_run` does not.

The only raise that the review found is `message.split(">", 1)[1]` in `_handle`: an `IndexError`
for a datagram that starts with `<` and has no `>`. hostapd does not send that.

If the thread ends, `_connected` stays set, the PING stops, and after the next failed request
nobody connects again. The probes then use `hostapd_cli` for the life of the access point, and
the early wake of the watchdog is lost. The API client sees no failure.

## Why it is important

A silent loss of the fast path. No fault for the API client, thus nobody sees it.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Put the body of the loop in `try/except Exception`: write the error one time, mark the connection lost, continue. | The same rule as the other loops. |
| B | Correct only the split (use `partition`). | The known cause goes away. A different unexpected error still ends the thread. |

## Recommendation

Option A, with B inside it.
