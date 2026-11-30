"""The idempotency key of POST /reservations: one key never reserves two antennas."""

import threading
import time

import pytest
from conftest import registry_of, reservation_body
from fastapi.testclient import TestClient

from wilab.api.errors import ApiErrorCode
from wilab.config import load_config
from wilab.reservation import (
    ENDED_TTL,
    EXPIRED,
    RELEASED,
    IdempotencyKeyBusy,
    IdempotencyKeyConflict,
    NoDeviceAvailableError,
    ReservationManager,
)

RESERVE = "/api/v2/reservations"
KEY = "3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c"


def _manager(*devices: str, **kwargs: object) -> ReservationManager:
    return ReservationManager(registry_of(*devices), **kwargs)  # type: ignore[arg-type]


# ---- ReservationManager ----

def test_the_same_key_returns_the_same_reservation():
    mgr = _manager("wlan0", "wlan1")
    first = mgr.create(600, idempotency_key=KEY)
    again = mgr.create(600, idempotency_key=KEY)
    assert again is first
    assert len(mgr.snapshot()) == 1, "a repeat must not reserve a second antenna"
    assert mgr._keys[KEY].reservation_id == first.reservation_id


def test_the_same_key_with_another_body_is_a_conflict():
    mgr = _manager("wlan0", "wlan1")
    mgr.create(600, idempotency_key=KEY)
    with pytest.raises(IdempotencyKeyConflict) as exc:
        mgr.create(900, idempotency_key=KEY)
    assert exc.value.ended_reason is None
    with pytest.raises(IdempotencyKeyConflict):
        mgr.create(600, "wlan1", idempotency_key=KEY)
    assert len(mgr.snapshot()) == 1


def test_the_key_of_a_released_reservation_is_a_conflict_with_the_reason():
    mgr = _manager("wlan0")
    first = mgr.create(600, idempotency_key=KEY)
    assert mgr.delete(first.reservation_id)
    with pytest.raises(IdempotencyKeyConflict) as exc:
        mgr.create(600, idempotency_key=KEY)
    assert exc.value.ended_reason == RELEASED
    assert mgr.snapshot() == {}, "the conflict must not reserve the antenna again"


def test_the_key_of_an_expired_reservation_is_a_conflict_with_the_reason():
    mgr = _manager("wlan0")
    first = mgr.create(600, idempotency_key=KEY)
    first.expires_at = time.time() - 1   # expired, not purged yet
    with pytest.raises(IdempotencyKeyConflict) as exc:
        mgr.create(600, idempotency_key=KEY)
    assert exc.value.ended_reason == EXPIRED


def test_a_failed_create_does_not_keep_the_key():
    mgr = _manager("wlan0")
    other = mgr.create(600)
    with pytest.raises(NoDeviceAvailableError):
        mgr.create(600, idempotency_key=KEY)
    mgr.delete(other.reservation_id)
    reservation = mgr.create(600, idempotency_key=KEY)
    assert mgr._keys[KEY].reservation_id == reservation.reservation_id


def test_the_server_forgets_the_key_one_hour_after_the_end(monkeypatch):
    mgr = _manager("wlan0")
    first = mgr.create(600, idempotency_key=KEY)
    mgr.delete(first.reservation_id)
    now = time.monotonic()
    monkeypatch.setattr("wilab.reservation.time.monotonic", lambda: now + ENDED_TTL + 1)
    second = mgr.create(600, idempotency_key=KEY)
    assert second.reservation_id != first.reservation_id
    assert mgr._keys[KEY].reservation_id == second.reservation_id


def test_without_a_key_each_create_is_a_new_reservation():
    mgr = _manager("wlan0", "wlan1")
    first = mgr.create(600)
    second = mgr.create(600)
    assert first.reservation_id != second.reservation_id
    assert mgr._keys == {}


def test_two_parallel_creates_with_one_key_make_one_reservation():
    """The repeat that arrives while the first create runs waits for it."""
    inside = threading.Event()
    go_on = threading.Event()
    mgr = _manager("wlan0", "wlan1")
    reserve = mgr._reserve

    def slow_reserve(*args, **kwargs):
        inside.set()
        assert go_on.wait(timeout=5)
        return reserve(*args, **kwargs)

    mgr._reserve = slow_reserve  # type: ignore[method-assign]
    results: list[object] = []
    first = threading.Thread(target=lambda: results.append(mgr.create(600, idempotency_key=KEY)))
    first.start()
    assert inside.wait(timeout=5)
    mgr._reserve = reserve  # type: ignore[method-assign]
    second = threading.Thread(target=lambda: results.append(mgr.create(600, idempotency_key=KEY)))
    second.start()
    time.sleep(0.1)
    assert second.is_alive(), "the repeat must wait for the first create"
    go_on.set()
    first.join(timeout=5)
    second.join(timeout=5)
    assert len(results) == 2 and results[0] is results[1]
    assert len(mgr.snapshot()) == 1


def test_a_repeat_that_waits_too_long_is_busy(monkeypatch):
    monkeypatch.setattr("wilab.reservation.KEY_WAIT_TIMEOUT", 0.1)
    mgr = _manager("wlan0")
    with mgr._lock:
        mgr._pending_keys.add(KEY)   # a first create that does not end
    with pytest.raises(IdempotencyKeyBusy):
        mgr.create(600, idempotency_key=KEY)


def test_a_repeat_after_a_failed_first_create_runs_normally():
    """The waiting repeat does the request itself when the first create failed."""
    mgr = _manager("wlan0")
    with mgr._lock:
        mgr._pending_keys.add(KEY)
    results: list[object] = []
    waiter = threading.Thread(target=lambda: results.append(mgr.create(600, idempotency_key=KEY)))
    waiter.start()
    time.sleep(0.1)
    with mgr._key_done:
        mgr._pending_keys.discard(KEY)   # the first create failed: no key kept
        mgr._key_done.notify_all()
    waiter.join(timeout=5)
    assert len(results) == 1 and len(mgr.snapshot()) == 1


# ---- API ----

@pytest.fixture
def api(app):
    with TestClient(app) as client:
        yield client, {"Authorization": f"Bearer {load_config().auth_token}"}


def _post(client, headers, body, key):
    return client.post(RESERVE, headers={**headers, "Idempotency-Key": key}, json=body)


def test_the_header_is_required(api):
    client, headers = api
    response = client.post(RESERVE, headers=headers, json=reservation_body(600))
    assert response.status_code == 422
    assert response.json()["detail"]["message"].startswith("Idempotency-Key: ")


def test_the_key_is_not_a_body_field(api):
    client, headers = api
    response = _post(client, headers, reservation_body(600, idempotency_key=KEY), KEY)
    assert response.status_code == 422, "extra=forbid: the key goes in the header only"


@pytest.mark.parametrize("key", ["short", "x" * 65, "with space-12345", "semi;colon-12345"])
def test_a_key_that_is_not_valid_is_422(api, key):
    client, headers = api
    response = _post(client, headers, reservation_body(600), key)
    assert response.status_code == 422
    assert response.json()["detail"]["message"].startswith("Idempotency-Key: ")


def test_a_repeat_with_the_same_key_answers_the_same_reservation(api):
    client, headers = api
    first = _post(client, headers, reservation_body(600), KEY)
    again = _post(client, headers, reservation_body(600), KEY)
    assert first.status_code == again.status_code == 200
    assert again.json()["reservation_id"] == first.json()["reservation_id"]
    assert "idempotency_key" not in again.json()
    antennas = client.get("/api/v2/antennas", headers=headers).json()["antennas"]
    assert sum(entry["reservation"] is not None for entry in antennas) == 1


def test_another_body_with_the_same_key_is_1014(api):
    client, headers = api
    _post(client, headers, reservation_body(600), KEY)
    response = _post(client, headers, reservation_body(900), KEY)
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == ApiErrorCode.IDEMPOTENCY_KEY_CONFLICT == 1014
    assert detail["reason"] == "idempotency_key_conflict"
    assert detail["ended_reason"] is None


def test_the_key_of_a_released_reservation_is_1014_with_the_reason(api):
    client, headers = api
    rid = _post(client, headers, reservation_body(600), KEY).json()["reservation_id"]
    assert client.delete(f"{RESERVE}/{rid}", headers=headers).status_code == 200
    response = _post(client, headers, reservation_body(600), KEY)
    assert response.status_code == 409
    assert response.json()["detail"]["ended_reason"] == "reservation_released"


def test_a_repeat_that_waits_too_long_is_503_1006(api, monkeypatch):
    client, headers = api
    monkeypatch.setattr("wilab.reservation.KEY_WAIT_TIMEOUT", 0.1)
    mgr = client.app.state.context.reservations
    with mgr._lock:
        mgr._pending_keys.add(KEY)
    response = _post(client, headers, reservation_body(600), KEY)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == 1006
    assert response.headers["Retry-After"] == "2"


def test_swagger_shows_the_required_header():
    from wilab.api import create_app

    operation = create_app(load_config()).openapi()["paths"][RESERVE]["post"]
    header = next(p for p in operation["parameters"] if p["name"] == "Idempotency-Key")
    assert header["in"] == "header" and header["required"] is True
    body = operation["requestBody"]["content"]["application/json"]["examples"]
    assert all("idempotency_key" not in example["value"] for example in body.values())
