# Code: Functions and Branches Without a Caller (RV-20)

**Priority:** 4.6.0  
**Status:** DECIDED by the user on 2026-12-17 (option B). Do it without other questions.  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed (search of the callers) · **Files:** `wilab/precheck.py`, `wilab/network/commands.py`, `wilab/wifi/watchdog.py`, `wilab/wifi/discovery.py`, `wilab/api/routes/*.py`

## What the review found

The review removed the dead code that was clear. These cases stay, because each one can be a
deliberate defence:

| Where | What | Note |
|---|---|---|
| `wilab/precheck.py`, `wpa_supplicant_findings` (lines 131 to 138) | No production caller; only `warn_wpa_supplicant` is used. A test calls it. | Remove it with its test, or keep it. |
| `wilab/network/commands.py`, `ForegroundProcess.stop` (lines 150 to 151) | The outer `except subprocess.TimeoutExpired` cannot be reached: the inner handlers catch the two waits. | A defence, or noise. |
| `wilab/wifi/watchdog.py`, `_restart` (lines 306 to 311) | The last `else "network_check_failed"` cannot be reached: `restart_network` is always set with `restart_reason`. | A defence, or noise. |
| `wilab/wifi/discovery.py` (line 168) | A `return []` that cannot be reached. | — |
| `wilab/api/routes/*.py`, the `404` entries of `responses` for paths with `{reservation_id}` | `document_errors` replaces them at the build of the schema. Three of the texts are wrong (`qos_profile.py` lines 161 and 278). | Remove them, or keep them as a mark that the status is documented. |
| `wilab/api/routes/qos_profile.py` (line 79) | The `responses={503: ...}` of the router is replaced by the `503` of each route. | — |

## Why it is important

Each one is small. Together they make the code harder to read, and the wrong texts can come back if `document_errors` changes.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Remove all of them (and the tests that call only them). | Less code. |
| B | Remove only the texts that are wrong and the functions without a caller; keep the defensive branches. | A middle way. |
| C | Keep all. | No change. |

## Recommendation

Option B.

## Decision of the user (2026-12-17)

Option B: remove the texts that are wrong and the functions without a caller; keep the defensive
branches.
