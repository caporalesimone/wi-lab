import re
from enum import Enum
from typing import Literal, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    PrivateAttr,
    SerializerFunctionWrapHandler,
    ValidationError,
    field_validator,
    model_serializer,
    model_validator,
)

from .wifi.channels import FieldError, channel_layouts, is_valid_channel_for_band

# ASCII control characters (incl. CR/LF): never allowed in values written to hostapd.conf.
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


class NetworkCreateRequest(BaseModel):
    ssid: str = Field(description="Wi-Fi network name (SSID): 1 to 32 bytes in UTF-8, no control characters")
    channel: int
    password: str | None = Field(
        None,
        description="Required unless encryption is open: 8 to 63 bytes in UTF-8, no control characters",
    )
    encryption: str = Field(
        pattern=r"^(open|wpa1|wpa2|wpa3|wpa2-wpa3)$",
        description=(
            "`open`: no encryption. "
            "`wpa2`: WPA2-Personal (PSK, CCMP). "
            "`wpa3`: WPA3-Personal (SAE, PMF required). "
            "`wpa2-wpa3`: mixed mode; WPA3 clients use SAE with PMF, WPA2 clients use PSK. "
            "`wpa1`: legacy WPA (PSK, TKIP), only to test legacy clients: insecure, no 802.11n "
            "(802.11a/g, at most 54 Mbit/s, 20 MHz), some recent clients warn or refuse to "
            "connect, and only on antennas that support it (`encryptions` in "
            "`GET /antennas/{interface}/capabilities`). "
            "`wpa` is no longer accepted (422): it created WPA2, use `wpa2`."
        ),
    )
    band: str = Field(pattern=r"^(2\.4ghz|5ghz)$")
    hidden: bool = False
    internet_enabled: bool = False
    captive_portal: bool = Field(
        False,
        description="Required. False: no captive portal. When true, new clients "
        "are put behind a simulated captive portal: DNS and HTTP are redirected to a portal page "
        "on the gateway and other traffic is blocked until the client presses its sign-in button. "
        "Only that client is released.",
    )
    tx_power_level: int = Field(..., ge=1, le=4, description="TX power level (1=low, 4=max)")
    channel_width: Literal[20, 40, 80] = Field(
        20,
        description=(
            "Optional channel width in MHz, default 20. 80 only on 5 GHz and with "
            "`wifi_generation` 5 or 6. On 5 GHz a wide channel uses a fixed block "
            "(40: 36+40, 44+48, ...; 80: 36-48, 52-64, 100-112, 116-128, 132-144, 149-161, "
            "165-177); every channel of the block must be available, DFS ones included. "
            "On 2.4 GHz 40 MHz is accepted, but hostapd falls back to 20 MHz when it sees "
            "neighbouring networks (20/40 coexistence): check `radio.channel_width.reported` in "
            "`GET /access-point/{reservation_id}`. Only widths listed for the generation and the channel in "
            "`GET /antennas/{interface}/capabilities` are accepted."
        ),
    )
    wifi_generation: Literal[4, 5, 6] = Field(
        4,
        description=(
            "Optional Wi-Fi generation, default 4: 4 = Wi-Fi 4 (802.11n), 5 = Wi-Fi 5 "
            "(802.11ac, 5 GHz only), 6 = Wi-Fi 6 (802.11ax). Only generations listed for the band in "
            "`GET /antennas/{interface}/capabilities` are accepted."
        ),
    )
    enable_ht_vht_capab: bool = Field(
        True,
        description=(
            "Optional, default true. Keep the default, unless you test clients without these "
            "features. true: the access point announces the optional 802.11n and 802.11ac "
            "features the antenna supports, read from `iw phy` (hostapd `ht_capab` and `vht_capab`): "
            "short guard interval (shorter pause between symbols, about +10% throughput), LDPC "
            "(stronger error correction, steadier link with a weak signal), STBC (the same data from "
            "two antennas, helps at distance), larger aggregated frames (A-MSDU, MPDU, A-MPDU: less "
            "overhead) and beamformee support. A client uses only what both sides announce, so these "
            "make Wi-Fi 4 and Wi-Fi 5 links faster and more robust; Wi-Fi 6 features are always "
            "announced. false: the access point announces none of them, only the channel width (the "
            "behavior before 4.0.0): a minimal access point, to test how clients behave without them. "
            "No effect with `wpa1`, which runs without 802.11n."
        ),
    )
    # Required in the create body (RadioSettings); the default serves internal callers only.
    enable_generation_fallback: bool = Field(
        True,
        description=(
            "Required. true: clients of an older generation can also connect (a Wi-Fi 6 access point also "
            "accepts Wi-Fi 5 and Wi-Fi 4 clients). false: only clients of `wifi_generation` or newer are "
            "accepted (hostapd `require_ht`, `require_vht` or `require_he`); the others are refused at "
            "association. `wpa1` accepts only true, because it runs without 802.11n."
        ),
    )

    # Swagger/OpenAPI example
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "ssid": "TestNetwork",
                    "channel": 5,
                    "password": "testpass123",
                    "encryption": "wpa2",
                    "band": "2.4ghz",
                    "tx_power_level": 4,
                    "hidden": False,
                    "internet_enabled": True,
                    "captive_portal": False,
                    "channel_width": 20,
                    "wifi_generation": 4,
                    "enable_generation_fallback": True,
                }
            ]
        }
    )

    @field_validator("encryption", mode="before")
    @classmethod
    def reject_wpa(cls, v: object) -> object:
        """`wpa` used to create WPA2 silently (HAP-10): refuse it with the way out."""
        if v == "wpa":
            raise ValueError(
                "'wpa' is no longer accepted: use 'wpa2' (what 'wpa' used to create) "
                "or 'wpa1' for legacy WPA/TKIP"
            )
        return v

    @field_validator("ssid")
    @classmethod
    def validate_ssid(cls, v: str) -> str:
        """SSID: 1 to 32 bytes in UTF-8, no control characters (they would reach hostapd.conf)."""
        if _CONTROL_CHARS.search(v):
            raise ValueError("ssid must not contain control characters")
        if not 1 <= len(v.encode("utf-8")) <= 32:
            raise ValueError("ssid must be 1 to 32 bytes long in UTF-8")
        return v

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "NetworkCreateRequest":
        """Rules that compare fields.

        A field validator only sees the fields declared before it, so checks that
        involve ``band`` or ``encryption`` (declared after ``channel``/``password``)
        must run here, once every field has been parsed.
        """
        if not is_valid_channel_for_band(self.channel, self.band):
            raise FieldError("channel", f"Channel {self.channel} is not a valid WiFi channel for band {self.band}")
        if self.password is not None and _CONTROL_CHARS.search(self.password):
            raise FieldError("password", "password must not contain control characters")
        self._validate_mode()
        if self.encryption == "open":
            return self
        if self.password is None:
            raise FieldError("password", f"Password required for {self.encryption} encryption")
        length = len(self.password.encode("utf-8"))
        if not 8 <= length <= 63:
            raise FieldError(
                "password", f"{self.encryption} requires a password of 8 to 63 bytes (got {length})"
            )
        return self

    def _validate_mode(self) -> None:
        """Channel width and Wi-Fi generation rules that need no hardware (HAP-11)."""
        if self.encryption == "wpa1" and (self.channel_width != 20 or self.wifi_generation != 4):
            raise FieldError(
                "encryption", "wpa1 (TKIP) cannot use 802.11n or newer: use channel_width 20 and wifi_generation 4"
            )
        if self.encryption == "wpa1" and not self.enable_generation_fallback:
            raise FieldError(
                "enable_generation_fallback",
                "wpa1 (TKIP) runs without 802.11n: enable_generation_fallback false would refuse every client",
            )
        if self.band == "2.4ghz" and self.wifi_generation == 5:
            raise FieldError("wifi_generation", "wifi_generation 5 (802.11ac) is only available on 5ghz")
        if self.channel_width == 80 and self.wifi_generation == 4:
            raise FieldError("channel_width", "channel_width 80 needs wifi_generation 5 or 6")
        channel_layouts(self.band, self.channel, self.channel_width)


class ClientInfo(BaseModel):
    mac: str
    ip: str
    captive_authorized: bool | None = Field(
        None, description="Present only with a captive portal: true once the client has signed in",
    )

    @model_serializer(mode="wrap")
    # No return annotation: pydantic would use it as the JSON schema of the model.
    def _omit_without_portal(self, handler: SerializerFunctionWrapHandler):  # noqa: ANN202
        data = handler(self)
        if isinstance(data, dict) and data.get("captive_authorized") is None:
            data.pop("captive_authorized", None)
        return data


class NetworkTxPower(BaseModel):
    requested_level: int = Field(..., ge=1, le=4, description="Requested TX power level 1-4")
    reported_level: int | None = Field(None, ge=1, le=4, description="TX power level derived from reported_dbm")
    reported_dbm: float | None = Field(None, description="TX power currently reported by interface in dBm")

class NetworkStatus(BaseModel):
    interface: str
    active: bool
    runtime_state: str | None = Field(
        None, description=(
            "Watchdog state: restoring_ap, restoring_dhcp, dhcp_failed, or restore_failed "
            "(AP restart failed; the watchdog retries with backoff while the reservation is valid); "
            "stop_failed: a stop did not complete (503 / 1012), repeat DELETE /access-point/{reservation_id}. "
            "starting: a create is running, poll GET /access-point/{reservation_id}. start_failed: the create "
            "failed for a non-radio reason, see `error`."
        ),
    )
    ssid: str | None = None
    channel: int | None = None
    password: str | None = None
    encryption: str | None = None
    band: str | None = None
    hidden: bool | None = None
    channel_width: Literal[20, 40, 80] | None = Field(None, description="Requested channel width in MHz")
    reported_channel_width: int | None = Field(
        None, description=(
            "Channel width in MHz the radio reports now (`iw dev <if> info`); lower than "
            "`channel_width` when hostapd fell back to a narrower channel (2.4 GHz 20/40 coexistence)"
        ),
    )
    wifi_generation: Literal[4, 5, 6] | None = Field(
        None, description="Requested Wi-Fi generation: 4 (802.11n), 5 (802.11ac), 6 (802.11ax)",
    )
    enable_generation_fallback: bool | None = Field(
        None, description="False: only clients of `wifi_generation` or newer are accepted",
    )
    enable_ht_vht_capab: bool | None = Field(
        None, description="True: the optional 802.11n/ac features of the antenna are announced",
    )
    subnet: str | None = None
    internet_enabled: bool = False
    captive_portal: bool = Field(False, description="True if clients are held behind the captive portal until they sign in")
    captive_portal_url: str | None = Field(
        None, description="Portal page URL, reachable from the AP clients; null without a portal",
    )
    tx_power_level: int | None = Field(None, description="Internal requested TX power level 1-4", exclude=True)
    tx_power: NetworkTxPower | None = Field(None, description="Requested and reported TX power details")
    expires_at: str | None = Field(
        None, description="Expiration timestamp in UTC (RFC 3339 with a Z suffix), null if unlimited",
        json_schema_extra={"format": "date-time", "examples": ["2026-11-19T23:00:00Z"]},
    )
    expires_in: int | None = Field(None, description="Seconds until the reservation expires and the access point stops; null without expiry")
    dhcp: dict | None = Field(None, description="DHCP server configuration details")
    clients_connected: int | None = Field(None, description="Number of clients currently connected")
    clients: list[ClientInfo] | None = Field(None, description="List of connected clients")

# --- Network API models (API-8, first step of ARCH-3) ---
#
# The create body and the GET /access-point/{reservation_id} response are grouped in sections:
# radio, wifi (with security), internet, captive_portal, plus ip and reservation
# in the response. Inside Wi-Lab the flat NetworkCreateRequest and NetworkStatus
# stay the working models: the body is converted to the first, which runs every
# cross-field check, and the response is built from the second.

def _doc(name: str) -> str | None:
    """The description of a NetworkCreateRequest field, so both models document it the same way."""
    return NetworkCreateRequest.model_fields[name].description


_ENCRYPTIONS: list[JsonValue] = ["open", "wpa1", "wpa2", "wpa3", "wpa2-wpa3"]
_BANDS: list[JsonValue] = ["2.4ghz", "5ghz"]

# Every operation in progress on an access point (`state` other than `active` and `reserved`): a start (create job), a repair
# (watchdog) or a stop that did not complete (manager).
RuntimeState = Literal[
    "starting", "start_failed", "restoring_ap", "restoring_dhcp", "dhcp_failed", "restore_failed", "stop_failed",
]
# Every value of `state` of an access point in `GET /access-point/{reservation_id}`: the
# RuntimeState values, `active` (the access point runs, nothing in progress) and `reserved`
# (no access point, nothing in progress). The same names as `state` of an antenna.
AccessPointState = Literal[
    "starting", "start_failed", "restoring_ap", "restoring_dhcp", "dhcp_failed", "restore_failed", "stop_failed",
    "active", "reserved",
]


def access_point_state(runtime_state: str | None, active: bool) -> str:
    """`state` of the access point: the operation in progress, else `active` or `reserved`."""
    return runtime_state or ("active" if active else "reserved")


# Every value of `state` of an antenna in `GET /antennas`, in the order of precedence: the
# first that applies is the state. The access point states have the names of RuntimeState.
AntennaStatus = Literal[
    "unavailable", "recovering", "cleaning_up", "stop_failed",
    "starting", "start_failed", "restoring_ap", "restoring_dhcp", "dhcp_failed", "restore_failed",
    "active", "reserved", "free",
]
# Where each flat field lives in the body, for validation messages.
_BODY_PATHS = {
    "band": "radio.band", "channel": "radio.channel", "channel_width": "radio.channel_width",
    "wifi_generation": "radio.wifi_generation", "tx_power_level": "radio.tx_power_level",
    "enable_generation_fallback": "radio.enable_generation_fallback",
    "enable_ht_vht_capab": "radio.enable_ht_vht_capab",
    "ssid": "wifi.ssid", "hidden": "wifi.hidden", "encryption": "wifi.security.encryption",
    "password": "wifi.security.password", "internet_enabled": "internet.enabled",
    "captive_portal": "captive_portal.enabled",
}


def body_error(field: str | None, message: str) -> str:
    """`message` prefixed with the path of the flat `field` in the create body."""
    path = _BODY_PATHS.get(field) if field else None
    return f"{path}: {message}" if path else message


class RadioSettings(BaseModel):
    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    band: str = Field(
        pattern=r"^(2\.4ghz|5ghz)$", description="`2.4ghz` or `5ghz`", json_schema_extra={"enum": _BANDS},
    )
    channel: int = Field(description="Primary channel; must be valid for `band` and enabled on the antenna")
    channel_width: Literal[20, 40, 80] = Field(20, description=_doc("channel_width"))
    wifi_generation: Literal[4, 5, 6] = Field(4, description=_doc("wifi_generation"))
    enable_generation_fallback: bool = Field(description=_doc("enable_generation_fallback"))
    enable_ht_vht_capab: bool = Field(True, description=_doc("enable_ht_vht_capab"))
    tx_power_level: int = Field(..., ge=1, le=4, description=(
        "TX power level, 1 (low) to 4 (maximum), applied one time after the start. **Not stable:** "
        "the MT7921U ignores it in AP mode. Send 4."
    ))


class SecuritySettings(BaseModel):
    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    # Checked by NetworkCreateRequest, which explains a refused `wpa`.
    encryption: str = Field(description=_doc("encryption"), json_schema_extra={"enum": _ENCRYPTIONS})
    password: str | None = Field(None, description=_doc("password"))


class WifiSettings(BaseModel):
    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    ssid: str = Field(description=_doc("ssid"))
    hidden: bool = Field(False, description="Hide the SSID from scans; clients must know it")
    security: SecuritySettings


class InternetSettings(BaseModel):
    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool = Field(description="Required. True: NAT to the upstream network. False: no Internet access")


class CaptivePortalSettings(BaseModel):
    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    enabled: bool = Field(description=_doc("captive_portal"))


class NetworkCreateBody(BaseModel):
    """Body of `POST /access-point/{reservation_id}`. Every section is required."""

    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    model_config = ConfigDict(extra="forbid", strict=True)

    radio: RadioSettings
    wifi: WifiSettings
    internet: InternetSettings
    captive_portal: CaptivePortalSettings
    _request: NetworkCreateRequest | None = PrivateAttr(None)

    @model_validator(mode="after")
    def _check(self) -> "NetworkCreateBody":
        try:
            self._request = NetworkCreateRequest(
                **self.radio.model_dump(), ssid=self.wifi.ssid, hidden=self.wifi.hidden,
                **self.wifi.security.model_dump(), internet_enabled=self.internet.enabled,
                captive_portal=self.captive_portal.enabled,
            )
        except ValidationError as exc:
            error = exc.errors()[0]
            message = error["msg"].removeprefix("Value error, ")
            # A rule that compares fields names the field it refuses (FieldError).
            cause = (error.get("ctx") or {}).get("error")
            field = cause.field if isinstance(cause, FieldError) else (
                str(error["loc"][0]) if error["loc"] else None)
            raise ValueError(body_error(field, message)) from None
        return self

    def to_request(self) -> NetworkCreateRequest:
        """The flat settings the network manager works with."""
        assert self._request is not None
        return self._request


class ChannelWidthInfo(BaseModel):
    requested: int = Field(description="Channel width in MHz asked in the create")
    reported: int | None = Field(
        None, description="Width the radio reports now (`iw dev <if> info`); lower than `requested` "
        "when hostapd fell back to a narrower channel (2.4 GHz 20/40 coexistence)",
    )


class RadioInfo(BaseModel):
    band: str = Field(json_schema_extra={"enum": _BANDS})
    channel: int = Field(description=(
        "Primary channel. After a radar event on a DFS channel it is the channel the access point moved to"
    ))
    channel_width: ChannelWidthInfo
    wifi_generation: int = Field(description="4 (802.11n), 5 (802.11ac), 6 (802.11ax)")
    enable_generation_fallback: bool = Field(
        True, description="False: clients older than `wifi_generation` are refused",
    )
    enable_ht_vht_capab: bool = Field(
        True, description="True: the optional 802.11n/ac features of the antenna are announced "
        "(short guard interval, LDPC, STBC, larger frames, beamformee); see the create body",
    )
    tx_power: NetworkTxPower | None = Field(None, description="Requested and reported TX power")


class SecurityInfo(BaseModel):
    encryption: str = Field(json_schema_extra={"enum": _ENCRYPTIONS})
    password: str | None = Field(None, description="Wi-Fi password; null for `open`")


class WifiInfo(BaseModel):
    ssid: str
    hidden: bool
    security: SecurityInfo


class DhcpRange(BaseModel):
    start: str
    end: str


class IpInfo(BaseModel):
    subnet: str = Field(description="AP subnet, for example 192.168.120.0/24")
    gateway: str | None = Field(None, description="Wi-Lab's address on the AP, also the clients' router")
    dhcp_range: DhcpRange | None = Field(None, description="Addresses handed out to clients")
    dns_server: str | None = Field(None, description="DNS server announced to clients by DHCP")


class InternetInfo(BaseModel):
    enabled: bool


class CaptivePortalInfo(BaseModel):
    enabled: bool
    url: str | None = Field(None, description="Portal page, reachable from the AP clients; null without a portal")


class ReservationInfo(BaseModel):
    expires_at: str | None = Field(
        None, description="Expiration timestamp in UTC (RFC 3339 with a Z suffix), null if unlimited",
        json_schema_extra={"format": "date-time", "examples": ["2026-11-19T23:00:00Z"]},
    )
    expires_in: int | None = Field(None, description="Seconds until the reservation, and the access point, end")


class AntennaReservationInfo(ReservationInfo):
    """The reservation of an antenna in `GET /antennas`: also its ID and who made it."""
    reservation_id: str = Field(description=(
        "ID of the reservation. Every API client with the token can read it and use it to read, "
        "change or stop the access point of the reservation"
    ))
    api_client_ip: str | None = Field(
        None, description="IP address of the API client that made the reservation, as the server saw it "
        "(a proxy shows its own address); null if not known",
        json_schema_extra={"examples": ["192.168.10.100"]},
    )


class RestartsInfo(BaseModel):
    """Watchdog repairs over the whole reservation; the counters never decrease."""

    ap: int = Field(0, description=(
        "Restarts of the whole AP: the clients were disconnected, QoS profiles and captive "
        "portal sign-ins were lost. Compare before and after a test."
    ))
    dhcp: int = Field(0, description="Restarts of DHCP only; the AP stayed up")
    last_at: str | None = Field(
        None, description="UTC time of the last restart (RFC 3339, Z suffix); null if none",
        json_schema_extra={"format": "date-time", "examples": ["2026-11-25T22:40:12Z"]},
    )
    last_reason: str | None = Field(None, description=(
        "Why: `hostapd_not_running`, `hostapd_not_enabled`, `dnsmasq_not_running`, "
        "`dhcp_failed` (DHCP could not be repaired alone) or `network_check_failed` "
        "(gateway, rule or captive portal check); null if none"
    ))


class StartError(BaseModel):
    """Why the last create failed (`state: start_failed`). The same fields as the error envelope."""

    code: int = Field(description="Error code: always 1013 (`startup_failed`)")
    reason: str = Field(description="Stable reason: always `startup_failed`")
    message: str = Field(description="What failed, for display. Do not parse it")
    stage: str | None = Field(None, description=(
        "What failed: subnet, interface, hostapd, gateway, dhcp, captive_portal, nat, "
        "internet_block, isolation or host_guard; null after an unexpected error"
    ))


class NetworkResponse(BaseModel):
    """`GET /access-point/{reservation_id}`. Sections are null while the network is not running."""

    interface: str
    active: bool
    state: AccessPointState = Field(description=(
        "The state of the access point now. Always present. "
        "`active`: the access point runs, nothing in progress. "
        "`reserved`: no access point, nothing in progress; send a create. "
        "`starting`: a create runs, poll this endpoint. "
        "`start_failed`: the create failed for a non-radio reason, see `error`. "
        "`restoring_ap`, `restoring_dhcp`, `dhcp_failed`: the watchdog repairs the access point, wait. "
        "`restore_failed`: the restart failed and the watchdog tries again with a backoff. "
        "`stop_failed`: a stop did not complete (`503 / 1012`), repeat `DELETE /access-point/{reservation_id}`. "
        "The same names as `state` of the antenna in `GET /antennas`"
    ))
    reservation: ReservationInfo
    restarts: RestartsInfo = Field(default_factory=RestartsInfo)
    error: StartError | None = Field(None, description=(
        "Why the last create failed. Always present: an object only with `state: start_failed`, "
        "else null. The create answers `202` and the start runs in the background, so a failure "
        "of the start cannot be the HTTP answer of the create: it is here. The reservation is "
        "still valid: show the error and do not retry automatically. A new create starts again; "
        "`DELETE /access-point/{reservation_id}` clears the error"
    ))
    radio: RadioInfo | None = None
    wifi: WifiInfo | None = None
    ip: IpInfo | None = None
    internet: InternetInfo | None = None
    captive_portal: CaptivePortalInfo | None = None
    clients: list[ClientInfo] | None = Field(None, description="Connected clients")

    @classmethod
    def from_status(cls, st: NetworkStatus, *, dns_server: str | None = None) -> "NetworkResponse":
        reservation = ReservationInfo(expires_at=st.expires_at, expires_in=st.expires_in)
        # Pydantic refuses a value outside AccessPointState.
        state = cast(AccessPointState, access_point_state(st.runtime_state, st.active))
        configured = st.ssid is not None and st.band is not None and st.channel is not None
        if not (st.active and configured):
            return cls(
                interface=st.interface, active=st.active, state=state,
                reservation=reservation,
            )
        assert st.ssid is not None and st.band is not None and st.channel is not None
        dhcp = st.dhcp or {}
        start, _, end = str(dhcp.get("dhcp_range") or "").partition(",")
        return cls(
            interface=st.interface,
            active=st.active,
            state=state,
            reservation=reservation,
            radio=RadioInfo(
                band=st.band,
                channel=st.channel,
                channel_width=ChannelWidthInfo(
                    requested=st.channel_width or 20, reported=st.reported_channel_width,
                ),
                wifi_generation=st.wifi_generation or 4,
                enable_generation_fallback=st.enable_generation_fallback is not False,
                enable_ht_vht_capab=st.enable_ht_vht_capab is not False,
                tx_power=st.tx_power,
            ),
            wifi=WifiInfo(
                ssid=st.ssid, hidden=bool(st.hidden),
                security=SecurityInfo(encryption=st.encryption or "open", password=st.password),
            ),
            ip=IpInfo(
                subnet=st.subnet or dhcp.get("subnet", ""),
                gateway=dhcp.get("gateway"),
                dhcp_range=DhcpRange(start=start, end=end) if start and end else None,
                dns_server=dns_server,
            ),
            internet=InternetInfo(enabled=st.internet_enabled),
            captive_portal=CaptivePortalInfo(enabled=st.captive_portal, url=st.captive_portal_url),
            clients=st.clients if st.clients is not None else [],
        )



# --- QoS Models ---

_QOS_SPEED_MIN = 1
_QOS_SPEED_MAX = 1_000_000
_QOS_QUALITY_MIN = 0
_QOS_QUALITY_MAX = 100


class DelayDistribution(str, Enum):
    """Supported netem delay distribution profiles."""
    normal = "normal"
    pareto = "pareto"
    paretonormal = "paretonormal"


class QosQualityAdvanced(BaseModel):
    """Advanced netem parameters for fine-grained link quality control.

    When provided, these values override the formula-derived parameters
    from the simple quality score.
    """

    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    # RV-10: strict as each body: `"20"` or `true` is not a number.
    model_config = ConfigDict(extra="forbid", strict=True)

    packet_loss_percent: float | None = Field(
        None, ge=0, le=100, description="Packet loss percentage (0-100)"
    )
    delay_ms: int | None = Field(
        None, ge=0, le=5000, description="Base delay in milliseconds (0-5000)"
    )
    jitter_ms: int | None = Field(
        None, ge=0, le=1000, description="Delay jitter in milliseconds (0-1000)"
    )
    corruption_percent: float | None = Field(
        None, ge=0, le=5, description="Bit corruption percentage (0-5)"
    )
    # Not strict: JSON gives the value as a string; the enum still refuses an unknown name.
    delay_distribution: DelayDistribution = Field(
        DelayDistribution.normal, description="Delay distribution profile", strict=False,
    )


class NetemParams(BaseModel):
    """Resolved netem parameters (returned in QoS status responses)."""

    packet_loss_percent: float = 0
    delay_ms: int = 0
    jitter_ms: int = 0
    corruption_percent: float = 0
    delay_distribution: str = "normal"


# --- QoS Profile Models ---


class QosProfileMode(str, Enum):
    """Playback mode for profile step execution."""
    loop = "loop"
    bounce = "bounce"
    once = "once"
    once_hold_last = "once-hold-last"


class QosProfileStep(BaseModel):
    """A single step within a QoS profile."""

    duration_sec: int = Field(..., ge=1, description="Duration of this step in seconds")
    quality: int | None = Field(None, ge=_QOS_QUALITY_MIN, le=_QOS_QUALITY_MAX, description="Quality score 0-100")
    dl_speed_kbit: int | None = Field(None, ge=_QOS_SPEED_MIN, le=_QOS_SPEED_MAX, description="Download speed cap in kbit/s")
    ul_speed_kbit: int | None = Field(None, ge=_QOS_SPEED_MIN, le=_QOS_SPEED_MAX, description="Upload speed cap in kbit/s")
    advanced: QosQualityAdvanced | None = Field(None, description="Advanced netem override (mutually exclusive with quality)")

    @model_validator(mode="after")
    def _check_step_constraints(self) -> "QosProfileStep":
        if self.quality is not None and self.advanced is not None:
            raise ValueError("'quality' and 'advanced' are mutually exclusive within a step")
        if self.quality is None and self.advanced is None and self.dl_speed_kbit is None and self.ul_speed_kbit is None:
            raise ValueError("At least one of 'quality', 'advanced', 'dl_speed_kbit', 'ul_speed_kbit' must be set")
        return self


class QosProfile(BaseModel):
    """A named QoS profile with an ordered list of steps."""

    id: str = Field(..., min_length=1, description="Unique profile identifier")
    description: str = Field("", description="Human-readable description of the profile scenario")
    source_file: str = Field("", description="JSON filename this profile was loaded from")
    mode: QosProfileMode = Field(..., description="Playback mode")
    steps: list[QosProfileStep] = Field(..., min_length=1, description="Ordered list of steps")


class Message(BaseModel):
    """Answer of an operation that returns no data."""

    detail: str = Field(description="A sentence for display. Do not parse it: the text can change between versions.")


class ReleaseAllResponse(Message):
    released: int = Field(description="Number of reservations released")


class QosProfileStartRequest(BaseModel):
    """Request body for POST /reservations/{reservation_id}/qos/profile.

    Either ``profile_id`` or at least one inline QoS parameter must be set, but not both.
    """

    # API-10: an unknown field (a typo such as `captive-portal`) is a 422, not ignored.
    # RV-10: strict as each body: `"1000"` or `true` is not a number.
    model_config = ConfigDict(extra="forbid", strict=True)

    profile_id: str | None = Field(None, description="Profile from the catalogue")
    download_speed_kbit: int | None = Field(None, ge=_QOS_SPEED_MIN, le=_QOS_SPEED_MAX, description="Download speed cap in kbit/s")
    upload_speed_kbit: int | None = Field(None, ge=_QOS_SPEED_MIN, le=_QOS_SPEED_MAX, description="Upload speed cap in kbit/s")
    download_quality: int | None = Field(None, ge=_QOS_QUALITY_MIN, le=_QOS_QUALITY_MAX, description="Download quality 0-100")
    upload_quality: int | None = Field(None, ge=_QOS_QUALITY_MIN, le=_QOS_QUALITY_MAX, description="Upload quality 0-100")
    advanced: QosQualityAdvanced | None = Field(None, description="Advanced netem override for both directions")

    @model_validator(mode="after")
    def _check_xor(self) -> "QosProfileStartRequest":
        has_profile = self.profile_id is not None
        has_inline = any([
            self.download_speed_kbit is not None,
            self.upload_speed_kbit is not None,
            self.download_quality is not None,
            self.upload_quality is not None,
            self.advanced is not None,
        ])
        if has_profile and has_inline:
            raise ValueError("Cannot specify both 'profile_id' and inline QoS parameters")
        if not has_profile and not has_inline:
            raise ValueError("Must specify either 'profile_id' or at least one QoS parameter")
        # One quality applies to both directions (NET-11): refuse what cannot be applied.
        if (
            self.download_quality is not None and self.upload_quality is not None
            and self.download_quality != self.upload_quality
        ):
            raise ValueError(
                "download_quality and upload_quality must be equal: one quality applies to both directions",
            )
        if self.advanced is not None and (self.download_quality is not None or self.upload_quality is not None):
            raise ValueError("'advanced' cannot be combined with download_quality or upload_quality")
        return self


class QosProfileStepState(BaseModel):
    """Current step progress within an active profile."""

    index: int = Field(..., description="Current step index (0-based)")
    elapsed_sec: int = Field(..., description="Seconds elapsed in the current step")
    duration_sec: int = Field(..., description="Total duration of the current step")


class QosProfileState(BaseModel):
    """Response model for profile status endpoints."""

    interface: str
    active: bool = Field(description="True if a profile is currently running")
    profile_id: str | None = Field(None, description="Active profile ID")
    description: str | None = Field(None, description="Active profile description")
    source_file: str | None = Field(None, description="JSON file this profile was loaded from")
    mode: QosProfileMode | None = Field(None, description="Playback mode")
    steps: int | None = Field(None, description="Total number of steps in the profile")
    current_step: QosProfileStepState | None = Field(None, description="Current step info")
    total_elapsed_sec: int | None = Field(None, description="Total seconds since profile started")
