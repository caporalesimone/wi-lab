# RV-10: The QoS Bodies Are Strict

**Release:** 4.2.0  
**Type:** correction of a defect (found by the review of 2026-12-01); a change of the contract of
the experimental QoS operations (decision of the user, 2026-12-17)  
**File:** [wilab/models.py](../../../wilab/models.py) (`QosQualityAdvanced`, `QosProfileStartRequest`)

## What changed

Option A of the review. The two models of the body of `start_qos_profile` have `strict=True`, as
the other bodies. `{"download_speed_kbit": "1000"}` and `true` for a number answer `422`.

`advanced.delay_distribution` is an enum: JSON gives it as a string, thus this field is not
strict. The enum still refuses a value that is not in its list. The catalogue files load as
before.

## Why

The Swagger introduction, the API client guide and the API reference tell that each body is
strict. The QoS bodies did not obey. No API client uses QoS now: the user permits the change in
4.2.0.

## Where the facts are

- The effect on an API client: [changelog-api.md of 4.2.0, 2](../../api/4.2.0/changelog-api.md#2-changes-of-the-contract).
- The fields: [API reference, `start_qos_profile`](../../api/4.2.0/api-4.2.0.md#start_qos_profile).

## Tests

`tests/unit-tests/test_strict_types.py`: the QoS start refuses the values of another type, and still
takes `delay_distribution` as a string. The first test fails on the code of 4.1.1.
