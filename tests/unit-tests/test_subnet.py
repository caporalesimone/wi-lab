import json
from ipaddress import IPv4Network

import pytest

from wilab.network.commands import CommandError
from wilab.network.subnet import HostRoutesUnavailable, host_ipv4_networks


def test_host_networks_include_connected_routes_and_local_addresses(monkeypatch):
    routes = [
        {"dst": "default", "dev": "eth0"},
        {"dst": "192.168.0.0/16", "dev": "eth0"},
        {"dst": "192.168.120.1", "dev": "lo", "type": "local"},
        {"dst": "192.168.120.255", "type": "broadcast"},
    ]
    monkeypatch.setattr("wilab.network.subnet.execute_command", lambda cmd, **kwargs: json.dumps(routes))
    assert host_ipv4_networks() == {IPv4Network("192.168.0.0/16"), IPv4Network("192.168.120.1/32")}


def test_route_check_failure_is_reported(monkeypatch):
    def fail(_cmd, **kwargs):
        raise CommandError("unavailable")

    monkeypatch.setattr("wilab.network.subnet.execute_command", fail)
    # A command that fails or times out is transient (FS-25): its own type, so the start repeats it.
    with pytest.raises(HostRoutesUnavailable, match="Cannot read the IPv4 routes of the host"):
        host_ipv4_networks()


def test_unreadable_route_output_is_not_transient(monkeypatch):
    monkeypatch.setattr("wilab.network.subnet.execute_command", lambda cmd, **kwargs: "not json")
    with pytest.raises(ValueError, match="Cannot check AP subnet") as failed:
        host_ipv4_networks()
    assert not isinstance(failed.value, HostRoutesUnavailable)


def test_the_host_routes_are_read_outside_the_allocator_lock(monkeypatch, config):
    """FS-10: `ip` can be slow; a retire waits for this lock while it holds the reservations."""
    from conftest import configured_devices

    from wilab.network import subnet_allocator

    allocator = subnet_allocator.SubnetAllocator(config, configured_devices(config))
    held: list[bool] = []

    def routes() -> set[IPv4Network]:
        held.append(allocator._lock.locked())
        return set()

    monkeypatch.setattr(subnet_allocator, "host_ipv4_networks", routes)
    allocator.allocate(config.customize_antennas[0].device_id)
    assert held == [False]

