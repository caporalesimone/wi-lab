import subprocess
import sys

import pytest
import yaml
from conftest import REQUIRED_SETTINGS, REQUIRED_YAML

from wilab.config_validation import validate_config_file


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"api_port": 65536}, "api_port"),
        ({"min_timeout": 100, "max_timeout": 60}, "max_timeout"),
        ({"dns_server": "not-an-address"}, "dns_server"),
        ({"auth_token": "  "}, "auth_token"),
        ({"customize_antennas": ""}, "customize_antennas"),
    ],
)
def test_optional_config_validation_reports_errors_without_values(tmp_path, changes, message):
    config = {"auth_token": "private-token", "dhcp_base_network": "192.168.120.0/24", "dns_server": "8.8.8.8", **REQUIRED_SETTINGS, **changes}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    errors, warnings = validate_config_file(str(path))
    assert any(message in error for error in errors)
    assert "private-token" not in repr((errors, warnings))


def test_config_validation_warns_about_ignored_fields_and_example_token(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        "auth_token: secret-token-12345\n"
        "dhcp_base_network: 192.168.120.0/24\n"
        "dns_server: 8.8.8.8\n" + REQUIRED_YAML + (
        "customize_antennas:\n"
        "  - interface: wlan0\n"
        "    disable: true\n"
        "    enable_dfs_channels: false\n"
        "    capabilities: [5ghz]\n"
        "    usb_recovery_port: legacy\n"
    ))
    errors, warnings = validate_config_file(str(path))
    assert not errors
    assert any("example" in warning for warning in warnings)
    assert any("capabilities" in warning for warning in warnings)
    assert any("usb_recovery_port" in warning for warning in warnings)


def test_validation_cli_does_not_start_service_or_print_secrets(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("auth_token: private-token\ndhcp_base_network: 192.168.120.0/24\napi_port: 0\n")
    result = subprocess.run(
        [sys.executable, "main.py", "--validate-config", "--config", str(path)],
        capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == 1
    assert "api_port" in result.stdout
    assert "private-token" not in result.stdout + result.stderr
    assert "starting" not in result.stderr.lower()


def test_malformed_yaml_does_not_echo_input(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("auth_token: private-token\nbroken: [")
    errors, _ = validate_config_file(str(path))
    assert errors
    assert "private-token" not in repr(errors)


def test_malformed_yaml_gives_the_position_without_the_line(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text(
        "auth_token: private-token\n"
        "watchdog:\n"
        "  ap_restores:   {limit: 3, window_minutes: 60}\n"
        "  dhcp_restarts: {limit: 3, window_minutes: 60}\n"
        "    mt7921u:\n"
        "      ap_restores: {limit: 5}\n"
    )
    [error], _ = validate_config_file(str(path))
    assert error.startswith("Configuration file is not valid YAML at line 5, column 5: ")
    assert "mt7921u" not in error and "private-token" not in error


# T-15 (BUG-3): `--validate-config` and the service startup give the same verdict.
_PARITY_CASES = [
    {},
    {"api_port": 0},
    {"api_port": 65536},
    {"min_timeout": 100, "max_timeout": 60},
    {"max_timeout": 0},
    {"dns_server": "foo"},
    {"auth_token": "   "},
    {"customize_antennas": ""},
    {"customize_antennas": [{"interface": "wlan0", "display_name": "A", "show_dfs_channels": True}]},  # old key
    {"dhcp_base_network": "10.20.0.0/16"},
    {"country_code": "EU"},
    {"customize_antennas": [{"interface": "wlan0", "disable": True, "enable_dfs_channels": False, "usb_recovery_port": "1-1"}]},
]


@pytest.mark.parametrize("changes", _PARITY_CASES)
def test_offline_validation_and_startup_agree(tmp_path, changes):
    from wilab.config import load_config

    config = {"auth_token": "private-token", "dhcp_base_network": "192.168.120.0/24", "dns_server": "8.8.8.8", **REQUIRED_SETTINGS, **changes}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    errors, _ = validate_config_file(str(path))
    try:
        load_config(str(path))
        started = True
    except SystemExit:
        started = False
    assert started == (not errors), errors


def test_startup_refuses_an_invalid_dns_server(tmp_path):
    from wilab.config import load_config

    path = tmp_path / "config.yaml"
    path.write_text("auth_token: t\ndhcp_base_network: 192.168.120.0/24\ndns_server: foo\n")
    with pytest.raises(SystemExit, match="dns_server"):
        load_config(str(path))


def test_startup_refuses_a_config_without_dns_server(tmp_path):
    """NET-8: no default DNS server; the service says which key is missing."""
    from wilab.config import load_config

    path = tmp_path / "config.yaml"
    path.write_text("auth_token: t\ndhcp_base_network: 192.168.120.0/24\n")
    with pytest.raises(SystemExit, match="dns_server"):
        load_config(str(path))
    errors, _ = validate_config_file(str(path))
    assert any("dns_server" in error for error in errors)


def test_model_errors_name_the_fields_without_values(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("auth_token: private-token\ndhcp_base_network: 192.168.120.0/24\ndns_server: 8.8.8.8\n" + REQUIRED_YAML + (
                    "min_timeout: 100\nmax_timeout: 60\n"))
    errors, _ = validate_config_file(str(path))
    assert errors == ["Invalid configuration: Value error, max_timeout must be positive and at least min_timeout"]


def test_enable_dfs_channels_is_optional_and_false(tmp_path):
    from wilab.config import load_config

    path = tmp_path / "config.yaml"
    path.write_text("auth_token: t\ndhcp_base_network: 192.168.120.0/24\ndns_server: 8.8.8.8\n" + REQUIRED_YAML + (
                    "customize_antennas:\n  - interface: wlan0\n    display_name: A\n"
                    "  - interface: wlan1\n    display_name: B\n    enable_dfs_channels: true\n"))
    assert validate_config_file(str(path)) == ([], [])
    assert [a.enable_dfs_channels for a in load_config(str(path)).customize_antennas] == [False, True]


@pytest.mark.parametrize("old", ["show_dfs", "show_dfs_channels"])
def test_an_old_dfs_key_is_refused_with_its_new_name(tmp_path, old):
    """show_dfs_channels became the optional enable_dfs_channels in 4.1.0, with no alias:
    ignored, an old `true` would turn DFS off without a message."""
    from wilab.config import load_config

    path = tmp_path / "config.yaml"
    path.write_text("auth_token: t\ndhcp_base_network: 192.168.120.0/24\ndns_server: 8.8.8.8\n" + REQUIRED_YAML + (
                    f"customize_antennas:\n  - interface: wlan0\n    {old}: true\n"))
    with pytest.raises(SystemExit, match=f"antennas\\[0\\].{old} was renamed enable_dfs_channels"):
        load_config(str(path))
    errors, _ = validate_config_file(str(path))
    assert errors == ["Invalid configuration field: customize_antennas"]


def test_the_old_antennas_key_is_refused_with_its_new_name(tmp_path):
    """`antennas` became `customize_antennas` in 4.1.0, with no alias: ignored, the old
    section would lose `disable: true`, and Wi-Lab could take a Wi-Fi interface of the host."""
    from wilab.config import load_config

    path = tmp_path / "config.yaml"
    path.write_text("auth_token: t\ndhcp_base_network: 192.168.120.0/24\ndns_server: 8.8.8.8\n" + REQUIRED_YAML + (
                    "antennas:\n  - interface: wlan0\n    disable: true\n"))
    with pytest.raises(SystemExit, match="antennas was renamed customize_antennas"):
        load_config(str(path))
    errors, _ = validate_config_file(str(path))
    assert errors == ["Invalid configuration: Value error, antennas was renamed customize_antennas"]
