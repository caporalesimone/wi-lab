# API: `null` for `internet` and `captive_portal` in the Create Body Answers `422` (RV-02)

**Priority:** 4.1.0  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Medium · **Confidence:** Confirmed (pydantic validation run by the review) · **Files:** `wilab/models.py` (`NetworkCreateBody`, lines near 380), `docs/api-4.1.0.md` (`create_access_point`), `tests/unit-tests/test_api_md.py`

## What the review found

`docs/api-4.1.0.md` gives the Default "`null` (all the defaults)" for the objects `internet` and
`captive_portal` of the create body. The rules for all the operations tell: "Send `null` or the
default for an optional field that you do not use."

The code does not accept `null` for these two objects. The two fields use `default_factory` in
strict mode: `"internet": null` answers `422` ("Input should be a valid dictionary or instance of
InternetSettings").

`test_api_md.py` makes the Default cell start with `null` when the schema has no default value.
Thus the test keeps the wrong text.

## Why it is important

An API client that obeys the rule "show every field" and sends `null` gets a `422` on a valid
request.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Accept `null` for the two objects (the same as the object with the defaults). | The document and the test become true. The contract gets wider: no API client breaks. |
| B | Keep the code. Change the two Default cells to "an object with the defaults; `null` is not accepted", change the general rule, and adapt `test_api_md.py`. | No change of the contract. The rule "send `null`" gets an exception. |

## Recommendation

Option A: it is the smaller surprise for the API client, and it is only an addition to the contract.

## After the decision

Update the contract snapshot (`WILAB_UPDATE_CONTRACT=1`) if the schema changes, and the examples of Swagger.
