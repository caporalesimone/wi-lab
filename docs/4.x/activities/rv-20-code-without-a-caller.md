# RV-20: Code Without a Caller and Wrong Texts

**Release:** 4.2.0  
**Type:** cleanup (found by the review of 2026-12-01; option B, decision of the user 2026-12-17)  
**Files:** [wilab/precheck.py](../../../wilab/precheck.py), [wilab/api/routes/qos_profile.py](../../../wilab/api/routes/qos_profile.py)

## What changed

Option B: remove the texts that are wrong and the functions without a caller; keep the defensive
branches.

| Where | Decision |
|---|---|
| `wilab/precheck.py`, `wpa_supplicant_findings` | Removed, with its test: no production caller. `warn_wpa_supplicant` and its test stay. |
| `wilab/api/routes/qos_profile.py`, the `404` texts of `start_qos_profile` ("or profile not found") and `stop_qos_profile` ("no active profile") | Removed: they were wrong (an unknown profile is a `422`, no active profile is `409 / 1011`), and `document_errors` replaces each `404` of a path with `{reservation_id}`. Swagger does not change. |
| `wilab/network/commands.py`, `ForegroundProcess.stop`, the outer `except subprocess.TimeoutExpired` | Kept: a defensive branch. |
| `wilab/wifi/watchdog.py`, `_restart`, the last `else "network_check_failed"` | Kept: a defensive branch. |
| `wilab/wifi/discovery.py`, a `return []` that cannot be reached | Kept: a defensive branch. |
| The other `404` entries of the routes with `{reservation_id}`, and the `503` of the QoS router | Kept: their texts are not wrong, and they have no effect on the schema. |

## Tests

`tests/unit-tests/test_api_contract.py` (the contract snapshot) passes without a change: the schema
is the same. `tests/unit-tests/test_precheck.py` passes without the removed function.
