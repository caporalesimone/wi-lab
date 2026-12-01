# API: The Error Schema Does Not Have `ended_reason` (RV-12)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~30 minutes  

**Severity:** Low · **Confidence:** Confirmed (the generated `/openapi.json`) · **Files:** `wilab/api/errors.py` (`ERROR_SCHEMAS`), `tests/unit-tests/data/api-contract-4.1.json`

## What the review found

`ErrorDetail` lists `code`, `reason`, `message`, `next_available_at` and `next_available_in`.
The answer `409 / 1014` (`idempotency_key_conflict`) also has `ended_reason`. The schema permits
more properties (`additionalProperties: true`), thus the answer is valid, but a generated API
client does not get the field.

## Why it is important

A generated API client cannot read why the key is refused without an untyped access.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Add the property `ended_reason` (`string` or `null`, "Only with code 1014") to `ErrorDetail`. | The schema agrees with the answers. The contract snapshot changes (an addition). |
| B | Keep the schema. | No change. |

## Recommendation

Option A.

## After the decision

Update the contract snapshot with `WILAB_UPDATE_CONTRACT=1 .venv/bin/pytest tests/unit-tests/test_api_contract.py`.
