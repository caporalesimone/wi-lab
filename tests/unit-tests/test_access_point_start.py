"""`access_point_start` in config.yaml: the time limits of an access point start, per kernel driver."""

import logging
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml
from conftest import REQUIRED_SETTINGS, active_network, configured_devices, make_config
from pydantic import ValidationError

from wilab import heartbeat
from wilab.api import discovery as api_discovery
from wilab.api.routes import network as network_routes
from wilab.config import AccessPointStartConfig, AppConfig, StartLimits, load_config
from wilab.config_validation import validate_config_file
from wilab.devices import Device, DeviceRegistry
from wilab.models import NetworkCreateRequest
from wilab.wifi import hostapd
from wilab.wifi import watchdog as watchdog_module
from wilab.wifi.hostapd import Probe
from wilab.wifi.manager import NetworkManager

BASE = {"auth_token": "t", "dhcp_base_network": "192.168.120.0/24", "dns_server": "1.1.1.1"}
RTW = {"ready_seconds": 30, "dfs_ready_seconds": 90}
SECTION = {"ready_seconds": 10, "dfs_ready_seconds": 75, "drivers": {"rtw88_8822bu": RTW}}


# --------------------------------------------------------------------------- configuration


def test_the_section_is_required():
    settings = {k: v for k, v in REQUIRED_SETTINGS.items() if k != "access_point_start"}
    with pytest.raises(ValidationError, match="access_point_start"):
        AppConfig(**settings, **BASE)


@pytest.mark.parametrize("missing", ["ready_seconds", "dfs_ready_seconds"])
def test_both_default_limits_are_required(missing):
    section = {k: v for k, v in SECTION.items() if k != missing}
    with pytest.raises(ValidationError, match=missing):
        AccessPointStartConfig.model_validate(section)


def test_drivers_is_optional():
    config = make_config(**BASE, access_point_start={"ready_seconds": 10, "dfs_ready_seconds": 75})
    assert config.access_point_start.drivers is None
    assert config.access_point_start.limits("rtw88_8822bu") == StartLimits(ready_seconds=10, dfs_ready_seconds=75)


def test_a_driver_has_its_own_limits_and_the_others_use_the_default():
    section = AccessPointStartConfig.model_validate(SECTION)
    assert section.limits("rtw88_8822bu") == StartLimits(**RTW)
    assert section.limits("mt7921u") == StartLimits(ready_seconds=10, dfs_ready_seconds=75)
    assert section.limits(None) == StartLimits(ready_seconds=10, dfs_ready_seconds=75)


@pytest.mark.parametrize("section", [
    {**SECTION, "drivers": {}},                                               # empty drivers
    {**SECTION, "drivers": {"rtw88_8822bu": None}},                           # a driver without limits
    {**SECTION, "drivers": {"rtw88_8822bu": {"ready_seconds": 30}}},          # dfs_ready_seconds missing
    {**SECTION, "drivers": {"rtw88_8822bu": {"dfs_ready_seconds": 90}}},      # ready_seconds missing
    {**SECTION, "drivers": {"rtw88_8822bu": {**RTW, "ready": 30}}},           # typo
    {**SECTION, "ready_seconds": 4},
    {**SECTION, "ready_seconds": 121},
    {**SECTION, "dfs_ready_seconds": 64},                                     # shorter than the radar check
    {**SECTION, "dfs_ready_seconds": 301},
    {**SECTION, "drivers": {"rtw88_8822bu": {**RTW, "ready_seconds": 0}}},
    {**SECTION, "ready": 10},                                                 # typo
])
def test_mistakes_in_the_section_stop_the_service(section):
    with pytest.raises(ValidationError):
        AccessPointStartConfig.model_validate(section)


def test_validation_names_the_field_of_an_empty_drivers(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump({**REQUIRED_SETTINGS, **BASE, "access_point_start": {**SECTION, "drivers": {}}}))
    errors, _warnings = validate_config_file(str(path))
    assert errors == ["Invalid configuration field: access_point_start.drivers"]


def test_validation_names_the_missing_limit_of_a_driver(tmp_path):
    path = tmp_path / "config.yaml"
    section = {**SECTION, "drivers": {"rtw88_8822bu": {"ready_seconds": 30}}}
    path.write_text(yaml.safe_dump({**REQUIRED_SETTINGS, **BASE, "access_point_start": section}))
    errors, _warnings = validate_config_file(str(path))
    assert errors == ["Invalid configuration field: access_point_start.drivers.rtw88_8822bu.dfs_ready_seconds"]


def test_the_example_has_the_default_limits_and_valid_driver_examples():
    example = Path(__file__).resolve().parents[2] / "config.example.yaml"
    config = load_config(str(example))
    assert config.access_point_start.limits(None) == StartLimits(ready_seconds=10, dfs_ready_seconds=75)
    # The commented drivers block is valid when the comment marks are removed.
    lines = example.read_text().splitlines()
    start = lines.index("access_point_start:")
    block = []
    for line in lines[start:]:
        if block and not line.startswith(" "):
            break
        block.append(line.replace("  # ", "  ", 1) if line.startswith("  # ") else line)
    section = AccessPointStartConfig.model_validate(yaml.safe_load("\n".join(block))["access_point_start"])
    assert section.limits("rtw88_8822bu") == StartLimits(**RTW)
    assert section.limits("mt7921u") == StartLimits(ready_seconds=10, dfs_ready_seconds=75)


# --------------------------------------------------------------------------- use of the limits


def _manager_with_driver(driver: str | None) -> NetworkManager:
    config = make_config(**BASE, access_point_start=SECTION)
    return NetworkManager(config, DeviceRegistry([Device(interface="wls16", display_name="a", driver=driver)]))


@pytest.mark.parametrize("driver, limits", [
    ("rtw88_8822bu", StartLimits(**RTW)),
    ("mt7921u", StartLimits(ready_seconds=10, dfs_ready_seconds=75)),
    (None, StartLimits(ready_seconds=10, dfs_ready_seconds=75)),
])
def test_the_manager_gives_the_limits_of_the_driver_of_the_antenna(driver, limits):
    assert _manager_with_driver(driver).start_limits("wls16") == limits


def test_an_antenna_that_is_not_managed_gets_the_default_limits():
    assert _manager_with_driver("rtw88_8822bu").start_limits("wlan9") == StartLimits(
        ready_seconds=10, dfs_ready_seconds=75,
    )


@pytest.mark.parametrize("band, channel, expected", [("2.4ghz", 6, 30.0), ("5ghz", 52, 90.0)])
def test_hostapd_waits_for_the_limit_of_the_channel(monkeypatch, tmp_path, band, channel, expected):
    mgr = hostapd.HostapdManager()
    waited: list[float] = []
    monkeypatch.setattr(hostapd, "HOSTAPD_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(hostapd, "execute_command", lambda *a, **k: "")
    monkeypatch.setattr(hostapd, "execute_iw", lambda *a, **k: "")
    monkeypatch.setattr(hostapd, "start_foreground", lambda *a, **k: Mock())
    monkeypatch.setattr(hostapd, "MONITOR_CONTROL", False)
    monkeypatch.setattr(
        mgr, "_wait_until_ready",
        lambda process, interface, control_dir, timeout, cancelled=None: waited.append(timeout),
    )
    mgr.start(
        net_id="wls16", interface="wls16", ssid="T", channel=channel, encryption="open", password=None,
        hidden=False, band=band, limits=StartLimits(**RTW),
    )
    assert waited == [expected]


@pytest.mark.parametrize("driver, channel, expected", [
    ("rtw88_8822bu", 6, 35.0), ("rtw88_8822bu", 52, 95.0), ("mt7921u", 6, 15.0), ("mt7921u", 52, 80.0),
])
def test_the_retry_of_a_create_counts_the_limit_of_the_antenna(driver, channel, expected):
    req = NetworkCreateRequest(
        ssid="T", channel=channel, encryption="open", band="2.4ghz" if channel == 6 else "5ghz", tx_power_level=4,
    )
    assert network_routes._start_time(_manager_with_driver(driver), "wls16", req) == expected


def test_the_watchdog_waits_for_the_radar_check_limit_of_the_driver(monkeypatch, context):
    monkeypatch.setattr(heartbeat, "beat", lambda _name: None)
    manager = context.manager
    reservations = context.reservations
    device = reservations.create(0).device_id
    monkeypatch.setattr(manager.devices.get(device), "driver", "rtw88_8822bu")
    monkeypatch.setattr(manager.config, "access_point_start", AccessPointStartConfig.model_validate(SECTION))
    monkeypatch.setitem(manager.active, device, active_network(interface=device))
    monkeypatch.setattr(manager.hostapd_manager, "is_running", Mock(return_value=True))
    monkeypatch.setattr(manager.hostapd_manager, "probe", Mock(return_value=Probe(False, state="DFS")))
    restart = Mock()
    monkeypatch.setattr(manager.watchdog, "_restart", restart)
    watch = watchdog_module.DeviceWatch(device)
    watch.current = manager.active[device]
    watch.dfs_since = 0.0
    # 80 s: after the default limit (75 s), within the limit of the driver (90 s).
    monkeypatch.setattr(watchdog_module.time, "monotonic", lambda: 80.0)
    manager.watchdog.tick(reservations, watch)
    assert watch.misses == 0
    restart.assert_not_called()


def test_the_journal_shows_the_limits_of_each_added_antenna(monkeypatch, caplog):
    config = make_config(**BASE, access_point_start=SECTION)
    service = api_discovery.DeviceDiscovery(config, configured_devices(config), Mock())
    added = [Device(interface="wlx1", display_name="a", driver="rtw88_8822bu")]
    monkeypatch.setattr(api_discovery, "scan_new_networks", lambda *a, **k: added)
    monkeypatch.setattr(api_discovery, "exclude_from_host_managers", lambda *a: None)
    monkeypatch.setattr(api_discovery, "warn_wpa_supplicant", lambda *a: None)
    monkeypatch.setattr(api_discovery, "reset_interface", lambda *a: None)
    monkeypatch.setattr(api_discovery, "_warm_channels", lambda *a: None)
    with caplog.at_level(logging.INFO, logger=api_discovery.logger.name):
        service.scan()
    assert "access point start: 30 s, 90 s on DFS" in caplog.text
