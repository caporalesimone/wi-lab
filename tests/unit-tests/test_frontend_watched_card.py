"""Cards of the web UI: the state of each antenna, and a card reserved by another user (grey, read only)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "frontend/src/app"
APP_TS = ROOT / "app.component.ts"
CARD_TS = ROOT / "components/network-card/network-card.component.ts"
CARD_HTML = ROOT / "components/network-card/network-card.component.html"
CARD_SCSS = ROOT / "components/network-card/network-card.component.scss"


def test_slot_takes_the_reservation_id_of_another_user() -> None:
    app = APP_TS.read_text()
    assert "otherReservationId: myRes ? null : n.reservation?.reservation_id ?? null" in app


def test_watched_card_reads_the_access_point_and_never_releases() -> None:
    card = CARD_TS.read_text()
    assert "return this.isOccupied && !!this.slot.otherReservationId;" in card
    assert "this.wilabApiService.getNetworkStatus(reservationId)" in card
    start_watched = card[card.index("private startWatched(): void {"):card.index("private stopOwned(): void {")]
    assert "startCountdown" not in start_watched and "released" not in start_watched
    # A 404 on the other user's reservation never emits `released`.
    check = card[card.index("public checkStatus(): void {"):card.index("public startWiFi(): void {")]
    assert check.index("if (!this.isMine) {") < check.index("this.released.emit(reservationId)")


def test_controls_are_only_on_my_card() -> None:
    card = CARD_TS.read_text()
    for method in ("public startWiFi(): void {", "public stopWiFi(): void {",
                   "private setInternet(enabled: boolean): void {", "public releaseReservation(): void {"):
        body = card[card.index(method):card.index(method) + 200]
        assert "!this.isMine" in body, method
    html = CARD_HTML.read_text()
    assert '<mat-card-actions *ngIf="isMine">' in html
    assert len(re.findall(r"<mat-card-actions", html)) == 1


def test_watched_card_hides_the_password_and_is_grey() -> None:
    html = CARD_HTML.read_text()
    assert '<ng-container *ngIf="isMine || isWatched">' in html
    assert '*ngIf="isMine && status?.wifi?.security?.password"' in html
    assert html.count("security?.password") == 2   # the *ngIf and the value, both in the same row
    assert '[class.card-watched]="isWatched"' in html
    header = html[html.index('<div class="header-main">'):html.index('<div class="header-side">')]
    assert header.index('antenna-state"') < header.index('reserved-by"')
    assert "&mdash; read only" not in html   # no longer shown; the comments still say it
    scss = CARD_SCSS.read_text()
    assert re.search(r"&\.card-watched \{\s*filter: grayscale\(1\);", scss)


def test_every_card_shows_the_state_of_its_antenna() -> None:
    """`state` of GET /antennas is on every card, under the total reserved time."""
    html = CARD_HTML.read_text()
    header = html[html.index('<div class="header-main">'):html.index('<div class="header-side">')]
    # Small lines, in this order: interface, total reserved time, state.
    order = [header.index(f'class="info-line {name}"') for name in ("antenna-interface", "reserved-total", "antenna-state")]
    assert order == sorted(order)
    assert "<mat-card-subtitle>" not in header
    assert "{{ stateView.label }}" in header
    app = APP_TS.read_text()
    assert "state: n.state," in app
    assert "access_point_active" not in app and "recovery_state" not in app
    models = (ROOT / "models/network.models.ts").read_text()
    assert "access_point_active" not in models and "recovery_state" not in models
