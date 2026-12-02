"""NET-2: a network never reports success without the NAT and isolation it claims.

NET-4: the misleading "Isolation disabled for testing" log line is gone.
"""

import logging
from unittest.mock import Mock

import pytest
from conftest import (
    configured_devices,
    create_network,
    network_body,
    reservation_body,
    with_key,
)
from fastapi.testclient import TestClient

from wilab.config import load_config
from wilab.models import NetworkCreateRequest
from wilab.network.commands import CommandError
from wilab.wifi.manager import NetworkManager, StartupFailure


def _request(**kwargs) -> NetworkCreateRequest:
    return NetworkCreateRequest(
        ssid="fw", channel=6, encryption="open", band="2.4ghz", tx_power_level=4, **kwargs,
    )


@pytest.fixture
def manager(monkeypatch) -> NetworkManager:
    mgr = NetworkManager(load_config(), configured_devices())
    monkeypatch.setattr(mgr.dhcp_server, "start", Mock(return_value={}))
    monkeypatch.setattr(mgr.dhcp_server, "stop", Mock())
    monkeypatch.setattr(mgr.hostapd_manager, "start", Mock())
    monkeypatch.setattr(mgr.hostapd_manager, "stop", Mock())
    return mgr


def test_nat_failure_fails_the_startup_and_rolls_back(monkeypatch, manager):
    device = manager.config.customize_antennas[0].device_id
    monkeypatch.setattr(
        manager.nat_manager, "enable_nat", Mock(side_effect=RuntimeError("Cannot enable NAT: no default route")),
    )
    release = Mock(wraps=manager.release_device)
    monkeypatch.setattr(manager, "release_device", release)
    with pytest.raises(StartupFailure, match="enable Internet") as failure:
        manager.start_network(device, _request(internet_enabled=True))
    assert not failure.value.kind.radio and not failure.value.kind.cleanup_failed
    assert device not in manager.active
    # Once before the start, once for the rollback that tears the AP down.
    assert release.call_count == 2
    assert not manager.nat_manager.has_pending_network(device)
    assert not manager.isolation_manager.get_active_subnets()


def test_isolation_failure_fails_the_startup_and_removes_nat(monkeypatch, manager):
    device = manager.config.customize_antennas[0].device_id
    # Another network is already isolated, so this one needs blocking rules.
    manager.isolation_manager._active_subnets.add("192.168.199.0/24")
    monkeypatch.setattr(
        manager.isolation_manager, "_block_traffic", Mock(side_effect=CommandError("iptables failed")),
    )
    with pytest.raises(StartupFailure, match="isolate network"):
        manager.start_network(device, _request(internet_enabled=True))
    assert device not in manager.active
    assert not manager.nat_manager.has_pending_network(device)
    assert manager.isolation_manager.get_active_subnets() == ["192.168.199.0/24"]


def test_rollback_removes_isolation_of_a_network_that_never_became_active(monkeypatch, manager):
    device = manager.config.customize_antennas[0].device_id
    removed = []
    original = manager.isolation_manager.remove_network
    monkeypatch.setattr(
        manager.isolation_manager, "remove_network", lambda subnet: removed.append(subnet) or original(subnet),
    )
    status = manager.start_network(device, _request(internet_enabled=False))
    # A rollback runs before the network is registered in `active`: the teardown
    # must still find the subnet, from the assignment.
    manager.active.pop(device)
    manager.release_device(device)
    assert removed == [status.subnet]
    assert not manager.isolation_manager.get_active_subnets()


def test_successful_start_logs_no_false_isolation_line(manager, caplog):
    device = manager.config.customize_antennas[0].device_id
    with caplog.at_level(logging.INFO):
        manager.start_network(device, _request(internet_enabled=True))
    assert "Isolation rules applied" in caplog.text
    assert "Isolation disabled for testing" not in caplog.text


def test_api_reports_start_failed_and_keeps_the_reservation(monkeypatch, context, app):
    config = context.config
    mgr = context.manager
    monkeypatch.setattr(mgr.hostapd_manager, "start", Mock())
    monkeypatch.setattr(mgr.hostapd_manager, "stop", Mock())
    monkeypatch.setattr(mgr.dhcp_server, "start", Mock(return_value={}))
    monkeypatch.setattr(mgr.dhcp_server, "stop", Mock())
    monkeypatch.setattr(
        mgr.nat_manager, "enable_nat", Mock(side_effect=RuntimeError("Cannot enable NAT: no default route")),
    )
    headers = {"Authorization": f"Bearer {config.auth_token}"}
    body = {"ssid": "fw", "channel": 6, "band": "2.4ghz", "encryption": "open",
            "tx_power_level": 4, "internet_enabled": True}
    with TestClient(app) as client:
        rid = client.post("/api/v2/reservations", headers=with_key(headers), json=reservation_body(60)).json()[
            "reservation_id"
        ]
        _, response = create_network(client, headers, f"/api/v2/access-point/{rid}", network_body(**body))
        network = response.json()
        assert network["state"] == "start_failed"
        assert "enable Internet" in network["error"]["message"]
        assert network["active"] is False
        assert client.get(f"/api/v2/reservations/{rid}", headers=headers).status_code == 200


def test_host_guard_and_isolation_are_in_place_before_hostapd_starts(monkeypatch):
    """FS-14: a client that associates at once never finds the host unprotected."""
    from unittest.mock import Mock

    from wilab.wifi.hostapd import HostapdCancelled

    mgr = NetworkManager(load_config(), configured_devices())
    device = mgr.config.customize_antennas[0].device_id
    events: list[str] = []
    monkeypatch.setattr(mgr.host_guard, "add", lambda *a, **k: events.append("guard"))
    monkeypatch.setattr(mgr.isolation_manager, "add_network", lambda *a, **k: events.append("isolation"))

    def hostapd_start(**_kwargs):
        events.append("hostapd")
        raise HostapdCancelled("stop here")

    monkeypatch.setattr(mgr.hostapd_manager, "start", Mock(side_effect=hostapd_start))
    monkeypatch.setattr(mgr, "release_device", lambda _d: None)
    from wilab.wifi.manager import StartupFailure

    with pytest.raises(StartupFailure):
        mgr.start_network(device, _request(), cancelled=lambda: True)
    assert events[:3] == ["guard", "isolation", "hostapd"]
