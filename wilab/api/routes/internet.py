"""Internet access (NAT) of the access point: one resource, set with PUT (API-7)."""

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ...api.auth import require_token
from ...api.dependencies import (
    ReservationManagerDep,
    get_manager,
    hold_reservation,
    resolve_reservation,
)
from ...models import InternetInfo
from ...reservation import Reservation
from ...wifi.manager import NetworkManager, NetworkNotActive
from .recovery_responses import (
    ACCESS_POINT_NOT_ACTIVE_RESPONSE,
    DEVICE_BUSY_RESPONSE,
    require_stop_complete,
)

router = APIRouter(prefix="/access-point", tags=["Access point"])


class InternetRequest(BaseModel):
    """Body of `PUT /access-point/{reservation_id}/internet`."""

    # API-10 and REV-11: an unknown field, or "true" for a boolean, is a 422.
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool = Field(description="true: the Wi-Fi clients get Internet access (NAT). false: they do not.")


@router.put(
    "/{reservation_id}/internet",
    summary="Set the Internet access of the access point",
    operation_id="set_internet",
    response_model=InternetInfo,
    responses={
        200: {
            "description": (
                "The Internet access is set. The answer is the new state, the same object as "
                "`internet` of `GET /access-point/{reservation_id}`."
            ),
            "content": {"application/json": {"example": {"enabled": False}}},
        },
        401: {"description": "Unauthorized (missing or invalid auth token)"},
        404: {"description": "Reservation not found or expired"},
        409: ACCESS_POINT_NOT_ACTIVE_RESPONSE,
        422: {"description": "Invalid body: `enabled` missing or not a JSON boolean, or an unknown field"},
        500: {"description": "The firewall rules were not applied. The state did not change. Do not retry automatically."},
        503: DEVICE_BUSY_RESPONSE,
    },
)
def set_internet(
    reservation_mgr: ReservationManagerDep,
    body: InternetRequest = Body(..., openapi_examples={
        "disable": {"summary": "Remove the Internet access", "value": {"enabled": False}},
        "enable": {"summary": "Give the Internet access", "value": {"enabled": True}},
    }),
    _auth: bool = Depends(require_token),
    reservation: Reservation = Depends(resolve_reservation),
    manager: NetworkManager = Depends(get_manager),
) -> InternetInfo:
    """
    Set the Internet access of the Wi-Fi clients (NAT to the upstream network).

    With `enabled: false` the open connections are cut too. The clients stay
    connected to the access point and keep DHCP and DNS.

    The operation is idempotent: the same body on the same state changes
    nothing and answers `200`. Repeat it after a lost answer or after
    `503 / 1006`. The state is also `internet.enabled` of
    `GET /access-point/{reservation_id}`.
    """
    with hold_reservation(reservation_mgr, reservation):
        device_id = reservation.device_id
        require_stop_complete(manager, device_id)
        try:
            if body.enabled:
                status = manager.enable_internet(device_id)
            else:
                status = manager.disable_internet(device_id)
        except NetworkNotActive:
            raise  # 409 / 1007 (API-2)
        except ValueError as e:
            # The reservation is valid: a 404 would tell the client it ended (REV-11).
            # Reaching this is a server-side inconsistency.
            raise HTTPException(status_code=500, detail=str(e)) from e
        except RuntimeError as e:
            raise HTTPException(status_code=500, detail=str(e)) from e
        return InternetInfo(enabled=status.internet_enabled)
