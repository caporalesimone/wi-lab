"""Sectioned network API (API-8, ARCH-3): create body, GET /access-point/{reservation_id} response, Swagger groups."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from wilab.api import create_app
from wilab.models import (
    NetworkCreateBody,
    NetworkResponse,
    NetworkStatus,
    NetworkTxPower,
)

CREATE = "/api/v2/access-point/{reservation_id}"


@pytest.fixture
def spec():
    # Function scope: a module-scoped fixture runs before the autouse fixtures that
    # select the test configuration, and would load the host's own config.yaml.
    return TestClient(create_app()).get("/openapi.json").json()


def _body(**sections):
    body = {
        "radio": {"band": "2.4ghz", "channel": 6, "enable_generation_fallback": True, "tx_power_level": 4},
        "wifi": {"ssid": "net", "security": {"encryption": "wpa2", "password": "testpass123"}},
        "internet": {"enabled": True},
        "captive_portal": {"enabled": False},
    }
    body.update(sections)
    return body


class TestCreateBody:
    def test_optional_radio_and_wifi_fields_get_their_defaults(self):
        req = NetworkCreateBody(**_body()).to_request()
        assert (req.channel_width, req.wifi_generation, req.hidden) == (20, 4, False)
        assert req.internet_enabled is True and req.captive_portal is False

    @pytest.mark.parametrize("section", ["internet", "captive_portal"])
    def test_internet_and_captive_portal_are_required_and_explicit(self, section):
        """RV-02: no default and no null for the two sections and for their `enabled`."""
        app = create_app()

        @app.post("/probe")
        def probe(body: NetworkCreateBody) -> None:
            return None

        client = TestClient(app)
        missing = _body()
        del missing[section]
        for body, message in (
            (missing, f"{section}: Field required"),
            (_body(**{section: None}), f"{section}: Input should be a valid dictionary"),
            (_body(**{section: {}}), f"{section}.enabled: Field required"),
            (_body(**{section: {"enabled": None}}), f"{section}.enabled: Input should be a valid boolean"),
        ):
            answer = client.post("/probe", json=body)
            assert answer.status_code == 422, body
            assert answer.json()["detail"]["message"].startswith(message), answer.json()
        for value in (True, False):
            req = NetworkCreateBody(**_body(**{section: {"enabled": value}})).to_request()
            assert (req.internet_enabled if section == "internet" else req.captive_portal) is value

    def test_sections_map_to_the_settings(self):
        req = NetworkCreateBody(**_body(
            radio={"band": "5ghz", "channel": 36, "channel_width": 80, "wifi_generation": 6,
                   "enable_generation_fallback": False, "tx_power_level": 2},
            internet={"enabled": False}, captive_portal={"enabled": True},
        )).to_request()
        assert (req.band, req.channel, req.channel_width, req.wifi_generation) == ("5ghz", 36, 80, 6)
        assert (req.internet_enabled, req.captive_portal, req.tx_power_level) == (False, True, 2)
        assert req.enable_generation_fallback is False

    def test_errors_name_the_field_in_the_body(self):
        with pytest.raises(ValidationError, match=r"wifi.security.encryption: 'wpa' is no longer accepted"):
            NetworkCreateBody(**_body(wifi={"ssid": "n", "security": {"encryption": "wpa", "password": "testpass123"}}))
        with pytest.raises(ValidationError, match=r"wifi.security.password: .*8 to 63 bytes|requires a password"):
            NetworkCreateBody(**_body(wifi={"ssid": "n", "security": {"encryption": "wpa2", "password": "short"}}))

    @pytest.mark.parametrize(("radio", "security", "message"), [
        ({}, {"password": "short"}, "wifi.security.password: wpa2 requires a password of 8 to 63 bytes (got 5)"),
        ({}, {"password": None}, "wifi.security.password: Password required for wpa2 encryption"),
        ({"channel": 6}, {}, "radio.channel: Channel 6 is not a valid WiFi channel for band 5ghz"),
        ({"channel_width": 80}, {}, "radio.channel_width: channel_width 80 needs wifi_generation 5 or 6"),
        ({"band": "2.4ghz", "channel": 6, "wifi_generation": 5}, {},
         "radio.wifi_generation: wifi_generation 5 (802.11ac) is only available on 5ghz"),
        ({"channel_width": 40}, {"encryption": "wpa1"}, "wifi.security.encryption: wpa1 (TKIP) cannot use"),
    ])
    def test_rules_between_fields_name_the_refused_field(self, radio, security, message):
        body = _body()
        body["radio"].update({"band": "5ghz", "channel": 36, **radio})
        body["wifi"]["security"].update(security)
        with pytest.raises(ValidationError) as exc:
            NetworkCreateBody(**body)
        assert exc.value.errors()[0]["msg"].removeprefix("Value error, ").startswith(message)

    def test_422_paths_use_dots_without_the_pydantic_prefix(self):
        app = create_app()

        @app.post("/probe")
        def probe(body: NetworkCreateBody) -> None:
            return None

        client = TestClient(app)
        nested = _body()
        nested["radio"]["channel_width"] = 30
        assert client.post("/probe", json=nested).json()["detail"]["message"] == (
            "radio.channel_width: Input should be 20, 40 or 80")
        short = _body()
        short["wifi"]["security"]["password"] = "short"
        assert client.post("/probe", json=short).json()["detail"]["message"] == (
            "wifi.security.password: wpa2 requires a password of 8 to 63 bytes (got 5)")

    def test_generation_fallback_is_required(self):
        """4.1.0: `radio.enable_generation_fallback` has no default; a body without it is a 422."""
        app = create_app()

        @app.post("/probe")
        def probe(body: NetworkCreateBody) -> None:
            return None

        client = TestClient(app)
        missing = _body()
        del missing["radio"]["enable_generation_fallback"]
        answer = client.post("/probe", json=missing)
        assert answer.status_code == 422
        assert answer.json()["detail"]["message"] == "radio.enable_generation_fallback: Field required"
        for value in (True, False):
            sent = _body()
            sent["radio"]["enable_generation_fallback"] = value
            assert NetworkCreateBody(**sent).to_request().enable_generation_fallback is value

    def test_flat_body_is_refused(self):
        with pytest.raises(ValidationError):
            NetworkCreateBody(ssid="n", channel=6, band="2.4ghz", encryption="open", tx_power_level=4)


class TestResponse:
    def test_inactive_network_has_only_the_reservation(self):
        view = NetworkResponse.from_status(NetworkStatus(interface="wlan0", active=False, expires_in=10))
        data = view.model_dump()
        assert data["reservation"] == {"expires_at": None, "expires_in": 10}
        assert all(data[key] is None for key in ("radio", "wifi", "ip", "internet", "captive_portal", "clients"))

    def test_active_network_sections(self):
        st = NetworkStatus(
            interface="wlan0", active=True, ssid="net", channel=36, band="5ghz", encryption="wpa3",
            password="testpass123", hidden=True, subnet="192.168.120.0/24", internet_enabled=True,
            channel_width=80, reported_channel_width=40, wifi_generation=5,
            tx_power=NetworkTxPower(requested_level=3),
            dhcp={"interface": "wlan0", "subnet": "192.168.120.0/24", "gateway": "192.168.120.1",
                  "config_file": "/tmp/x.conf", "dhcp_range": "192.168.120.10,192.168.120.250"},
            clients=[],
        )
        data = NetworkResponse.from_status(st, dns_server="9.9.9.9").model_dump()
        assert data["radio"]["channel_width"] == {"requested": 80, "reported": 40}
        assert data["wifi"]["security"] == {"encryption": "wpa3", "password": "testpass123"}
        assert data["ip"] == {
            "subnet": "192.168.120.0/24", "gateway": "192.168.120.1",
            "dhcp_range": {"start": "192.168.120.10", "end": "192.168.120.250"}, "dns_server": "9.9.9.9",
        }
        assert "config_file" not in str(data)


class TestSwagger:
    def test_create_examples_are_valid_bodies_with_every_optional_field(self, spec):
        examples = spec["paths"]["/api/v2/access-point/{reservation_id}"]["post"]["requestBody"][
            "content"]["application/json"]["examples"]
        assert examples
        for name, example in examples.items():
            value = example["value"]
            NetworkCreateBody(**value)
            assert set(value) == {"radio", "wifi", "internet", "captive_portal"}, name
            assert {"channel_width", "wifi_generation"} <= set(value["radio"]), name
            assert "hidden" in value["wifi"], name

    def test_get_examples_match_the_response_model(self, spec):
        examples = spec["paths"]["/api/v2/access-point/{reservation_id}"]["get"]["responses"]["200"][
            "content"]["application/json"]["examples"]
        for example in examples.values():
            NetworkResponse(**example["value"])

    @pytest.mark.parametrize(("method", "path"), [
        ("delete", "/api/v2/reservations/all"),
    ])
    def test_maintenance_operations_are_only_under_maintenance(self, spec, method, path):
        assert spec["paths"][path][method]["tags"] == ["Maintenance"]

    @pytest.mark.parametrize("path", ["/api/v2/reservations/all"])
    def test_maintenance_documents_the_password(self, spec, path):
        operation = next(iter(spec["paths"][path].values()))
        assert "403" in operation["responses"]
        assert any(p["name"] == "X-Confirm-Password" for p in operation["parameters"])

    def test_release_all_still_wins_over_a_reservation_id(self, spec):
        paths = list(spec["paths"])
        assert paths.index("/api/v2/reservations/all") < paths.index("/api/v2/reservations/{reservation_id}")


class TestUnknownFields:
    """API-10: a typo in a field name is refused with its path, not silently ignored."""

    @pytest.mark.parametrize(("change", "path"), [
        (lambda b: b.update({"captive-portal": {"enabled": True}}), "captive-portal"),
        (lambda b: b["radio"].update({"chanel": 6}), "radio.chanel"),
        (lambda b: b["wifi"]["security"].update({"passwd": "x"}), "wifi.security.passwd"),
        (lambda b: b["internet"].update({"enable": True}), "internet.enable"),
    ])
    def test_unknown_field_in_the_create_body_is_422_with_its_path(self, change, path):
        app = create_app()

        def probe(body: NetworkCreateBody) -> None:
            return None

        app.add_api_route("/probe", probe, methods=["POST"])
        app.router.routes.insert(0, app.router.routes.pop())
        body = _body()
        change(body)
        resp = TestClient(app).post("/probe", json=body)
        assert resp.status_code == 422
        assert resp.json()["detail"]["message"] == f"{path}: Extra inputs are not permitted"

    @pytest.mark.parametrize("model", ["ReservationCreateRequest", "QosProfileStartRequest"])
    def test_other_request_bodies_refuse_unknown_fields(self, model):
        from wilab import models
        from wilab.api.routes import reservation

        cls = getattr(models, model, None) or getattr(reservation, model)
        assert cls.model_config.get("extra") == "forbid"
