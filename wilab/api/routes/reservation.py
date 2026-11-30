"""Device reservation endpoints (create, query, release)."""

import logging

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...api.auth import maintenance_router as protected_router
from ...api.auth import require_token
from ...api.dependencies import (
    DevicesDep,
    get_config,
    get_reservation_manager,
    reservation_gone,
)
from ...api.errors import DEVICE_BUSY_RETRY_AFTER, ApiErrorCode, domain_error
from ...config import AppConfig
from ...devices import DeviceRegistry
from ...models import Message, ReleaseAllResponse
from ...reservation import (
    DeviceRecoveryUnavailable,
    IdempotencyKeyBusy,
    IdempotencyKeyConflict,
    NoDeviceAvailableError,
    ReservationManager,
    UnknownDeviceError,
)
from ...timestamps import format_utc_timestamp
from .recovery_responses import (
    RETRY_AFTER_HEADER,
    recovery_error,
    recovery_example,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reservations", tags=["Reservation"])
# Route tags add to the router's: a separate router keeps release-all only under
# Maintenance in Swagger. It is included before `router`, so `/all` is matched
# before `/{reservation_id}`. Token and X-Confirm-Password come from the router.
maintenance_router = protected_router(prefix="/reservations")


# ---- Request / Response models ----

class ReservationCreateRequest(BaseModel):
    # API-10: an unknown field is a 422, not ignored. Strict types (REV-11):
    # "120" or true is a 422, not a number.
    model_config = ConfigDict(extra="forbid", strict=True)

    duration_seconds: int = Field(
        ..., description="Reservation duration in seconds. 0 = unlimited, accepted only when "
        "`GET /antennas` reports `reservation_policy.allow_unlimited: true`; otherwise `422`.",
        json_schema_extra={"example": 3600}
    )
    interface: str | None = Field(
        None, description="Optional: reserve this antenna (an `interface` from `antennas[]` of `GET /antennas`). "
        "Omitted or null: a free antenna, chosen by the server setting `antenna_selection`. Taken: `409 / 1005` with its expiry; "
        "quarantined: `503 / 1002` or `1003`; not a managed antenna: `422`.",
        json_schema_extra={"example": "wlx7419f8176286"},
    )
    idempotency_key: str = Field(
        ..., min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$",
        description=(
            "Required. A unique value that the API client makes for each new reservation, "
            "for example a UUID (8 to 64 characters: letters, digits, `-`, `_`). If the answer is "
            "lost, send the same body again with the same key: the server answers with the same "
            "reservation and does not reserve a second antenna. The same key with a different body, "
            "or with a reservation that ended, answers `409 / 1014`."
        ),
        json_schema_extra={"example": "3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c"},
    )

    @field_validator("duration_seconds")
    @classmethod
    def validate_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError(
                "duration_seconds must be 0 (unlimited) or >= min_timeout"
            )
        return v


class ReservationResponse(BaseModel):
    reservation_id: str = Field(description="ID of the reservation: the path parameter of every other call. `GET /antennas` also shows it")
    display_name: str = Field(description="Name of the antenna from the configuration, else its interface")
    interface: str = Field(description="Linux interface name of the reserved antenna")
    expires_at: str | None = Field(
        None, description="Expiration timestamp in UTC (RFC 3339 with a Z suffix), null if unlimited",
        json_schema_extra={"format": "date-time", "examples": ["2026-11-19T23:00:00Z"]},
    )
    expires_in: int | None = Field(None, description="Seconds remaining until expiry, null if unlimited")
    idempotency_key: str | None = Field(
        description="The `idempotency_key` of the request that made the reservation",
        json_schema_extra={"examples": ["3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c"]},
    )


_KEY_CONFLICT_MESSAGES: dict[str | None, str] = {
    None: "This idempotency_key was used with a different body; make a new key for a new reservation",
    "ended": "The reservation of this idempotency_key ended; make a new key for a new reservation",
}
_KEY_BUSY_MESSAGE = "A request with the same idempotency_key still runs; repeat after Retry-After"


def _display_name_for(device_id: str, devices: DeviceRegistry) -> str:
    """Look up the user-facing display name of a managed device."""
    device = devices.get(device_id)
    return device.display_name if device is not None else device_id


# ---- Endpoints ----

@router.post(
    "",
    summary="Reserve an antenna",
    operation_id="create_reservation",
    response_model=ReservationResponse,
    responses={
        200: {"description": (
            "Antenna reserved, or the same reservation again for an `idempotency_key` already used "
            "with the same body. Keep `reservation_id`."
        )},
        401: {"description": "Unauthorized"},
        422: {"description": (
            "Invalid body: `duration_seconds` outside `reservation_policy` of `GET /antennas`, a wrong "
            "JSON type, an unknown field, or an `interface` that is not a managed antenna."
        )},
        409: {
            "description": (
                "1005: no antenna available, or the requested `interface` is reserved. An antenna "
                "whose cleanup failed after a release or expiry also counts as reserved until "
                "the server's next cleanup attempt. next_available_at is UTC, or null when no "
                "release is scheduled. 1014: the `idempotency_key` was used with a different body, "
                "or its reservation ended (`ended_reason`)."
            ),
            "content": {"application/json": {"examples": {
                "no_device_available": {"summary": "No antenna available (1005)", "value": {"detail": domain_error(
                    ApiErrorCode.NO_DEVICE_AVAILABLE, "No antenna available",
                    next_available_at="2026-11-19T23:00:00Z", next_available_in=18,
                )}},
                "key_other_body": {"summary": "Key used with a different body (1014)", "value": {"detail": domain_error(
                    ApiErrorCode.IDEMPOTENCY_KEY_CONFLICT, _KEY_CONFLICT_MESSAGES[None], ended_reason=None,
                )}},
                "key_reservation_ended": {
                    "summary": "Key of a reservation that ended (1014)",
                    "value": {"detail": domain_error(
                        ApiErrorCode.IDEMPOTENCY_KEY_CONFLICT, _KEY_CONFLICT_MESSAGES["ended"],
                        ended_reason="reservation_expired",
                    )},
                },
            }}},
        },
        503: {
            "description": (
                "No antenna can be given: recovery (1002), quarantine or no antenna detected (1003). "
                "1006: a request with the same `idempotency_key` still runs after 10 s."
            ),
            "headers": RETRY_AFTER_HEADER,
            "content": {"application/json": {"examples": {
                "device_recovering": recovery_example(ApiErrorCode.DEVICE_RECOVERING),
                "device_unavailable": recovery_example(ApiErrorCode.DEVICE_UNAVAILABLE),
                "same_key_runs": {"summary": "The same key still runs (1006)", "value": {"detail": domain_error(
                    ApiErrorCode.DEVICE_BUSY, _KEY_BUSY_MESSAGE,
                )}},
            }}},
        },
    },
)
def create_reservation(
    request: Request,
    devices: DevicesDep,
    req: ReservationCreateRequest = Body(..., openapi_examples={
        "timed": {"summary": "Reserve for two minutes", "value": {
            "duration_seconds": 120, "interface": None,
            "idempotency_key": "3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c",
        }},
        "unlimited": {"summary": "Reserve until release (if allowed)", "value": {
            "duration_seconds": 0, "interface": None,
            "idempotency_key": "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d",
        }},
        "given_antenna": {"summary": "Reserve a given antenna for one hour", "value": {
            "duration_seconds": 3600, "interface": "wlx7419f8176286",
            "idempotency_key": "c4d5e6f7-a8b9-4c0d-9e1f-2a3b4c5d6e7f",
        }},
    }),
    config: AppConfig = Depends(get_config),
    mgr: ReservationManager = Depends(get_reservation_manager),
    _auth: bool = Depends(require_token),
):
    """Reserve a free antenna, or the antenna given in `interface`, for `duration_seconds`.

    Without `interface`, the server setting `antenna_selection` chooses the antenna.

    The limits of `duration_seconds` are `reservation_policy` of `GET /antennas`.
    A quarantined antenna is never given. The server keeps the IP address of the API
    client that sends this request: `GET /antennas` shows it as `reservation.api_client_ip`.

    | Answer | Meaning | Client action |
    |---|---|---|
    | `200` | The antenna is reserved. Or: the key was already used with the same body, and this is the same reservation. | Keep `reservation_id`. |
    | `409 / 1005` | All antennas are reserved, or the antenna in `interface` is. `detail.next_available_in` is an estimate (`null` if no release is scheduled). | Repeat after `next_available_in`, or after a backoff. Use the same key. |
    | `409 / 1014` | The key was used with a different body (`ended_reason: null`), or its reservation ended (`ended_reason` is the reason). | Do not retry with this key. Make a new key for a new reservation. |
    | `503 / 1002` | No antenna is free and one is in recovery (USB reset). | Repeat this request after `Retry-After` (10 s). Use the same key. |
    | `503 / 1003` | No antenna is usable and none is in recovery. With `interface`: that antenna is quarantined. | Do not retry automatically. Read `GET /status`. |
    | `503 / 1006` | A request with the same key still runs after 10 s. | Repeat this request after `Retry-After` (2 s). Use the same key. |
    | `422` | The body is invalid, or `interface` is not in `antennas[]` of `GET /antennas`. | Correct the request. |

    **Idempotency key (`idempotency_key`, required).** Make a new key for each new
    reservation, for example a UUID. Use the same key only to repeat the same request.

    1. If the answer is lost (timeout, connection closed), send the same body again,
       with the same key.
    2. If the first request reserved an antenna, the answer is `200` with the same
       `reservation_id`. The server does not reserve a second antenna.
    3. If the first request did not arrive, or failed, the server does the request now.

    The server keeps a key while its reservation is valid, and for one hour after the
    reservation ends. After that hour, the server does not know the key again.
    """
    # Validate duration against config bounds
    duration = req.duration_seconds
    if duration == 0:
        if not config.allow_unlimited_reservation:
            raise HTTPException(
                status_code=422,
                detail="Unlimited reservations are not allowed (allow_unlimited_reservation is false)",
            )
    else:
        if duration < config.min_timeout:
            raise HTTPException(
                status_code=422,
                detail=f"duration_seconds must be at least {config.min_timeout} seconds",
            )
        if duration > config.max_timeout:
            raise HTTPException(
                status_code=422,
                detail=f"duration_seconds must be at most {config.max_timeout} seconds",
            )

    try:
        r = mgr.create(
            duration, req.interface, request.client.host if request.client else None, req.idempotency_key,
        )
    except IdempotencyKeyConflict as exc:
        raise HTTPException(status_code=409, detail=domain_error(
            ApiErrorCode.IDEMPOTENCY_KEY_CONFLICT,
            _KEY_CONFLICT_MESSAGES[None if exc.ended_reason is None else "ended"],
            ended_reason=exc.ended_reason,
        )) from exc
    except IdempotencyKeyBusy as exc:
        raise HTTPException(
            status_code=503, detail=domain_error(ApiErrorCode.DEVICE_BUSY, _KEY_BUSY_MESSAGE),
            headers={"Retry-After": str(DEVICE_BUSY_RETRY_AFTER)},
        ) from exc
    except UnknownDeviceError as exc:
        raise HTTPException(
            status_code=422, detail=f"interface: {exc} is not a managed antenna (see antennas[] of GET /antennas)",
        ) from exc
    except DeviceRecoveryUnavailable as exc:
        if exc.recovering:
            raise recovery_error(ApiErrorCode.DEVICE_RECOVERING, retry_after=10) from exc
        raise recovery_error(ApiErrorCode.DEVICE_UNAVAILABLE) from exc
    except NoDeviceAvailableError as exc:
        raise HTTPException(
            status_code=409,
            detail=domain_error(
                ApiErrorCode.NO_DEVICE_AVAILABLE, "No antenna available",
                next_available_at=format_utc_timestamp(exc.next_available_at),
                next_available_in=exc.next_available_in,
            ),
        ) from exc

    return _build_response(r, devices)


def _build_response(r, devices: DeviceRegistry) -> ReservationResponse:
    """Build ReservationResponse handling unlimited (expires_at=None)."""
    return ReservationResponse(
        reservation_id=r.reservation_id,
        display_name=_display_name_for(r.device_id, devices),
        interface=r.device_id,
        expires_at=format_utc_timestamp(r.expires_at),
        expires_in=r.expires_in,
        idempotency_key=r.idempotency_key,
    )


@maintenance_router.delete(
    "/all",
    summary="Release all reservations (maintenance only)",
    operation_id="release_all_reservations",
    response_model=ReleaseAllResponse,
    responses={
        200: {
            "description": "All reservations released",
            "content": {"application/json": {"example": {"detail": "2 reservation(s) released", "released": 2}}},
        },
    },
)
def delete_all_reservations(
    mgr: ReservationManager = Depends(get_reservation_manager),
):
    """Release **all** active reservations, including those held by other clients.

    Maintenance and unblocking endpoint: clients must not use it, and it may be
    removed in a future version. It requires the `X-Confirm-Password` header,
    matching `protected_commands_password` in the server configuration; without
    that setting the endpoint is disabled (`403`).

    Every reservation is released. An adapter whose cleanup fails stays held
    and the server repeats its cleanup in the background (`GET /status` lists it
    in `service.degraded_reasons` as `cleanup_failed`).
    """
    count = mgr.delete_all()
    return {"detail": f"{count} reservation(s) released", "released": count}


@router.get(
    "/{reservation_id}",
    summary="Read a reservation",
    operation_id="get_reservation",
    response_model=ReservationResponse,
    responses={
        200: {"description": "The reservation and the time that remains"},
        401: {"description": "Unauthorized"},
        404: {"description": "Reservation not found or expired"},
    },
)
def get_reservation(
    devices: DevicesDep,
    reservation_id: str = Path(..., description="Reservation ID from `POST /reservations`"),
    mgr: ReservationManager = Depends(get_reservation_manager),
    _auth: bool = Depends(require_token),
):
    """Read the antenna and the remaining time of a reservation.

    This call never waits for the antenna and never answers `503 / 1006`.
    The state of the access point is in `GET /access-point/{reservation_id}`.
    """
    r = mgr.get(reservation_id)
    if r is None:
        raise reservation_gone(mgr, reservation_id)

    return _build_response(r, devices)


@router.delete(
    "/{reservation_id}",
    summary="Release a reservation",
    operation_id="release_reservation",
    response_model=Message,
    responses={
        200: {
            "description": "Reservation released. The ID is no longer valid.",
            "content": {"application/json": {"example": {"detail": "Reservation released"}}},
        },
        401: {"description": "Unauthorized"},
        404: {"description": "Reservation not found or already expired"},
    },
)
def delete_reservation(
    reservation_id: str = Path(..., description="Reservation ID from `POST /reservations`"),
    mgr: ReservationManager = Depends(get_reservation_manager),
    _auth: bool = Depends(require_token),
):
    """Release a reservation. The server stops the access point, or cancels a start in progress.

    It is not necessary to stop the access point first. **The release never
    fails and never answers `503`:** `200` means that the ID is no longer valid.
    If the cleanup fails (for example hostapd stuck in the kernel), the server
    keeps the antenna out of the pool and repeats the cleanup in the background
    (after 5 s, 15 s, 60 s, then every 5 min). `GET /status` then lists
    `cleanup_failed` in `service.degraded_reasons`.

    A `404` means that the ID was already not valid: there is nothing to release.
    If the answer is lost, repeat the request: a second release answers `404`
    with `reason: reservation_released`.
    """
    removed = mgr.delete(reservation_id)
    if not removed:
        raise reservation_gone(mgr, reservation_id)
    return {"detail": "Reservation released"}
