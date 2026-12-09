"""HTTP answers shared by several routes: antennas recovering or unavailable, antenna busy."""

from fastapi import HTTPException

from ...wifi.manager import NetworkManager
from ..errors import ApiErrorCode, domain_error

_MESSAGES = {
    ApiErrorCode.DEVICE_RECOVERING: "Every free antenna is recovering; retry after Retry-After",
    ApiErrorCode.DEVICE_UNAVAILABLE: "No antenna is usable; check GET /antennas",
}


def recovery_error(code: ApiErrorCode, *, retry_after: int | None = None) -> HTTPException:
    """503 / 1002 or 1003 on a reservation: no antenna can be given now."""
    return HTTPException(
        status_code=503,
        detail=domain_error(code, _MESSAGES[code]),
        headers={"Retry-After": str(retry_after)} if retry_after is not None else None,
    )


def recovery_example(code: ApiErrorCode) -> dict:
    return {"value": {"detail": domain_error(code, _MESSAGES[code])}}


def device_busy_detail() -> dict:
    """Body of a 503 / 1006: another operation on the adapter is still running (RACE-1)."""
    return domain_error(
        ApiErrorCode.DEVICE_BUSY, "Another operation on this antenna still runs; repeat after Retry-After",
    )


DEVICE_BUSY_RESPONSE = {
    "description": (
        "`detail.code: 1006` (`device_busy`): another operation on the same antenna, such "
        "as the start of an access point (with the default time limits, a maximum of about 80 s, "
        "about 7 minutes on a DFS channel), "
        "held the antenna for more than 5 s. "
        "Nothing was changed. Repeat the same request after `Retry-After` (2 s)."
    ),
    "headers": {
        "Retry-After": {
            "description": "Seconds to wait before repeating the request. Present with `1006` only.",
            "schema": {"type": "integer", "minimum": 1},
            "example": 2,
        },
    },
    "content": {"application/json": {"examples": {
        "device_busy": {"summary": "1006 - antenna busy, repeat after Retry-After", "value": {"detail": device_busy_detail()}},
    }}},
}


ACCESS_POINT_NOT_ACTIVE_EXAMPLE = {"detail": {
    "code": 1007, "reason": "access_point_not_active", "message": "No access point is active on wlan0",
}}

STOP_INCOMPLETE_EXAMPLE = {"detail": {
    "code": 1012, "reason": "stop_incomplete",
    "message": "The stop of the access point on wlan0 did not complete: repeat DELETE /access-point/{reservation_id} first",
}}

ACCESS_POINT_NOT_ACTIVE_RESPONSE = {
    "description": (
        "`detail.code: 1007` (`access_point_not_active`): the reservation is valid but no "
        "access point runs on it. Create one first. `detail.code: 1012` (`stop_incomplete`): the "
        "last `DELETE /access-point/{reservation_id}` did not complete and the access point is half "
        "stopped. Repeat the DELETE until `200`. A `404` always means that the reservation ID is "
        "no longer valid."
    ),
    "content": {"application/json": {"examples": {
        "access_point_not_active": {"summary": "1007 - no access point runs", "value": ACCESS_POINT_NOT_ACTIVE_EXAMPLE},
        "stop_incomplete": {"summary": "1012 - half-stopped access point, repeat the DELETE", "value": STOP_INCOMPLETE_EXAMPLE},
    }}},
}


def require_stop_complete(manager: NetworkManager, device_id: str) -> None:
    """409 / 1012 while the client's last stop of the network did not complete (REV-9).

    The network is still in the manager's active list, but half stopped: Internet,
    and QoS must not act on it.
    """
    if manager.stop_failed(device_id):
        raise HTTPException(status_code=409, detail=domain_error(
            ApiErrorCode.STOP_INCOMPLETE,
            f"The stop of the access point on {device_id} did not complete: repeat DELETE /access-point/{{reservation_id}} first",
        ))


RETRY_AFTER_HEADER = {
    "Retry-After": {
        "description": "Seconds to wait before the repeat: 10 with `1002`, 2 with `1006`. Not present with `1003`.",
        "schema": {"type": "integer", "minimum": 1},
        "example": 10,
    }
}
