# API: The QoS Bodies Are Not Strict (RV-10)

**Priority:** 4.4.0  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01). A change of the QoS routes is accepted without reserve (user, 2026-12-16): no API client uses QoS now.  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed (probe) · **Files:** `wilab/models.py` (`QosQualityAdvanced` near line 619, `QosProfileStartRequest` near line 704), `tests/unit-tests/test_strict_types.py`

## What the review found

`QosQualityAdvanced` and `QosProfileStartRequest` have `extra="forbid"` without `strict=True`.
`{"download_speed_kbit": "1000"}` and `{"download_speed_kbit": true}` pass the validation.

The Swagger introduction ("JSON types are strict"), the guide and `docs/api/4.1.2/api-4.1.2.md` tell that
each body is strict. `test_strict_types.py` has no QoS case.

## Why it is important

The documents tell a rule that one group of operations does not obey. QoS is experimental, thus the risk is low.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Add `strict=True` to the two models and a test. | One rule for all the bodies. A change of the contract of an experimental group. Make sure that the catalogue files still load. |
| B | Write the exception for QoS in the two documents. | No change of the code. |

## Recommendation

Option A, or leave it for the QoS release (4.7.0) and take option B now.
