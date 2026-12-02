"""`antenna_selection`: how a reservation without `interface` chooses a free antenna."""

import random

import pytest
from conftest import REQUIRED_SETTINGS, registry_of
from pydantic import ValidationError

from wilab.config import AppConfig
from wilab.reservation import ReservationManager


def _manager(selection: str, *interfaces: str, configured: tuple[str, ...] = (), seed: int = 1) -> ReservationManager:
    return ReservationManager(
        registry_of(*interfaces), selection=selection, configured=configured, rng=random.Random(seed),
    )


def _reserve_and_release(mgr: ReservationManager) -> str:
    r = mgr.create(60)
    mgr.delete(r.reservation_id)
    return r.device_id


class TestSequential:
    def test_the_configured_order_comes_first_then_the_interface_name(self):
        # Discovery order: c, b, z, a. Configured: z, b. Expected order: z, b, a, c.
        mgr = _manager("sequential", "wlc", "wlb", "wlz", "wla", configured=("wlz", "wlb"))
        assert [mgr.create(60).device_id for _ in range(4)] == ["wlz", "wlb", "wla", "wlc"]

    def test_without_configured_antennas_the_order_is_the_interface_name(self):
        mgr = _manager("sequential", "wlan1", "wlan0")
        assert mgr.create(60).device_id == "wlan0"

    def test_one_user_always_gets_the_first_antenna(self):
        mgr = _manager("sequential", "wlan0", "wlan1")
        assert {_reserve_and_release(mgr) for _ in range(5)} == {"wlan0"}

    def test_a_configured_interface_that_is_not_present_is_skipped(self):
        mgr = _manager("sequential", "wlan1", "wlan0", configured=("gone", "wlan1"))
        assert mgr.create(60).device_id == "wlan1"


class TestRoundRobin:
    def test_one_user_gets_the_antennas_in_turn(self):
        mgr = _manager("round_robin", "wlan0", "wlan1", "wlan2")
        assert [_reserve_and_release(mgr) for _ in range(6)] == ["wlan0", "wlan1", "wlan2"] * 2

    def test_antennas_never_reserved_come_first_in_the_antenna_order(self):
        mgr = _manager("round_robin", "wlc", "wlb", "wla", configured=("wlb",))
        assert [_reserve_and_release(mgr) for _ in range(3)] == ["wlb", "wla", "wlc"]

    def test_a_reservation_by_interface_counts_as_a_use(self):
        mgr = _manager("round_robin", "wlan0", "wlan1")
        r = mgr.create(60, device_id="wlan0")
        mgr.delete(r.reservation_id)
        assert _reserve_and_release(mgr) == "wlan1"

    def test_a_reserved_antenna_is_not_chosen(self):
        mgr = _manager("round_robin", "wlan0", "wlan1")
        mgr.create(60)  # wlan0, kept
        assert [_reserve_and_release(mgr) for _ in range(3)] == ["wlan1"] * 3


class TestLeastReserved:
    def test_the_antenna_with_the_least_reserved_time_is_chosen(self, monkeypatch):
        clock = [1000.0]
        monkeypatch.setattr("time.monotonic", lambda: clock[0])
        mgr = _manager("least_reserved", "wlan0", "wlan1")
        # wlan0: one long reservation (600 s). wlan1: three short ones (3 x 60 s).
        r = mgr.create(3600)
        assert r.device_id == "wlan0"  # equal (0 s): the antenna order decides
        clock[0] += 600
        mgr.delete(r.reservation_id)
        chosen = []
        for _ in range(3):
            r = mgr.create(3600)
            chosen.append(r.device_id)
            clock[0] += 60
            mgr.delete(r.reservation_id)
        # round_robin would alternate; least_reserved stays on wlan1 until it has more time.
        assert chosen == ["wlan1"] * 3
        assert mgr.reserved_seconds() == {"wlan0": 600, "wlan1": 180}

    def test_a_reserved_antenna_is_not_chosen(self):
        mgr = _manager("least_reserved", "wlan0", "wlan1")
        mgr.create(60, device_id="wlan1")
        assert [_reserve_and_release(mgr) for _ in range(2)] == ["wlan0", "wlan0"]


class TestRandom:
    def test_only_free_antennas_are_chosen(self):
        mgr = _manager("random", "wlan0", "wlan1", "wlan2")
        held = mgr.create(60, device_id="wlan1")
        chosen = {_reserve_and_release(mgr) for _ in range(30)}
        assert chosen == {"wlan0", "wlan2"}
        assert mgr.get(held.reservation_id) is not None

    def test_every_free_antenna_can_be_chosen(self):
        mgr = _manager("random", "wlan0", "wlan1", "wlan2", seed=7)
        assert {_reserve_and_release(mgr) for _ in range(30)} == {"wlan0", "wlan1", "wlan2"}


@pytest.mark.parametrize("selection", ["sequential", "round_robin", "least_reserved", "random"])
def test_the_config_accepts_each_selection(selection):
    settings = {**REQUIRED_SETTINGS, "antenna_selection": selection}
    config = AppConfig(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", **settings)
    assert config.antenna_selection == selection


def test_the_config_refuses_an_unknown_selection():
    settings = {**REQUIRED_SETTINGS, "antenna_selection": "first"}
    with pytest.raises(ValidationError, match="antenna_selection"):
        AppConfig(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", **settings)


def test_the_service_passes_the_selection_and_the_configured_order(config):
    from wilab.api.context import AppContext

    ctx = AppContext.build(config)
    assert ctx.reservations._selection == config.antenna_selection
    assert list(ctx.reservations._configured) == [a.interface for a in config.customize_antennas if not a.disable]
