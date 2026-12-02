"""Shared runtime and OpenAPI representation of API failures."""

import copy
import logging
from collections.abc import Mapping
from enum import IntEnum
from http import HTTPStatus
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class ApiErrorCode(IntEnum):
    """Every domain code in `detail.code`, one enum for the whole range (REV-16).

    Every code is listed, with its HTTP status and client action, in
    docs/error-codes.md. 1001 and 1004 are reserved there: never answered
    since 4.0.0, never given again.
    """
    DEVICE_RECOVERING = 1002
    DEVICE_UNAVAILABLE = 1003
    NO_DEVICE_AVAILABLE = 1005
    DEVICE_BUSY = 1006
    ACCESS_POINT_NOT_ACTIVE = 1007
    ACCESS_POINT_ALREADY_ACTIVE = 1008
    RESTORATION_IN_PROGRESS = 1009
    QOS_PROFILE_ALREADY_ACTIVE = 1010
    QOS_PROFILE_NOT_ACTIVE = 1011
    STOP_INCOMPLETE = 1012
    STARTUP_FAILED = 1013
    IDEMPOTENCY_KEY_CONFLICT = 1014

# Seconds a client should wait before repeating a request answered 503 / 1006.
DEVICE_BUSY_RETRY_AFTER = 2


def error_detail(status_code: int, detail: Any) -> dict[str, Any]:
    """Keep domain codes; use the HTTP status as the code for other errors."""
    if isinstance(detail, dict) and "code" in detail:
        return detail
    try:
        status = HTTPStatus(status_code)
    except ValueError:
        status = None
    reason = status.name.lower() if status is not None else "http_error"
    if status_code == 422:
        reason = "validation_error"
    message = detail if isinstance(detail, str) else (status.phrase if status else "Request failed")
    return {"code": status_code, "reason": reason, "message": message}


def domain_error(code: ApiErrorCode, message: str, **fields: Any) -> dict[str, Any]:
    return {"code": code.value, "reason": code.name.lower(), "message": message, **fields}


def api_error_response(
    request: Request,
    status_code: int,
    detail: Any,
    *,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    payload = error_detail(status_code, detail)
    if 500 <= status_code < 600:
        operation = getattr(request.scope.get("route"), "name", None) or "unknown"
        # ERROR only for a 500 (a bug); a 503 tells the client to repeat later:
        # device_busy is ordinary contention, the others a state the server repairs (ARCH-10).
        level = (
            logging.ERROR if status_code == 500
            else logging.INFO if payload["code"] == ApiErrorCode.DEVICE_BUSY.value
            else logging.WARNING
        )
        logger.log(
            level, "API failure operation=%s http_status=%d detail_code=%d",
            operation, status_code, payload["code"],
        )
    return JSONResponse(status_code=status_code, headers=headers, content={"detail": payload})


GONE_REASONS = {
    "reservation_released": "released (by its owner or by release-all)",
    "reservation_expired": "expired, also when it would expire before the next AP start",
    "reservation_invalidated": "invalidated: its antenna was quarantined",
    "reservation_not_found": "never existed, or ended more than an hour ago",
}

_GONE_RESPONSE = {
    "description": (
        "The reservation ID is no longer valid. `detail.reason` is stable and says why: "
        + "; ".join(f"`{reason}`: {text}" for reason, text in GONE_REASONS.items())
        + ". After `reservation_invalidated` or `reservation_expired` reserve again; after "
        "`reservation_released` or `reservation_not_found` there is nothing to release."
    ),
    "content": {"application/json": {"examples": {
        reason: {"value": {"detail": {"code": 404, "reason": reason, "message": f"Reservation {text}"}}}
        for reason, text in GONE_REASONS.items()
    }}},
}


# The one error envelope of the API, as named components: a generated client
# gets one `ErrorResponse` type instead of an anonymous object per operation.
ERROR_SCHEMAS: dict[str, Any] = {
    "ErrorDetail": {
        "type": "object",
        "title": "ErrorDetail",
        "required": ["code", "reason", "message"],
        "additionalProperties": True,
        "properties": {
            "code": {
                "type": "integer",
                "description": "Stable. A domain code (1002 to 1014) or, for a generic error, the HTTP status.",
            },
            "reason": {"type": "string", "description": "Stable name of the code, for control flow."},
            "message": {"type": "string", "description": "For display only. The text can change between versions."},
            "next_available_at": {
                "type": ["string", "null"], "format": "date-time",
                "description": "Only with code 1005: when the next antenna becomes free (UTC); null if no release is scheduled.",
            },
            "next_available_in": {
                "type": ["integer", "null"],
                "description": "Only with code 1005: seconds until the next antenna becomes free; null if no release is scheduled.",
            },
            "ended_reason": {
                "type": ["string", "null"],
                "description": "Only with code 1014: null if the key was used with a different body, else the "
                "reason of the reservation that ended (reservation_released, reservation_expired or "
                "reservation_invalidated).",
            },
        },
    },
    "ErrorResponse": {
        "type": "object",
        "title": "ErrorResponse",
        "required": ["detail"],
        "properties": {"detail": {"$ref": "#/components/schemas/ErrorDetail"}},
    },
}


def document_errors(schema: dict[str, Any]) -> None:
    """Document the same envelope for explicit and framework-generated errors."""
    schemas = schema.setdefault("components", {}).setdefault("schemas", {})
    # FastAPI's own validation error is never answered: the handler in create_app
    # converts it to the envelope.
    schemas.pop("HTTPValidationError", None)
    schemas.pop("ValidationError", None)
    schemas.update(copy.deepcopy(ERROR_SCHEMAS))
    for path, path_item in schema["paths"].items():
        if not path.startswith("/api/v2/"):
            continue
        for operation in path_item.values():
            if not isinstance(operation, dict) or "responses" not in operation:
                continue
            responses = operation["responses"]
            if "requestBody" not in operation:
                # Path and header parameters are plain strings: no validation error is possible.
                responses.pop("422", None)
            responses.setdefault("500", {"description": "Unexpected server error. Do not retry automatically."})
            if "{reservation_id}" in path:
                # Every call with an ID answers the same 404, with a stable reason.
                responses["404"] = copy.deepcopy(_GONE_RESPONSE)
            for code, response in responses.items():
                if not code.isdigit() or not 400 <= int(code) <= 599:
                    continue
                status_code = int(code)
                media = response.setdefault("content", {}).setdefault("application/json", {})
                media["schema"] = {"$ref": "#/components/schemas/ErrorResponse"}

                def example_detail(detail: Any, http_status: int = status_code) -> dict[str, Any]:
                    return error_detail(http_status, detail)

                if "examples" in media:
                    for example in media["examples"].values():
                        if "value" in example:
                            example["value"]["detail"] = example_detail(example["value"]["detail"])
                else:
                    fallback = "field_name: validation error" if status_code == 422 else None
                    example = media.get("example", {"detail": fallback})
                    media["example"] = {"detail": example_detail(example["detail"])}
