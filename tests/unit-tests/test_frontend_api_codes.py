"""The frontend handles the API codes 1006 (device busy) and 1007 (network not active)."""

from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "frontend/src/app"


def test_codes_and_hints_are_defined():
    recovery = (APP / "services/recovery-response.ts").read_text()
    assert "DeviceBusy = 1006" in recovery and "AccessPointNotActive = 1007" in recovery
    assert "[RecoveryCode.DeviceBusy]:" in recovery and "[RecoveryCode.AccessPointNotActive]:" in recovery
    assert "codes: RecoveryCode[] = [RecoveryCode.DeviceBusy]" in recovery
    assert "retryAfterSeconds(error, 503, code)" in recovery


def test_busy_answers_are_retried_on_every_reservation_call_but_the_create():
    service = (APP / "services/wilab-api.service.ts").read_text()
    for method in ("getNetworkStatus", "setInternet"):
        body = service.split(f"public {method}(", 1)[1].split("\n  public ", 1)[0]
        assert "retryWhenBusy()" in body, method
    stop = service.split("public stopNetwork(", 1)[1].split("\n  public ", 1)[0]
    # The stop also repeats 503 / 1012 (stop_incomplete) after Retry-After.
    assert "retryWhenBusy(4, [RecoveryCode.DeviceBusy, RecoveryCode.StopIncomplete])" in stop
    create = service.split("public startNetwork(", 1)[1].split("\n  public ", 1)[0]
    # Only 1006 is repeated: the same body on a running network reads it like GET (REV-11).
    assert "retryWhenBusy()" in create
    assert "retry(" not in create  # radio failures are retried by the server (no 409 / 1001)


def test_create_polls_and_quarantine_is_detected_by_reason():
    """Asynchronous create: the card reads start_failed and the 404 reason, not a status code."""
    service = (APP / "services/wilab-api.service.ts").read_text()
    create = service.split("public startNetwork(", 1)[1].split("\n  public ", 1)[0]
    assert "status.state !== 'starting'" in create and "timer(" in create
    card = (APP / "components/network-card/network-card.component.ts").read_text()
    assert "network.state === 'start_failed'" in card
    # Every 404 reason becomes a sentence (REV-13), invalidated included.
    assert "reservationGoneText(err)" in card
    recovery = (APP / "services/recovery-response.ts").read_text()
    assert "reservation_invalidated:" in recovery


def test_internet_is_one_idempotent_put():
    """API-7: the card sets the Internet access with PUT .../internet and {"enabled": ...}."""
    service = (APP / "services/wilab-api.service.ts").read_text()
    body = service.split("public setInternet(", 1)[1].split("\n  public ", 1)[0]
    assert "this.http.put<InternetState>(" in body and "/internet`" in body and "{ enabled }" in body
    assert "internet/enable" not in service and "internet/disable" not in service


def test_the_reservation_dialog_can_choose_an_antenna():
    """The reservation can ask a given antenna (`interface`); without a choice the server picks."""
    dialog = (APP / "components/reservation-dialog/reservation-dialog.component.ts").read_text()
    html = (APP / "components/reservation-dialog/reservation-dialog.component.html").read_text()
    assert 'formControlName="interface"' in html and "Any free antenna" in html
    assert "({ ...request, interface: chosen || null })" in dialog
    app = (APP / "app.component.ts").read_text()
    assert "antennas: this.antennaChoices()" in app


def test_each_reservation_choice_gets_a_new_idempotency_key():
    """A new key for each choice in the dialog, in the header; the retry after a recovery repeats it."""
    app = (APP / "app.component.ts").read_text()
    assert "this.createReservation(result, newIdempotencyKey())" in app
    assert "this.createReservation(this.recoveryRequest, this.recoveryKey)" in app
    # crypto.randomUUID() is missing on plain HTTP; getRandomValues() is not.
    assert "crypto.getRandomValues" in app and "randomUUID()" not in app.replace("crypto.randomUUID() exists", "")
    service = (APP / "services/wilab-api.service.ts").read_text()
    assert "this.getHeaders().set('Idempotency-Key', idempotencyKey)" in service
    models = (APP / "models/network.models.ts").read_text()
    assert "idempotency_key" not in models
