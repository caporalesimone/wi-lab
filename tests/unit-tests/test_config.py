import os
from pathlib import Path

import pytest
import yaml
from conftest import REQUIRED_SETTINGS, REQUIRED_YAML, make_config
from pydantic import ValidationError

from wilab.config import AppConfig, NetworkEntry, load_config


class TestConfigLoading:
    """Tests for configuration file loading and validation."""

    def test_load_config_example(self):
        """Test loading the config.example.yaml file."""
        path = os.path.join(os.getcwd(), 'config.example.yaml')
        cfg = load_config(path)
        assert isinstance(cfg, AppConfig)
        assert cfg.api_port == 8080
        assert cfg.customize_antennas[0].device_id == 'wlxbc071dc527d6'
        assert cfg.customize_antennas[0].interface == 'wlxbc071dc527d6'

    def test_load_config_default_path(self):
        """Test loading config from default location."""
        cfg = load_config()
        assert isinstance(cfg, AppConfig)
        assert cfg.auth_token == "secret-token-12345"

    def test_config_has_required_fields(self):
        """Test that loaded config has all required fields."""
        cfg = load_config()
        assert hasattr(cfg, 'auth_token')
        assert hasattr(cfg, 'api_port')
        assert hasattr(cfg, 'dhcp_base_network')
        assert hasattr(cfg, 'upstream_interface')
        assert hasattr(cfg, 'dns_server')
        assert hasattr(cfg, 'customize_antennas')

    def test_config_defaults(self):
        """Test that config has correct default values."""
        cfg = load_config()
        assert cfg.api_port == 8080
        assert cfg.min_timeout == 60
        assert cfg.max_timeout == 86400  # 24 hours

    def test_config_file_not_found(self):
        """Test that SystemExit is raised for missing config file."""
        with pytest.raises(SystemExit) as exc_info:
            load_config('/nonexistent/path/config.yaml')
        assert "Configuration file not found" in str(exc_info.value)


class TestNetworkEntryValidation:
    """Tests for NetworkEntry validation."""

    def test_valid_network_entry(self):
        """Test creating a valid NetworkEntry."""
        entry = NetworkEntry(
            interface='wlan0',
            display_name='test-device'
        )
        assert entry.interface == 'wlan0'
        assert entry.device_id == 'wlan0'
        assert entry.display_name == 'test-device'

    def test_network_entry_with_display_name(self):
        """Test creating a NetworkEntry with display_name."""
        entry = NetworkEntry(
            interface='wlan0',
            display_name='bench-antenna-1'
        )
        assert entry.device_id == 'wlan0'
        assert entry.display_name == 'bench-antenna-1'

    def test_network_entry_missing_display_name(self):
        """Test that missing display_name raises validation error."""
        with pytest.raises(ValueError):
            NetworkEntry(interface='wlan0')

    def test_device_id_equals_interface(self):
        """Test that device_id is always equal to interface name."""
        entry = NetworkEntry(interface='wlx782051245264', display_name='antenna')
        assert entry.device_id == 'wlx782051245264'

    def test_config_without_net_id_is_valid(self):
        """Test that configuration without net_id is valid (new format)."""
        entry = NetworkEntry(interface='wlan0', display_name='test')
        assert entry.interface == 'wlan0'

    def test_each_interface_has_unique_device_id(self):
        """Test that each configured interface has unique device_id."""
        cfg = load_config()
        device_ids = [n.device_id for n in cfg.customize_antennas]
        assert len(device_ids) == len(set(device_ids))


class TestConfigIntegration:
    """Integration tests for config with NetworkManager."""

    def test_dhcp_base_network_valid_cidr(self):
        """Test that dhcp_base_network is valid CIDR."""
        cfg = load_config()
        assert '/' in cfg.dhcp_base_network
        from ipaddress import IPv4Network
        IPv4Network(cfg.dhcp_base_network, strict=False)  # Should not raise


class TestMinTimeoutConstraint:
    """Tests for min_timeout hardcoded floor."""

    def test_min_timeout_below_10_rejected(self, tmp_path):
        """min_timeout < 10 is rejected at config validation."""
        cfg_file = tmp_path / "bad.yaml"
        cfg_file.write_text(
            "auth_token: test\n"
            "dhcp_base_network: '192.168.120.0/24'\n"
            "dns_server: '8.8.8.8'\n" + REQUIRED_YAML + ""
            "min_timeout: 5\n"
            "customize_antennas:\n"
            "  - interface: wlan0\n"
            "    display_name: test\n"
            "    enable_dfs_channels: false\n"
        )
        with pytest.raises(SystemExit, match="min_timeout"):
            load_config(str(cfg_file))

    def test_min_timeout_10_accepted(self, tmp_path):
        """min_timeout = 10 is accepted (boundary)."""
        cfg_file = tmp_path / "ok.yaml"
        cfg_file.write_text(
            "auth_token: test\n"
            "dhcp_base_network: '192.168.120.0/24'\n"
            "dns_server: '8.8.8.8'\n" + REQUIRED_YAML + ""
            "min_timeout: 10\n"
            "customize_antennas:\n"
            "  - interface: wlan0\n"
            "    display_name: test\n"
            "    enable_dfs_channels: false\n"
        )
        cfg = load_config(str(cfg_file))
        assert cfg.min_timeout == 10


class TestAllowUnlimitedReservationConfig:
    """Tests for allow_unlimited_reservation config field."""

    def test_default_is_false(self):
        """allow_unlimited_reservation defaults to False."""
        cfg = load_config()
        assert cfg.allow_unlimited_reservation is False

@pytest.mark.parametrize("country", ["EU", "ETSI", "FCC", "it", "I1", ""])
def test_invalid_regulatory_country_is_rejected(country):
    from pydantic import ValidationError


    with pytest.raises(ValidationError, match="country_code"):
        make_config(auth_token="test", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", country_code=country)


@pytest.mark.parametrize("country", ["IT", "JP", "US", "XY"])
def test_country_code_shape_and_valid_japan(country):

    config = make_config(auth_token="test", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", country_code=country)
    assert config.country_code == country



@pytest.mark.parametrize("port", [8080, 53, 67])
def test_captive_portal_port_must_not_clash(port):
    """NET-10: the portal port differs from the API (on every address), DNS and DHCP."""
    with pytest.raises(ValidationError, match="captive_portal_port"):
        make_config(auth_token="test", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", captive_portal_port=port)


def test_the_api_can_use_80_with_the_portal_elsewhere():
    config = make_config(auth_token="test", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", api_port=80)
    assert config.captive_portal_port == 8081


@pytest.mark.parametrize("key", [
    "api_port", "captive_portal_port", "max_timeout", "min_timeout", "allow_unlimited_reservation",
    "upstream_interface", "country_code", "protected_commands_password",
    "cors_origins", "antenna_selection",
])
def test_every_setting_is_required(key):
    """Whoever writes config.yaml chooses every value: no silent default."""
    from conftest import REQUIRED_SETTINGS
    from pydantic import ValidationError

    settings = {k: v for k, v in REQUIRED_SETTINGS.items() if k != key}
    with pytest.raises(ValidationError, match=key):
        AppConfig(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8", **settings)


def test_only_hostapd_debug_dir_and_antennas_may_be_omitted():
    config = make_config(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8")
    assert config.hostapd_debug_dir is None and config.customize_antennas == []


# --------------------------------------------------------------------------- watchdog budgets


def test_watchdog_section_with_the_historic_values():
    from conftest import make_config

    config = make_config(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="1.1.1.1")
    budget = config.watchdog.budget("ap_restores", "mt7921u")
    assert (budget.limit, budget.window_minutes) == (3, 60)
    assert config.watchdog.budget("dhcp_restarts", None).limit == 3


def test_watchdog_driver_override_takes_what_it_sets_and_the_rest_from_the_default():
    from wilab.config import WatchdogConfig

    watchdog = WatchdogConfig.model_validate({
        "ap_restores": {"limit": 3, "window_minutes": 30},
        "dhcp_restarts": {"limit": 3, "window_minutes": 60},
        "drivers": {"mt7921u": {"ap_restores": {"limit": 6}}},
    })
    mt = watchdog.budget("ap_restores", "mt7921u")
    assert (mt.limit, mt.window_minutes) == (6, 30)
    assert watchdog.budget("ap_restores", "rtw88_8822bu").limit == 3
    assert watchdog.budget("dhcp_restarts", "mt7921u").limit == 3


def test_watchdog_section_and_its_two_budgets_are_required():
    from conftest import REQUIRED_SETTINGS, make_config
    from pydantic import ValidationError

    base = {"auth_token": "t", "dhcp_base_network": "192.168.120.0/24", "dns_server": "1.1.1.1"}
    settings = {k: v for k, v in REQUIRED_SETTINGS.items() if k != "watchdog"}
    from wilab.config import AppConfig
    with pytest.raises(ValidationError):
        AppConfig(**settings, **base)
    with pytest.raises(ValidationError):
        make_config(**base, watchdog={"ap_restores": {"limit": 3, "window_minutes": 60}})
    config = make_config(**base, watchdog={
        "ap_restores": {"limit": 3, "window_minutes": 60}, "dhcp_restarts": {"limit": 2, "window_minutes": 30},
    })
    assert config.watchdog.drivers == {}   # optional


_BUDGETS = {"ap_restores": {"limit": 3, "window_minutes": 60}, "dhcp_restarts": {"limit": 3, "window_minutes": 60}}


@pytest.mark.parametrize("section", [
    {**_BUDGETS, "ap_restores": {"limit": 0, "window_minutes": 60}},
    {**_BUDGETS, "ap_restores": {"limit": 3}},                         # window missing
    {**_BUDGETS, "ap_restore": {"limit": 3}},                          # typo
    {**_BUDGETS, "drivers": {"mt7921u": {"ap_restores": {"limt": 3}}}},  # typo
    {**_BUDGETS, "dhcp_restarts": {"limit": 3, "window_minutes": 0}},
])
def test_watchdog_section_mistakes_stop_the_service(section):
    from pydantic import ValidationError

    from wilab.config import WatchdogConfig

    with pytest.raises(ValidationError):
        WatchdogConfig.model_validate(section)


def test_log_level_is_required_and_checked():
    """`log_level` is the first setting of config.yaml: required, one of four names, any case."""
    base = {"auth_token": "t", "dhcp_base_network": "192.168.120.0/24", "dns_server": "1.1.1.1"}
    assert make_config(**base, log_level="warning").log_level == "WARNING"
    settings = {**REQUIRED_SETTINGS, **base}
    settings.pop("log_level")
    with pytest.raises(ValidationError, match="log_level"):
        AppConfig(**settings)
    with pytest.raises(ValidationError, match="log_level"):
        make_config(**base, log_level="VERBOSE")


def test_log_level_is_the_first_setting_of_the_example():
    example = (Path(__file__).resolve().parents[2] / "config.example.yaml").read_text()
    keys = [line.split(":")[0] for line in example.splitlines() if line and line[0].isalpha()]
    assert keys[0] == "log_level"
    assert yaml.safe_load(example)["log_level"] == "INFO"


def test_a_yaml_syntax_error_is_a_clear_exit_not_a_traceback(tmp_path):
    """FS-6."""
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text("auth_token: [unclosed\n")
    with pytest.raises(SystemExit, match="not valid YAML"):
        load_config(str(cfg_file))


def test_an_unreadable_config_is_a_clear_exit(tmp_path):
    with pytest.raises(SystemExit, match="cannot be read"):
        load_config(str(tmp_path))   # a directory


def test_the_removed_internet_enabled_by_default_is_ignored():
    """RV-02: an old config.yaml with `internet_enabled_by_default` still loads."""
    config = make_config(auth_token="t", dhcp_base_network="192.168.120.0/24", dns_server="8.8.8.8",
                         internet_enabled_by_default=True)
    assert not hasattr(config, "internet_enabled_by_default")
