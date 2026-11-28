# Refactoring: Pydantic Models for the API Answers

**Priority:** 5.0.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~2 days  

## Description

Wi-Lab uses pydantic for the configuration, the request bodies and the response schemas. Some
answers are built as a `dict` first. Pydantic validates them only when FastAPI sends them
(`response_model`). A wrong key in such a `dict` shows only at runtime. The API contract snapshot
and the unit tests find a part of these errors, not all.

The internal state stays in `@dataclass` objects: the data is already validated and is not
serialized. Do not change it.

## Where the API Answers Are a `dict`

| Code | Answer |
|---|---|
| `wilab/api/routes/status.py`: `antenna_state()`, `assess()`, `_reason()`, `_restart_required()` | The antenna objects of `GET /status` and `GET /antennas`, `degraded_reasons`, `restart_required` |
| `wilab/health.py`: `for_active()`, `_process_check()`, `_nat_check()`, `_upstream_check()` | `checks` of `GET /status` |
| `wilab/api/errors.py`: `error_detail()`, `domain_error()` | The error envelope `detail` |

## Tasks

- [ ] Build each answer above as its pydantic model, not as a `dict`.
- [ ] Use one model for one object: the antenna object of `GET /status` and of `GET /antennas` is
      the same model.
- [ ] Make sure that the API contract snapshot does not change (`test_api_contract.py`).
- [ ] Run mypy on the new code: a wrong field name must fail the type check, not the API client.
