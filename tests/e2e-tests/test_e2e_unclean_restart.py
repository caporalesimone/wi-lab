"""STAB-4: after an unclean shutdown the next start leaves no stale shaping, address or file.

The service is killed with SIGKILL (only the main process) while a network
runs a degraded QoS profile; systemd restarts it (Restart=always). Needs
WILAB_E2E_RESTART=1: every client of the service loses its reservations.
"""

import time

import httpx
import pytest
from wilab_e2e import Server, WiLab, wait_for


def _api_up(wilab: WiLab, since: float, server: Server) -> bool:
    try:
        return server.service_started_at() > since and wilab.http.get("/status").status_code == 200
    except (httpx.HTTPError, ValueError):
        return False


@pytest.mark.service_restart
def test_unclean_restart_cleans_shaping_addresses_and_runtime_files(wilab: WiLab, server: Server) -> None:
    antenna = wilab.reserve()
    assert wilab.create(antenna).status_code == 200
    profiles = wilab.http.get("/qos/profiles").json()
    assert isinstance(profiles, list) and profiles, "no QoS profile in the catalogue"
    started = wilab.http.post(
        f"/reservations/{antenna.reservation_id}/qos/profile", json={"profile_id": profiles[0]["id"]},
    )
    assert started.status_code == 200, started.text
    assert wait_for(lambda: "htb" in server.qdiscs(antenna.interface) or "netem" in server.qdiscs(antenna.interface),
                    timeout=15, interval=1)

    before = time.time()
    server.kill_service_main()
    # Restart=always waits RestartSec (10 s) before starting again.
    assert wait_for(lambda: _api_up(wilab, before, server), timeout=90, interval=2), "service did not come back"
    journal = server.journal(before)

    leftovers = server.qdiscs(antenna.interface)
    assert "netem" not in leftovers and "htb" not in leftovers, leftovers
    assert server.wilab_ifbs() == []
    assert server.ipv4_addresses(antenna.interface) == []
    assert "Existing dnsmasq PID file" not in journal

    # The old reservation is gone with the process; a new one gets a working network.
    wilab.reserved.clear()
    again = wilab.reserve(interface=antenna.interface)
    assert wilab.create(again).status_code == 200


def _service_is_back(wilab: WiLab, since: float, server: Server) -> bool:
    return wait_for(lambda: _api_up(wilab, since, server) and len(wilab.interfaces()) >= 1, timeout=90, interval=2)


def _two_access_points(wilab: WiLab) -> list[str]:
    started: list[str] = []
    for interface in wilab.interfaces()[:2]:
        antenna = wilab.reserve(interface=interface)
        assert wilab.create(antenna, ssid=f"wilab-e2e-stop-{len(started)}").status_code == 200
        started.append(interface)
    return started


@pytest.mark.service_restart
def test_service_stop_stops_the_access_points_itself(wilab: WiLab, server: Server) -> None:
    """FS-13 (KillMode=mixed): `systemctl stop` lets Wi-Lab stop its access points; nothing is left."""
    started = _two_access_points(wilab)
    assert server.pids("hostapd")
    before = time.time()
    server.sudo(["systemctl", "stop", "wi-lab"])
    try:
        journal = server.journal(before)
        assert "Shutting down all networks" in journal and "All networks shut down" in journal
        assert "timed out" not in journal and "SIGKILL" not in journal
        assert server.pids("hostapd") == [] and server.pids("dnsmasq") == []
    finally:
        server.sudo(["systemctl", "start", "wi-lab"])
    wilab.reserved.clear()   # the reservations ended with the process
    assert _service_is_back(wilab, before, server), "service did not come back"
    for interface in started:
        assert server.wilab_rules(interface) == [], interface


@pytest.mark.service_restart
def test_service_kill_leaves_no_orphan_and_no_rule(wilab: WiLab, server: Server) -> None:
    """FS-13: after a SIGKILL of the whole unit, the restart leaves no hostapd, dnsmasq or rule."""
    started = _two_access_points(wilab)
    before = time.time()
    server.sudo(["systemctl", "kill", "--signal=SIGKILL", "wi-lab"])
    wilab.reserved.clear()
    assert _service_is_back(wilab, before, server), "service did not come back"
    assert server.pids("hostapd") == []
    for interface in started:
        assert server.dnsmasq_pids(interface) == [], interface
        assert server.wilab_rules(interface) == [], interface
    assert wilab.http.get("/status").json()["service"]["health"] == "good"
