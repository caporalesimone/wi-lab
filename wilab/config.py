import logging
import os
import re
from ipaddress import IPv4Address, IPv4Network
from typing import Any, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .devices import Device

logger = logging.getLogger(__name__)


class NetworkEntry(BaseModel):
    """The label of an antenna in config.yaml; the managed devices are in DeviceRegistry."""

    interface: str
    display_name: str
    # Exclude this radio from discovery and allocation.
    disable: bool = False
    # DFS channels (5 GHz 52-144, radar detection) are listed and accepted only when
    # true AND the driver can do the radar check of an access point. Optional; false
    # when not set, also for radios not listed in config.yaml.
    enable_dfs_channels: bool = False

    @property
    def device_id(self) -> str:
        """Stable internal identifier derived from interface name."""
        return self.interface

class RepairBudget(BaseModel):
    """At most `limit` repairs of one kind in any `window_minutes` on one antenna."""

    model_config = ConfigDict(extra="forbid")

    limit: int = Field(..., ge=1, le=100)
    window_minutes: int = Field(..., ge=1, le=1440)


class RepairBudgetOverride(BaseModel):
    """A driver's own values; what is left out comes from the default budget."""

    model_config = ConfigDict(extra="forbid")

    limit: int | None = Field(None, ge=1, le=100)
    window_minutes: int | None = Field(None, ge=1, le=1440)


class DriverWatchdog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ap_restores: RepairBudgetOverride | None = None
    dhcp_restarts: RepairBudgetOverride | None = None


class WatchdogConfig(BaseModel):
    """Repair budgets of the watchdog (`watchdog:` in config.yaml, required; `drivers` optional).

    The budget belongs to the antenna and is a sliding window: a repair older
    than the window no longer counts. The next failure after `limit` repairs in
    the window quarantines the antenna. Chipsets fail differently (mt7921u
    crashes hostapd more than others), so a driver can have its own values,
    keyed by the kernel driver name shown in `GET /antennas/{interface}`.
    """

    model_config = ConfigDict(extra="forbid")

    ap_restores: RepairBudget
    dhcp_restarts: RepairBudget
    drivers: dict[str, DriverWatchdog] = Field(default_factory=dict)

    def budget(self, kind: str, driver: str | None) -> RepairBudget:
        """The budget of *kind* (`ap_restores` or `dhcp_restarts`) for an antenna with *driver*."""
        default: RepairBudget = getattr(self, kind)
        override = getattr(self.drivers.get(driver or ""), kind, None) if driver else None
        if override is None:
            return default
        return RepairBudget(
            limit=override.limit if override.limit is not None else default.limit,
            window_minutes=(
                override.window_minutes if override.window_minutes is not None else default.window_minutes
            ),
        )


class StartLimits(BaseModel):
    """The maximum time that the server waits for hostapd to start an access point, in seconds.

    `dfs_ready_seconds` applies when the channel block has a 5 GHz DFS channel: it
    includes the radar check (about 60 s), thus its minimum is higher.
    """

    model_config = ConfigDict(extra="forbid")

    ready_seconds: int = Field(..., ge=5, le=120)
    dfs_ready_seconds: int = Field(..., ge=65, le=300)


class AccessPointStartConfig(StartLimits):
    """The start limits (`access_point_start:` in config.yaml, required).

    Some drivers need more time to set the beacon (rtw88_8822bu on a USB 2.0 port of
    a virtual machine: about 14 s), thus a kernel driver can have its own limits in
    the optional `drivers`. A driver gives both limits: nothing comes from the default.
    """

    drivers: dict[str, StartLimits] | None = None

    @field_validator("drivers")
    @classmethod
    def _drivers_not_empty(cls, value: dict[str, StartLimits] | None) -> dict[str, StartLimits] | None:
        if value is not None and not value:
            raise ValueError("drivers must list at least one driver, or be left out")
        return value

    def limits(self, driver: str | None) -> StartLimits:
        """The start limits of an antenna with *driver*."""
        override = (self.drivers or {}).get(driver or "") if driver else None
        if override is not None:
            return override
        return StartLimits(ready_seconds=self.ready_seconds, dfs_ready_seconds=self.dfs_ready_seconds)


# How a reservation without `interface` chooses among the free antennas (antenna_selection).
AntennaSelection = Literal["sequential", "round_robin", "least_reserved", "random"]


class AppConfig(BaseModel):
    # Every rule lives here, so `--validate-config` and the service startup give
    # the same verdict (BUG-3). Messages never repeat the configured values.
    # Every setting is required, so whoever writes config.yaml chooses it: only
    # hostapd_debug_dir and the customize_antennas section may be left out (and watchdog.drivers,
    # access_point_start.drivers).
    # protected_commands_password and cors_origins may be null (feature off).
    # Level of the service log (wilab/log.py): DEBUG, INFO, WARNING or ERROR.
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    auth_token: str
    api_port: int = Field(..., ge=1, le=65535)
    # Port of the captive portal pages on each gateway (NET-10). Clients still
    # browse to port 80: a DNAT rule sends them here. Not 80, so Wi-Lab itself
    # can listen on port 80 of every address.
    captive_portal_port: int = Field(..., ge=1, le=65535)
    max_timeout: int
    min_timeout: int
    allow_unlimited_reservation: bool
    dhcp_base_network: str
    upstream_interface: str
    country_code: str
    protected_commands_password: str | None
    # Diagnostics: save the `hostapd -d` output and configuration of every failed
    # hostapd start in this directory (None: off).
    hostapd_debug_dir: str | None = None
    # Required (NET-8): the DNS server handed to Wi-Fi clients. No default: any
    # address chosen here would be wrong on some network.
    dns_server: str
    # Optional display names and settings of the discovered radios (`customize_antennas:`),
    # as read from config.yaml; never changed at runtime (ARCH-4).
    customize_antennas: list[NetworkEntry] = Field(default_factory=list)
    # Required: repair budgets of the watchdog (ap_restores, dhcp_restarts); per
    # kernel driver in the optional `drivers`.
    watchdog: WatchdogConfig
    # Required: how long the server waits for hostapd to start an access point; per
    # kernel driver in the optional `drivers`.
    access_point_start: AccessPointStartConfig
    # Required: how POST /reservations without `interface` chooses an antenna.
    antenna_selection: AntennaSelection
    cors_origins: list[str] | None = Field(
        ...,
        description="CORS allowed origins. If None or empty, CORS is disabled (secure for production). "
                    "For development, add frontend URLs like ['http://localhost:4200', 'http://192.168.1.100:4200']"
    )

    @field_validator('country_code')
    @classmethod
    def validate_country_code(cls, value: str) -> str:
        if value.strip().upper() in {"EU", "ETSI", "FCC"}:
            raise ValueError("Use a country code such as IT or US, not a regulatory region")
        if not re.fullmatch(r"[A-Z]{2}", value):
            raise ValueError("country_code must be two uppercase ASCII letters")
        return value

    @field_validator('log_level', mode='before')
    @classmethod
    def upper_log_level(cls, value: Any) -> Any:
        """`info` is accepted as `INFO`."""
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator('auth_token')
    @classmethod
    def validate_auth_token(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("auth_token must not be empty")
        return value

    @field_validator('dns_server')
    @classmethod
    def validate_dns_server(cls, value: str) -> str:
        try:
            return str(IPv4Address(value))
        except ValueError:
            raise ValueError("dns_server must be a valid IPv4 address") from None

    @model_validator(mode="after")
    def validate_timeouts(self) -> "AppConfig":
        if self.max_timeout <= 0 or self.max_timeout < self.min_timeout:
            raise ValueError("max_timeout must be positive and at least min_timeout")
        if self.captive_portal_port in (self.api_port, 53, 67):
            # The API listens on every address; DNS and DHCP run on the gateway.
            raise ValueError("captive_portal_port must differ from api_port, 53 (DNS) and 67 (DHCP)")
        return self

    @field_validator('protected_commands_password')
    @classmethod
    def disable_blank_protected_password(cls, value: str | None) -> str | None:
        return value if value and value.strip() else None

    @field_validator('min_timeout')
    @classmethod
    def validate_min_timeout(cls, v: int) -> int:
        if v < 10:
            raise ValueError("min_timeout must be at least 10 seconds (hardcoded floor)")
        return v

    @field_validator('upstream_interface')
    @classmethod
    def validate_upstream_interface(cls, v: str) -> str:
        # allow 'auto' or a device name
        if v != 'auto' and not v:
            raise ValueError("upstream_interface must be 'auto' or a non-empty device name")
        return v

    @field_validator('dhcp_base_network')
    @classmethod
    def validate_dhcp_base_network(cls, v: str) -> str:
        # Require valid IPv4 CIDR and /24 prefix for sequential allocation
        try:
            net = IPv4Network(v, strict=False)
        except ValueError as e:
            raise ValueError(f"Invalid dhcp_base_network: {e}") from e
        if net.prefixlen != 24:
            raise ValueError("dhcp_base_network must be a /24 network")
        return str(net)

    @model_validator(mode="before")
    @classmethod
    def refuse_the_old_antennas_key(cls, data: Any) -> Any:
        """`antennas` (4.0) became `customize_antennas` in 4.1.0: no alias, and no silent change.

        Ignored, the old section would lose `disable: true`, and Wi-Lab could take a Wi-Fi
        interface that the host uses.
        """
        if isinstance(data, dict) and "antennas" in data:
            raise ValueError("antennas was renamed customize_antennas")
        return data

    @field_validator('customize_antennas', mode='before')
    @classmethod
    def refuse_old_dfs_keys(cls, value: Any) -> Any:
        """An old DFS key stops the start with its new name: no alias, and no silent change.

        `show_dfs_channels` (4.0) became the optional `enable_dfs_channels` in 4.1.0. Ignored,
        an old `true` would turn DFS off without a message.
        """
        if isinstance(value, list):
            for index, entry in enumerate(value):
                for old in ("show_dfs", "show_dfs_channels"):
                    if isinstance(entry, dict) and old in entry:
                        raise ValueError(
                            f"customize_antennas[{index}].{old} was renamed enable_dfs_channels "
                            "(optional, default false)",
                        )
        return value

    @field_validator('customize_antennas')
    @classmethod
    def validate_network_count(cls, v: list[NetworkEntry], info: ValidationInfo) -> list[NetworkEntry]:
        # Check that dhcp_base_network + len(networks) doesn't overflow third octet
        if 'dhcp_base_network' not in info.data:
            return v

        base_net = IPv4Network(info.data['dhcp_base_network'], strict=False)
        base_third_octet = int(str(base_net.network_address).split('.')[2])

        # Calculate max third octet for last network
        max_third = base_third_octet + len(v) - 1

        if max_third > 255:
            raise ValueError(
                f"Too many networks ({len(v)}) for dhcp_base_network {info.data['dhcp_base_network']}: "
                f"third octet would overflow (max: {max_third})"
            )

        # Check for duplicate interfaces
        interfaces = [n.interface for n in v]
        if len(interfaces) != len(set(interfaces)):
            raise ValueError("Duplicate interface names in customize_antennas")

        return v


def resolve_networks(
    labels: list[NetworkEntry], radios: list[Any], excluded: set[str], *, quiet: bool = False,
) -> list[Device]:
    """Build managed devices from discovered radios, naming them from configured labels.

    Configured interfaces keep their configured order (stable DHCP subnets); other
    radios follow sorted by name. Only one interface per physical radio is managed,
    and a disabled interface excludes its whole radio. `quiet` logs skips at debug
    level for repeated background scans.
    """
    info = logger.debug if quiet else logger.info
    warning = logger.debug if quiet else logger.warning
    disabled = {label.interface for label in labels if label.disable}
    labels = [label for label in labels if not label.disable]
    disabled_phys = {r.phy for r in radios if r.interface in disabled}
    for interface in sorted(disabled):
        info("Skipping %s: disabled in configuration", interface)
    radios = [r for r in radios if r.phy not in disabled_phys]
    names = {label.interface: label.display_name for label in labels}
    enable_dfs_channels = {label.interface: label.enable_dfs_channels for label in labels}
    by_interface = {r.interface: r for r in radios if r.interface not in excluded}
    for r in radios:
        if r.interface in excluded:
            info("Skipping %s: used as upstream interface", r.interface)
    for label in labels:
        if label.interface not in by_interface:
            warning(
                "Configured interface %s (%s) not found or not usable as AP; skipping",
                label.interface, label.display_name,
            )
    ordered = [by_interface[label.interface] for label in labels if label.interface in by_interface]
    ordered += sorted((r for r in by_interface.values() if r.interface not in names),
                      key=lambda r: r.interface)
    networks: list[Device] = []
    used_phys: set[str] = set()
    for r in ordered:
        if r.phy in used_phys:
            info("Skipping %s: %s already managed via another interface", r.interface, r.phy)
            continue
        used_phys.add(r.phy)
        networks.append(Device(
            interface=r.interface,
            display_name=names.get(r.interface, r.interface),
            usb_port=r.usb_port,
            driver=getattr(r, "driver", None),
            enable_dfs_channels=enable_dfs_channels.get(r.interface, False),
        ))
    return networks


def select_new_networks(
    current: list[Device], labels: list[NetworkEntry], radios: list[Any], excluded: set[str],
    *, quiet: bool = False,
) -> list[Device]:
    """Return discovered radios not yet managed, honouring disabled entries and display names."""
    managed = {n.interface for n in current}
    managed_phys = {r.phy for r in radios if r.interface in managed}
    fresh = [r for r in radios if r.interface not in managed and r.phy not in managed_phys]
    return resolve_networks(
        [label for label in labels if label.interface not in managed], fresh, excluded, quiet=quiet,
    )


def config_path(path: str | None = None) -> str:
    return path or os.environ.get('CONFIG_PATH') or os.path.join(os.getcwd(), 'config.yaml')


def _read_raw_config(cfg_path: str, *, quiet: bool = False) -> dict:
    with open(cfg_path, encoding='utf-8') as f:
        raw = yaml.safe_load(f) or {}
    # A config saved with the wrong shape must be a clear error, not an
    # AttributeError/TypeError that kills the discovery thread (WD-9).
    if not isinstance(raw, dict):
        raise TypeError("Configuration must be a YAML mapping")
    if 'antennas' in raw:
        # AppConfig refuses it with its new name; the old section is not read.
        return raw
    if raw.get('customize_antennas') is None:
        raw['customize_antennas'] = []
    if not isinstance(raw['customize_antennas'], list):
        raise TypeError("customize_antennas must be a list")
    for entry in raw['customize_antennas']:
        if not isinstance(entry, dict):
            continue
        if entry.get('disable') and not entry.get('display_name'):
            entry['display_name'] = entry.get('interface')
        if entry.pop('usb_recovery_port', None) is not None and not quiet:
            logger.warning(
                "Ignoring usb_recovery_port for %s: USB ports are detected automatically",
                entry.get('interface'),
            )
    return raw


def scan_new_networks(
    config: AppConfig, current: list[Device], path: str | None = None, *, quiet: bool = False,
) -> list[Device]:
    """Re-read `customize_antennas` from the config file and discover radios not in *current*.

    Only additions are returned; managed devices are never renamed here (discovery
    retires a gone one, WD-5).
    *config* itself is not changed: the labels are read from the file each time.

    Raises:
        ValueError: If the configuration file cannot be read or is invalid.
    """
    from .wifi.discovery import default_route_interfaces, discover_radios

    cfg_path = config_path(path)
    try:
        labels = AppConfig(**_read_raw_config(cfg_path, quiet=quiet)).customize_antennas
    except (OSError, yaml.YAMLError, ValidationError, TypeError) as e:
        # TypeError: the file is not a mapping (an empty file or a YAML list).
        raise ValueError(f"Cannot read configuration {cfg_path}: {e}") from e
    excluded = default_route_interfaces()
    if config.upstream_interface != "auto":
        excluded.add(config.upstream_interface)
    added = select_new_networks(
        current, labels, discover_radios(quiet=quiet), excluded, quiet=quiet,
    )
    base_third = int(str(IPv4Network(config.dhcp_base_network).network_address).split('.')[2])
    room = 256 - base_third - len(current)
    if len(added) > room:
        logger.warning("Only %d new interface(s) fit in dhcp_base_network; ignoring the rest", max(room, 0))
        added = added[:max(room, 0)]
    return added


def load_config(path: str | None = None) -> AppConfig:
    """Load and validate the configuration.

    `customize_antennas` holds the labels only: the discovery service started with the API
    adds the managed devices, and its first scan reports configuration warnings.
    """
    cfg_path = config_path(path)
    try:
        return AppConfig(**_read_raw_config(cfg_path, quiet=True))

    except FileNotFoundError as e:
        raise SystemExit(f"Configuration file not found: {cfg_path}") from e
    except ValidationError as e:
        # Provide descriptive errors with field paths
        msgs = [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()]
        raise SystemExit("Configuration validation failed:\n" + "\n".join(msgs)) from e
    except yaml.YAMLError as e:
        raise SystemExit(f"Configuration file {cfg_path} is not valid YAML: {e}") from e
    except OSError as e:
        raise SystemExit(f"Configuration file {cfg_path} cannot be read: {e}") from e
    except (ValueError, TypeError) as e:
        raise SystemExit(f"Configuration error: {e}") from e

