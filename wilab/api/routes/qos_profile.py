"""QoS Profile endpoints — catalogue browsing and per-reservation profile control."""

import time

from fastapi import APIRouter, Body, Depends, HTTPException

from ...api.auth import require_token
from ...api.dependencies import (
    ReservationManagerDep,
    get_manager,
    get_qos_manager,
    get_qos_profile_manager,
    hold_reservation,
    resolve_reservation,
)
from ...api.errors import ApiErrorCode, domain_error
from ...models import (
    Message,
    QosProfile,
    QosProfileStartRequest,
    QosProfileState,
    QosProfileStepState,
)
from ...network.qos import QosManager
from ...network.qos_profile import QosProfileManager
from ...reservation import Reservation
from ...wifi.manager import NetworkManager, NetworkNotActive
from .recovery_responses import (
    ACCESS_POINT_NOT_ACTIVE_EXAMPLE,
    ACCESS_POINT_NOT_ACTIVE_RESPONSE,
    DEVICE_BUSY_RESPONSE,
    STOP_INCOMPLETE_EXAMPLE,
    require_stop_complete,
)

# ---------------------------------------------------------------------------
# Catalogue router — global, token only
# ---------------------------------------------------------------------------


# Shown first in the description of each QoS operation (Swagger).
QOS_EXPERIMENTAL_NOTE = (
    "**Experimental.** QoS will change in a future version: its API and its behavior. "
    "Do not use it in a stable test setup or in API client logic.\n\n"
)

catalogue_router = APIRouter(prefix="/qos", tags=["QoS Profiles"])


@catalogue_router.get(
    "/profiles",
    response_model=list[QosProfile],
    summary="List the QoS profiles of the catalogue",
    operation_id="list_qos_profiles",
    description=(
        QOS_EXPERIMENTAL_NOTE
        + "The built-in QoS profiles and the profiles added on the server. Use the `id` of a profile as "
        "`profile_id` in `POST /reservations/{reservation_id}/qos/profile`. "
        "No reservation is necessary."
    ),
    responses={
        200: {"description": "The catalogue"},
        401: {"description": "Unauthorized"},
    },
)
async def list_profiles(
    pm: QosProfileManager = Depends(get_qos_profile_manager),
    _auth: bool = Depends(require_token),
) -> list[QosProfile]:
    return pm.list_profiles()


# ---------------------------------------------------------------------------
# Reservation router — requires auth + active network
# ---------------------------------------------------------------------------

reservation_router = APIRouter(
    prefix="/reservations", tags=["QoS Profiles"],
    responses={503: {"description": "Antenna busy (1006): repeat after Retry-After"}},
)


def _require_active_network(device_id: str, manager: NetworkManager) -> str:
    """Return the physical interface name, or raise NetworkNotActive (409 / 1007, API-2).

    A half-stopped network is 409 / 1012 (REV-9).
    """
    require_stop_complete(manager, device_id)
    st = manager.active_status(device_id)   # no radio queries just to check (PERF-2)
    if st is None:
        raise NetworkNotActive(device_id)
    return st.interface


def _build_profile_state(interface: str, pm: QosProfileManager) -> QosProfileState:
    """Build the current profile state response for an interface."""
    ap = pm.get_state(interface)
    if ap is None or not ap.active:
        return QosProfileState(interface=interface, active=False)

    now = time.monotonic()
    step = ap.steps[ap.step_index]
    elapsed_step = int(now - ap.step_started_at)
    total_elapsed = int(now - ap.started_at)

    return QosProfileState(
        interface=interface,
        active=True,
        profile_id=ap.profile_id,
        description=ap.description,
        source_file=ap.source_file,
        mode=ap.mode,
        steps=len(ap.steps),
        current_step=QosProfileStepState(
            index=ap.step_index,
            elapsed_sec=elapsed_step,
            duration_sec=step.duration_sec,
        ),
        total_elapsed_sec=total_elapsed,
    )


_NO_INLINE = {
    "download_speed_kbit": None, "upload_speed_kbit": None,
    "download_quality": None, "upload_quality": None, "advanced": None,
}
# Every field in each example, also when it is null: the API client sees all the fields.
_START_EXAMPLES: dict = {
    "catalogue": {
        "summary": "A profile from the catalogue",
        "value": {"profile_id": "4g_urban_moving", **_NO_INLINE},
    },
    "inline_quality": {
        "summary": "Inline speeds and one quality for both directions",
        "value": {
            "profile_id": None, "download_speed_kbit": 1000, "upload_speed_kbit": 500,
            "download_quality": 40, "upload_quality": 40, "advanced": None,
        },
    },
    "inline_advanced": {
        "summary": "Inline speeds and the netem parameters",
        "value": {
            "profile_id": None, "download_speed_kbit": 1000, "upload_speed_kbit": 500,
            "download_quality": None, "upload_quality": None,
            "advanced": {
                "packet_loss_percent": 1.5, "delay_ms": 80, "jitter_ms": 20,
                "corruption_percent": 0.1, "delay_distribution": "normal",
            },
        },
    },
}


@reservation_router.post(
    "/{reservation_id}/qos/profile",
    response_model=QosProfileState,
    responses={
        503: DEVICE_BUSY_RESPONSE,
        200: {"description": "Profile started: its state"},
        401: {"description": "Unauthorized"},
        404: {"description": "Reservation or profile not found"},
        409: {
            "description": (
                "`detail.code: 1010` (`qos_profile_already_active`): a profile already runs, stop it "
                "first. `detail.code: 1007` (`access_point_not_active`): no access point runs on the "
                "reservation. `detail.code: 1012` (`stop_incomplete`): the access point is half "
                "stopped, repeat `DELETE /access-point/{reservation_id}`."
            ),
            "content": {"application/json": {"examples": {
                "qos_profile_already_active": {
                    "summary": "1010 - a profile already runs",
                    "value": {"detail": domain_error(
                        ApiErrorCode.QOS_PROFILE_ALREADY_ACTIVE,
                        "A profile is already active on this interface. Stop it first.",
                    )},
                },
                "access_point_not_active": {"summary": "1007 - no running access point", "value": ACCESS_POINT_NOT_ACTIVE_EXAMPLE},
                "stop_incomplete": {"summary": "1012 - half-stopped access point, repeat the DELETE", "value": STOP_INCOMPLETE_EXAMPLE},
            }}},
        },
        422: {"description": (
            "Invalid body: both formats or none, a `profile_id` that is not in the catalogue, "
            "or a value out of range"
        )},
    },
    summary="Start a QoS profile on the access point",
    operation_id="start_qos_profile",
    description=(
        QOS_EXPERIMENTAL_NOTE
        + "Start a QoS profile from the catalogue **or** provide inline QoS parameters.\n\n"
        "- **Catalogue profile:** set `profile_id`. Set every other field to null.\n"
        "- **Inline QoS** (makes a `once-hold-last` profile): set `profile_id` to null, and set "
        "the speeds with the qualities or with `advanced`. A null field has no effect.\n\n"
        "The examples show every field. Only one format is allowed per request. "
        "Providing both or neither returns 422.\n\n"
        "If a profile is already active on the interface, returns 409. Stop it first."
    ),
)
def start_profile(
    reservation_mgr: ReservationManagerDep,
    body: QosProfileStartRequest = Body(..., openapi_examples=_START_EXAMPLES),
    _auth: bool = Depends(require_token),
    reservation: Reservation = Depends(resolve_reservation),
    manager: NetworkManager = Depends(get_manager),
    qos: QosManager = Depends(get_qos_manager),
    pm: QosProfileManager = Depends(get_qos_profile_manager),
) -> QosProfileState:
    with hold_reservation(reservation_mgr, reservation):
        device_id = reservation.device_id
        interface = _require_active_network(device_id, manager)

        if pm.is_active(interface):
            raise HTTPException(status_code=409, detail=domain_error(
                ApiErrorCode.QOS_PROFILE_ALREADY_ACTIVE,
                "A profile is already active on this interface. Stop it first.",
            ))

        if body.profile_id is not None:
            profile = pm.get_profile(body.profile_id)
            if profile is None:
                # A body error, not a missing reservation: 404 always means the ID is gone.
                raise HTTPException(
                    status_code=422, detail=f"profile_id: profile '{body.profile_id}' not found in catalogue",
                )
        else:
            profile = QosProfileManager.build_inline_profile(
                download_speed_kbit=body.download_speed_kbit,
                upload_speed_kbit=body.upload_speed_kbit,
                download_quality=body.download_quality,
                upload_quality=body.upload_quality,
                advanced=body.advanced,
            )

        pm.start_profile(interface, profile, qos)
        return _build_profile_state(interface, pm)


@reservation_router.get(
    "/{reservation_id}/qos/profile",
    response_model=QosProfileState,
    responses={
        503: DEVICE_BUSY_RESPONSE,
        200: {"description": "The profile state. `active: false` when no profile runs"},
        401: {"description": "Unauthorized"},
        404: {"description": "Reservation not found"},
        409: ACCESS_POINT_NOT_ACTIVE_RESPONSE,
    },
    summary="Read the QoS profile state",
    operation_id="get_qos_profile",
    description=(
        QOS_EXPERIMENTAL_NOTE
        + "The profile that runs on the access point of the reservation, with the progress of its steps. "
        "`active: false` when no profile runs."
    ),
)
def get_profile_state(
    reservation_mgr: ReservationManagerDep,
    _auth: bool = Depends(require_token),
    reservation: Reservation = Depends(resolve_reservation),
    manager: NetworkManager = Depends(get_manager),
    pm: QosProfileManager = Depends(get_qos_profile_manager),
) -> QosProfileState:
    with hold_reservation(reservation_mgr, reservation):
        device_id = reservation.device_id
        return _build_profile_state(_require_active_network(device_id, manager), pm)


@reservation_router.delete(
    "/{reservation_id}/qos/profile",
    status_code=200,
    responses={
        503: DEVICE_BUSY_RESPONSE,
        200: {
            "description": "Profile stopped and traffic shaping removed",
            "content": {"application/json": {"example": {"detail": "Profile '4g_urban_moving' deactivated correctly."}}},
        },
        401: {"description": "Unauthorized"},
        404: {"description": "Reservation not found / no active profile"},
        409: {
            "description": (
                "`detail.code: 1011` (`qos_profile_not_active`): no profile runs, there is nothing to "
                "do. `detail.code: 1007` (`access_point_not_active`): no access point runs on the "
                "reservation. `detail.code: 1012` (`stop_incomplete`): the access point is half "
                "stopped, repeat `DELETE /access-point/{reservation_id}`."
            ),
            "content": {"application/json": {"examples": {
                "qos_profile_not_active": {
                    "summary": "1011 - no profile runs",
                    "value": {"detail": domain_error(
                        ApiErrorCode.QOS_PROFILE_NOT_ACTIVE, "No active profile on this interface",
                    )},
                },
                "access_point_not_active": {"summary": "1007 - no running access point", "value": ACCESS_POINT_NOT_ACTIVE_EXAMPLE},
                "stop_incomplete": {"summary": "1012 - half-stopped access point, repeat the DELETE", "value": STOP_INCOMPLETE_EXAMPLE},
            }}},
        },
    },
    response_model=Message,
    summary="Stop the QoS profile",
    operation_id="stop_qos_profile",
    description=(
        QOS_EXPERIMENTAL_NOTE
        + "Stop the profile that runs and remove all traffic shaping from the access point."
    ),
)
def stop_profile(
    reservation_mgr: ReservationManagerDep,
    _auth: bool = Depends(require_token),
    reservation: Reservation = Depends(resolve_reservation),
    manager: NetworkManager = Depends(get_manager),
    qos: QosManager = Depends(get_qos_manager),
    pm: QosProfileManager = Depends(get_qos_profile_manager),
) -> dict[str, str]:
    with hold_reservation(reservation_mgr, reservation):
        device_id = reservation.device_id
        interface = _require_active_network(device_id, manager)

        ap = pm.get_state(interface)
        if ap is None or not ap.active:
            raise HTTPException(status_code=409, detail=domain_error(
                ApiErrorCode.QOS_PROFILE_NOT_ACTIVE, "No active profile on this interface",
            ))

        profile_id = ap.profile_id
        pm.stop_profile(interface, qos)
        ap_after = pm.get_state(interface)
        if ap_after is not None and ap_after.active:
            raise HTTPException(status_code=500, detail=f"Failed to deactivate profile '{profile_id}'")

        return {"detail": f"Profile '{profile_id}' deactivated correctly."}
