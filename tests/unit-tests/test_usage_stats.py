"""Uptime in GET /status and real reserved time of each antenna in GET /antennas."""

import time

import pytest
from conftest import registry_of

from wilab import uptime
from wilab.reservation import ReservationManager


class FakeMonotonic:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    fake = FakeMonotonic()
    monkeypatch.setattr(time, "monotonic", fake)
    return fake


@pytest.fixture
def client(app):
    from fastapi.testclient import TestClient

    return TestClient(app)


class TestReservedSeconds:
    def test_a_device_never_reserved_is_not_counted(self, clock):
        assert ReservationManager(registry_of("wlan0")).reserved_seconds() == {}

    def test_the_current_reservation_counts_until_now(self, clock):
        mgr = ReservationManager(registry_of("wlan0"))
        mgr.create(3600)
        clock.now += 90
        assert mgr.reserved_seconds() == {"wlan0": 90}

    def test_a_release_counts_the_real_time_not_the_requested_duration(self, clock):
        mgr = ReservationManager(registry_of("wlan0"))
        r = mgr.create(3600)
        clock.now += 600
        mgr.delete(r.reservation_id)
        clock.now += 1000
        assert mgr.reserved_seconds() == {"wlan0": 600}

    def test_an_expired_reservation_counts_until_its_expiry(self, clock):
        mgr = ReservationManager(registry_of("wlan0"))
        mgr.create(60)
        clock.now += 500  # expired 440 s ago, not yet cleaned up
        assert mgr.reserved_seconds() == {"wlan0": 60}
        mgr.expire()
        clock.now += 100
        assert mgr.reserved_seconds() == {"wlan0": 60}

    def test_reservations_add_up_for_each_device(self, clock):
        mgr = ReservationManager(registry_of("wlan0", "wlan1"))
        for seconds in (100, 200):
            r = mgr.create(3600, device_id="wlan0")
            clock.now += seconds
            mgr.delete(r.reservation_id)
        mgr.create(0, device_id="wlan1")  # unlimited
        clock.now += 50
        assert mgr.reserved_seconds() == {"wlan0": 300, "wlan1": 50}


class TestUptime:
    def test_uptime_counts_from_the_start(self, clock):
        uptime.mark_started()
        clock.now += 125
        assert uptime.uptime_seconds() == 125

    def test_started_at_is_the_wall_clock_of_the_start(self):
        before = time.time()
        uptime.mark_started()
        assert before <= uptime.started_at() <= time.time()


def test_status_and_antennas_show_the_statistics(client, monkeypatch):
    from conftest import configured_devices

    from wilab.config import load_config

    cfg = load_config()
    token = {"Authorization": f"Bearer {cfg.auth_token}"}
    rmgr = ReservationManager(configured_devices(cfg))
    monkeypatch.setattr(client.app.state.context, "reservations", rmgr)
    status = client.get("/api/v2/status", headers=token).json()
    assert isinstance(status["uptime_seconds"], int) and status["uptime_seconds"] >= 0
    assert status["started_at"].endswith("Z") and "." not in status["started_at"]  # whole seconds
    rmgr.create(3600)
    antennas = client.get("/api/v2/antennas", headers=token).json()["antennas"]
    assert all(isinstance(a["reserved_seconds"], int) for a in antennas)
    one = client.get(f"/api/v2/antennas/{antennas[0]['interface']}", headers=token).json()
    assert "reserved_seconds" in one
