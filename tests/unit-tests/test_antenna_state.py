"""`state` of an antenna in GET /antennas: one value, the first that applies (AntennaStatus order)."""

from types import SimpleNamespace
from typing import Any, get_args
from unittest.mock import Mock

import pytest

from wilab.api.routes.status import antenna_state
from wilab.models import AccessPointState, AntennaStatus, RuntimeState

DEVICE = SimpleNamespace(interface="wlx0", display_name="antenna-0", device_id="wlx0")


def _reservation() -> Any:
    return SimpleNamespace(
        reservation_id="a1b2c3d4", expires_at=None, expires_in=None, api_client_ip="192.168.10.100",
    )


def _state(
    *, reserved: bool = True, recovery: bool | None = None, cleanup: bool = False, stop_failed: bool = False,
    repair: str | None = None, job: str | None = None, active: bool = False,
) -> tuple[str, list[str]]:
    manager = Mock()
    manager.watchdog.state.return_value = repair
    manager.start_job.return_value = SimpleNamespace(state=job) if job else None
    manager.stop_failed.return_value = stop_failed
    entry, reasons = antenna_state(
        manager, DEVICE,  # type: ignore[arg-type]
        {"wlx0": _reservation()} if reserved else {},
        {} if recovery is None else {"wlx0": recovery},
        {"wlx0": object()} if active else {},
        {},
        {"wlx0": 1} if cleanup else {},
    )
    return entry["state"], [r["code"] for r in reasons]


@pytest.mark.parametrize(("settings", "expected"), [
    ({"reserved": False}, "free"),
    ({}, "reserved"),
    ({"active": True}, "active"),
    ({"job": "starting"}, "starting"),
    ({"job": "start_failed"}, "start_failed"),
    ({"repair": "restoring_dhcp", "active": True}, "restoring_dhcp"),
    ({"repair": "restore_failed"}, "restore_failed"),
    ({"stop_failed": True, "active": True}, "stop_failed"),
    ({"cleanup": True, "active": True}, "cleaning_up"),
    ({"reserved": False, "recovery": True}, "recovering"),
    ({"reserved": False, "recovery": False}, "unavailable"),
])
def test_each_state(settings: dict[str, Any], expected: str) -> None:
    assert _state(**settings)[0] == expected


def test_the_first_state_that_applies_wins() -> None:
    everything: dict[str, Any] = {"recovery": False, "cleanup": True, "stop_failed": True, "repair": "restoring_ap",
                  "job": "starting", "active": True}
    assert _state(**everything)[0] == "unavailable"
    everything.pop("recovery")
    assert _state(**everything)[0] == "cleaning_up"
    everything.pop("cleanup")
    assert _state(**everything)[0] == "stop_failed"
    everything.pop("stop_failed")
    assert _state(**everything)[0] == "restoring_ap"
    everything.pop("repair")
    assert _state(**everything)[0] == "starting"
    everything.pop("job")
    assert _state(**everything)[0] == "active"


def test_a_quarantined_antenna_is_never_free() -> None:
    """`free` is what a reserve gets: not quarantined, no reservation (the `free_antennas` rule)."""
    assert _state(reserved=False, recovery=False)[0] == "unavailable"
    assert _state(reserved=False)[0] == "free"


def test_the_degraded_reasons_do_not_depend_on_the_precedence() -> None:
    state, reasons = _state(recovery=False, stop_failed=True, repair="restoring_ap")
    assert state == "unavailable"
    assert sorted(reasons) == ["access_point_being_repaired", "access_point_stop_incomplete", "antenna_quarantined"]


def test_the_access_point_states_have_the_names_of_the_antenna_states() -> None:
    """One word, one meaning: GET /antennas and GET /access-point use the same names."""
    assert set(get_args(RuntimeState)) <= set(get_args(AntennaStatus))
    assert set(get_args(AccessPointState)) == set(get_args(RuntimeState)) | {"active", "reserved"}
    assert set(get_args(AccessPointState)) <= set(get_args(AntennaStatus))
    assert set(get_args(AntennaStatus)) - set(get_args(RuntimeState)) == {
        "unavailable", "recovering", "cleaning_up", "active", "reserved", "free",
    }


def test_one_read_gives_reservations_and_quarantine(context: Any) -> None:
    """A quarantine removes the reservation under the same lock: one read never shows both."""
    reservations = context.reservations
    reservation = reservations.create(60)
    reservations.quarantine(reservation, recovering=False)
    held, blocked = reservations.state_snapshot()
    assert reservation.device_id not in held and blocked == {reservation.device_id: False}
