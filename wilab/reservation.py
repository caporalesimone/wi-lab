"""Device reservation management.

Tracks exclusive ownership windows for Wi-Lab devices.
Each reservation binds a device to a cryptographically secure token
for a specified duration.
"""

import logging
import math
import random
import secrets
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field

from .devices import DeviceRegistry

logger = logging.getLogger(__name__)

RESERVATION_TOKEN_BYTES = 4  # 8 hex chars

# Why a reservation ID ended, kept ENDED_TTL seconds so that every call with the
# ID answers 404 with this reason. The values are part of the API contract.
RELEASED = "reservation_released"
EXPIRED = "reservation_expired"
INVALIDATED = "reservation_invalidated"
NOT_FOUND = "reservation_not_found"   # never existed, or ended more than ENDED_TTL ago
ENDED_TTL = 3600.0
# Longest wait of a create for another create with the same idempotency key.
KEY_WAIT_TIMEOUT = 10.0


class NoDeviceAvailableError(Exception):
    """All devices are currently reserved."""

    def __init__(self, next_available_at: float | None) -> None:
        self.next_available_at = next_available_at
        super().__init__("No device available")

    @property
    def next_available_in(self) -> int | None:
        if self.next_available_at is None:
            return None
        # Rounded up like /status (REV-11 point 5): never earlier than the real wait.
        return max(0, math.ceil(self.next_available_at - time.time()))


class IdempotencyKeyConflict(Exception):
    """The idempotency key belongs to another body, or to a reservation that ended.

    *ended_reason* is the reason constant of the ended reservation; None when the
    reservation is valid and the body is different.
    """

    def __init__(self, ended_reason: str | None) -> None:
        self.ended_reason = ended_reason
        super().__init__(
            "Idempotency key used with another body" if ended_reason is None
            else f"Idempotency key of a reservation that ended ({ended_reason})"
        )


class IdempotencyKeyBusy(Exception):
    """A create with the same idempotency key still runs after KEY_WAIT_TIMEOUT."""


@dataclass(frozen=True)
class _KeyEntry:
    """The reservation that an idempotency key made, and the body that made it."""
    reservation_id: str
    duration_seconds: int
    interface: str | None


class ReservationCleanupError(Exception):
    """A device could not be safely released."""


class UnknownDeviceError(ValueError):
    """No managed device has the requested interface."""


class DeviceRecoveryUnavailable(Exception):
    """No device can be allocated because of recovery or quarantine."""

    def __init__(self, recovering: bool) -> None:
        self.recovering = recovering
        super().__init__("No device available during recovery" if recovering else "Devices unavailable")


@dataclass
class Reservation:
    """Active device reservation."""
    reservation_id: str
    device_id: str
    duration_seconds: int
    created_at: float
    # Monotonic time of expiry (STAB-5): a jump of the wall clock (NTP fixing a
    # wrong boot time, a VM resumed after a pause) neither expires every
    # reservation at once nor stretches them. None = unlimited.
    deadline: float | None
    # Wall-clock expiry shown to clients, fixed when the deadline is set.
    shown_expires_at: float | None = None
    release_requests: int = 0
    # Watchdog repairs over the whole reservation: they only grow, so a client
    # compares them before and after a test even if it recreated the network.
    ap_restarts: int = 0
    dhcp_restarts: int = 0
    last_restart_at: float | None = None
    last_restart_reason: str | None = None
    # IP address of the API client that made the reservation (None if unknown).
    api_client_ip: str | None = None
    # The idempotency key of the create that made the reservation (None for internal callers).
    idempotency_key: str | None = None
    # Monotonic time of the start: the time held counts from here.
    started: float = field(default_factory=lambda: time.monotonic())

    def held_seconds(self, now: float) -> float:
        """Real time held until *now*: never after the expiry, whatever was requested."""
        end = now if self.deadline is None else min(now, self.deadline)
        return max(0.0, end - self.started)

    def record_restart(self, kind: str, reason: str) -> None:
        """Count a watchdog repair: `ap` (clients disconnected) or `dhcp`."""
        if kind == "ap":
            self.ap_restarts += 1
        else:
            self.dhcp_restarts += 1
        self.last_restart_at = time.time()
        self.last_restart_reason = reason

    def __post_init__(self) -> None:
        if self.shown_expires_at is None and self.deadline is not None:
            self.shown_expires_at = time.time() + (self.deadline - time.monotonic())

    @property
    def expires_at(self) -> float | None:
        """Wall-clock time of expiry shown to clients. Never used to decide the expiry."""
        return None if self.deadline is None else self.shown_expires_at

    @expires_at.setter
    def expires_at(self, value: float | None) -> None:
        self.shown_expires_at = value
        self.deadline = None if value is None else time.monotonic() + (value - time.time())

    @property
    def expires_in(self) -> int | None:
        """Seconds remaining until expiry (clamped to 0). None if unlimited."""
        if self.deadline is None:
            return None
        return max(0, int(self.deadline - time.monotonic()))

    @property
    def is_expired(self) -> bool:
        if self.deadline is None:
            return False
        return time.monotonic() >= self.deadline


class DeviceBusyError(Exception):
    """Another operation on this device is still running (RACE-1)."""

    def __init__(self, device_id: str) -> None:
        super().__init__(f"Another operation on {device_id} is still running")
        self.device_id = device_id


class ReservationManager:
    """In-memory reservation store with thread-safe operations.

    Without a given device, *selection* chooses among the free devices:
    `sequential` takes the first in the antenna order, `round_robin` the one not
    reserved for the longest time, `least_reserved` the one with the least real time
    reserved since the start (`reserved_seconds`), `random` any. The antenna order is the order
    of *configured* (the `antennas` section), then the other interfaces by name.
    Cleanups are serialized with each device's lock.
    """

    def __init__(
        self,
        devices: DeviceRegistry,
        cleanup: Callable[[str], None] | None = None,
        cleanup_due: Callable[[str], bool] | None = None,
        cleanup_wait: Callable[[str], float] | None = None,
        before_release: Callable[[str], object] | None = None,
        on_expiry: Callable[[str], object] | None = None,
        selection: str = "sequential",
        configured: Sequence[str] = (),
        rng: random.Random | None = None,
    ) -> None:
        self._devices = devices
        self._selection = selection
        self._configured = {interface: index for index, interface in enumerate(configured)}
        self._rng = rng or random.Random()
        # round_robin: device -> sequence number of its last reservation (not a time:
        # a clock step cannot change the order).
        self._last_used: dict[str, int] = {}
        # Seconds that ended reservations held each device, since the service started.
        self._held_total: dict[str, float] = {}
        self._uses = 0
        self._reservations: dict[str, Reservation] = {}   # reservation_id -> Reservation
        self._device_to_rid: dict[str, str] = {}           # device_id -> reservation_id
        self._lock = threading.RLock()
        self._blocked: dict[str, bool] = {}
        self._cleanup = cleanup
        # WD-6: background sweeps skip a device whose failed cleanup is backing off.
        self._cleanup_due = cleanup_due or (lambda _device: True)
        # Seconds until the next background cleanup of a device whose cleanup failed.
        self._cleanup_wait = cleanup_wait or (lambda _device: 0.0)
        # Cancels an AP start in progress, which holds the device lock, so that a
        # release never waits for a long start (asynchronous create).
        self._before_release = before_release or (lambda _device: None)
        self._on_expiry = on_expiry or (lambda _device: None)
        self._failing_cleanup: set[str] = set()  # log the traceback once per failure series
        self._ended: dict[str, tuple[str, float]] = {}  # reservation_id -> (reason, monotonic)
        # Idempotency keys: kept while the reservation is valid, then ENDED_TTL
        # seconds like the ended IDs. A key in _pending_keys has a create that runs.
        self._keys: dict[str, _KeyEntry] = {}
        self._pending_keys: set[str] = set()
        self._key_done = threading.Condition(self._lock)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create(
        self, duration_seconds: int, device_id: str | None = None, api_client_ip: str | None = None,
        idempotency_key: str | None = None,
    ) -> Reservation:
        """Reserve *device_id*, or a free device chosen by the selection when it is None.

        With *idempotency_key*, a create with a key already used returns the same
        reservation instead of a new one, if the body is the same and the
        reservation is valid. A create that fails does not keep its key.

        Raises:
            UnknownDeviceError: *device_id* is not a managed device.
            NoDeviceAvailableError: every device (or *device_id*) is reserved, or
                held by a cleanup that failed and is retried in the background.
            DeviceRecoveryUnavailable: the devices (or *device_id*) are quarantined.
            IdempotencyKeyConflict: the key has another body, or its reservation ended.
            IdempotencyKeyBusy: a create with the same key still runs.
        """
        if idempotency_key is None:
            return self._create(duration_seconds, device_id, api_client_ip, None)
        with self._key_done:
            # A repeat after a lost answer can arrive while the first create runs:
            # it waits for the outcome, so that one key never makes two reservations.
            deadline = time.monotonic() + KEY_WAIT_TIMEOUT
            while idempotency_key in self._pending_keys:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise IdempotencyKeyBusy(idempotency_key)
                self._key_done.wait(remaining)
            existing = self._replay(idempotency_key, duration_seconds, device_id)
            if existing is not None:
                logger.info(
                    "Reservation %s returned again for the same idempotency key", existing.reservation_id,
                )
                return existing
            self._pending_keys.add(idempotency_key)
        try:
            reservation = self._create(duration_seconds, device_id, api_client_ip, idempotency_key)
            with self._lock:
                self._keys[idempotency_key] = _KeyEntry(
                    reservation.reservation_id, duration_seconds, device_id,
                )
            return reservation
        finally:
            with self._key_done:
                self._pending_keys.discard(idempotency_key)
                self._key_done.notify_all()

    def _replay(self, key: str, duration_seconds: int, device_id: str | None) -> Reservation | None:
        """The valid reservation of *key* for the same body; None for a key not known.

        Call under self._lock.
        """
        self._prune_keys()
        entry = self._keys.get(key)
        if entry is None:
            return None
        if (entry.duration_seconds, entry.interface) != (duration_seconds, device_id):
            raise IdempotencyKeyConflict(None)
        reservation = self._reservations.get(entry.reservation_id)
        if reservation is not None and not reservation.is_expired:
            return reservation
        raise IdempotencyKeyConflict(self.ended_reason(entry.reservation_id))

    def _prune_keys(self) -> None:
        """Forget the keys of reservations that ended more than ENDED_TTL ago. Call under self._lock."""
        self._prune_ended()
        for key in [
            key for key, entry in self._keys.items()
            if entry.reservation_id not in self._reservations and entry.reservation_id not in self._ended
        ]:
            del self._keys[key]

    def _create(
        self, duration_seconds: int, device_id: str | None, api_client_ip: str | None, key: str | None,
    ) -> Reservation:
        if device_id is not None:
            return self._create_on(device_id, duration_seconds, api_client_ip, key)
        with self._lock:
            device_id = self._choose_free()
            if device_id is not None:
                return self._reserve(device_id, duration_seconds, api_client_ip, key)

        # A failed cleanup keeps its device held; the background sweep repeats it.
        self._purge_expired(background=True)
        with self._lock:
            device_id = self._choose_free()
            if device_id is not None:
                return self._reserve(device_id, duration_seconds, api_client_ip, key)
            if any(self._blocked.values()) or len(self._blocked) == len(self._devices):
                raise DeviceRecoveryUnavailable(any(self._blocked.values()))
            raise NoDeviceAvailableError(self._soonest_expiry())

    def _create_on(
        self, device_id: str, duration_seconds: int, api_client_ip: str | None, key: str | None = None,
    ) -> Reservation:
        """Reserve one given device; an expired owner is cleaned up first."""
        with self._lock:
            if device_id not in self._devices:
                raise UnknownDeviceError(device_id)
        for _ in range(2):
            with self._lock:
                if device_id in self._blocked:
                    raise DeviceRecoveryUnavailable(self._blocked[device_id])
                owner_id = self._device_to_rid.get(device_id)
                if owner_id is None:
                    return self._reserve(device_id, duration_seconds, api_client_ip, key)
                owner = self._reservations[owner_id]
                if not owner.is_expired:
                    raise NoDeviceAvailableError(owner.expires_at)
            try:
                # Returns at once if another call holds the device, or if a failed
                # cleanup is waiting for its next background attempt.
                self._cleanup_expired(owner, background=True)
            except ReservationCleanupError:
                # Held until the background sweep cleans it: try again then.
                raise NoDeviceAvailableError(time.time() + self._cleanup_wait(device_id)) from None
        # Still held by the expired owner: free at its next cleanup, never in the past.
        raise NoDeviceAvailableError(time.time() + self._cleanup_wait(device_id))

    def quarantine(self, reservation: Reservation, *, recovering: bool) -> None:
        """Invalidate an owner and exclude its antenna in one store operation."""
        with self._devices.lock(reservation.device_id), self._lock:
            if self._reservations.get(reservation.reservation_id) is not reservation:
                raise RuntimeError("Cannot quarantine a stale reservation")
            self._blocked[reservation.device_id] = recovering
            self._remove(reservation.reservation_id, INVALIDATED)

    def finish_recovery(self, device_id: str, *, recovered: bool) -> None:
        with self._lock:
            if recovered:
                self._blocked.pop(device_id, None)
            else:
                self._blocked[device_id] = False

    def retire(self, device_id: str, unused: Callable[[str], bool]) -> bool:
        """Retire a device that is gone, if nothing holds it (WD-5).

        Not while it is reserved or a USB recovery runs on it; *unused* checks
        the rest (network, processes, a failed cleanup) under the device lock.
        An "unavailable" quarantine ends with the device.
        """
        with self._devices.lock(device_id), self._lock:
            if device_id in self._device_to_rid or self._blocked.get(device_id) or not unused(device_id):
                return False
            self._blocked.pop(device_id, None)
            return self._devices.retire(device_id) is not None

    def recovery_snapshot(self) -> dict[str, bool]:
        with self._lock:
            return self._blocked.copy()

    def is_idle(self) -> bool:
        """No valid reservation and no USB recovery running.

        Reads without the store lock, so a stalled lock holder cannot block the
        check that decides whether Wi-Lab may restart itself (STAB-1). An
        expired reservation that was not purged yet counts as gone.
        """
        for _ in range(3):
            try:
                reservations = list(self._reservations.values())
                recovering = any(list(self._blocked.values()))
            except RuntimeError:  # dict changed during the copy; read again
                continue
            return not recovering and all(r.is_expired for r in reservations)
        return False

    def _reserve(
        self, device_id: str, duration_seconds: int, api_client_ip: str | None = None, key: str | None = None,
    ) -> Reservation:
        reservation_id = secrets.token_hex(RESERVATION_TOKEN_BYTES)
        while reservation_id in self._reservations:
            reservation_id = secrets.token_hex(RESERVATION_TOKEN_BYTES)
        now = time.time()
        reservation = Reservation(
            reservation_id=reservation_id,
            device_id=device_id,
            duration_seconds=duration_seconds,
            created_at=now,
            deadline=None if duration_seconds == 0 else time.monotonic() + duration_seconds,
            api_client_ip=api_client_ip,
            idempotency_key=key,
        )
        self._reservations[reservation_id] = reservation
        self._device_to_rid[device_id] = reservation_id
        self._uses += 1
        self._last_used[device_id] = self._uses
        logger.info(
            "Reservation created for device %s (duration %ds, API client %s)",
            device_id, duration_seconds, api_client_ip or "unknown",
        )
        return reservation

    def get(self, reservation_id: str) -> Reservation | None:
        """Return reservation if still valid, else None."""
        with self._lock:
            r = self._reservations.get(reservation_id)
            if r is None or not r.is_expired:
                return r
        try:
            # A cleanup that already failed is repeated by the background sweep only.
            self._cleanup_expired(r, background=True)
        except ReservationCleanupError:
            pass  # logged by _release; the background sweep repeats it
        return None

    def delete(self, reservation_id: str, reason: str = RELEASED) -> bool:
        """Release a reservation. Returns True if it existed."""
        with self._lock:
            reservation = self._reservations.get(reservation_id)
        return self._delete(reservation, reason) if reservation is not None else False

    def ended_reason(self, reservation_id: str) -> str:
        """Why *reservation_id* is no longer valid: one of the reason constants."""
        with self._lock:
            self._prune_ended()
            ended = self._ended.get(reservation_id)
            if ended is not None:
                return ended[0]
            current = self._reservations.get(reservation_id)
            return EXPIRED if current is not None and current.is_expired else NOT_FOUND

    def _end(self, reservation_id: str, reason: str) -> None:
        """Remember why the ID ended; the first reason wins. Call under self._lock."""
        self._prune_ended()
        self._ended.setdefault(reservation_id, (reason, time.monotonic()))

    def _prune_ended(self) -> None:
        limit = time.monotonic() - ENDED_TTL
        for rid in [rid for rid, (_, at) in self._ended.items() if at < limit]:
            del self._ended[rid]

    def _delete(self, reservation: Reservation, reason: str = RELEASED) -> bool:
        reservation_id = reservation.reservation_id
        with self._lock:
            reservation.release_requests += 1
        try:
            self._before_release(reservation.device_id)
            with self._devices.lock(reservation.device_id):
                with self._lock:
                    current = self._reservations.get(reservation_id)
                if current is not reservation:
                    return False
                expired = reservation.is_expired
                try:
                    self._release(reservation, EXPIRED if expired else reason)
                except ReservationCleanupError:
                    # The release never fails for the client: the ID is gone, the
                    # device stays held (not allocatable) and the background sweep
                    # repeats the cleanup with backoff (WD-6).
                    with self._lock:
                        if not expired:
                            self._end(reservation_id, reason)
                        reservation.expires_at = time.time()
                    logger.warning(
                        "Reservation %s released; cleanup of %s failed and is retried in the background",
                        reservation_id, reservation.device_id,
                    )
                    return not expired
                if expired:
                    return False
                logger.info("Reservation %s released", reservation_id)
                return True
        finally:
            with self._lock:
                reservation.release_requests -= 1

    def delete_all(self) -> int:
        """Release all active reservations. Returns number removed."""
        count = 0
        for reservation in self.snapshot().values():
            count += self._delete(reservation)
        return count

    def reserved_seconds(self) -> dict[str, int]:
        """For each device: the real time reservations held it since the service started.

        Ended reservations count until they ended, the current one until now. The
        requested duration does not count: a reservation of one hour released after
        ten minutes adds ten minutes. A device never reserved is not in the result.
        """
        now = time.monotonic()
        with self._lock:
            total = dict(self._held_total)
            for r in self._reservations.values():
                total[r.device_id] = total.get(r.device_id, 0.0) + r.held_seconds(now)
        return {device: int(seconds) for device, seconds in total.items()}

    def snapshot(self) -> dict[str, Reservation]:
        """Report occupied devices, including those still awaiting cleanup."""
        with self._lock:
            return {r.device_id: r for r in self._reservations.values()}

    def state_snapshot(self) -> tuple[dict[str, Reservation], dict[str, bool]]:
        """The reservations and the quarantined devices in one read.

        A quarantine removes the reservation and blocks the device under the same
        lock, so the two never show one device both reserved and quarantined.
        """
        with self._lock:
            return {r.device_id: r for r in self._reservations.values()}, self._blocked.copy()

    def expire(self) -> None:
        """Sweep expired reservations outside the request path.

        Devices whose cleanup failed are skipped until their backoff ends (WD-6).
        """
        self._purge_expired(background=True)

    @contextmanager
    def hold(self, reservation_id: str, timeout: float | None = None) -> Iterator[Reservation | None]:
        """Keep a reservation valid against concurrent release while in use.

        With `timeout`, wait at most that long for the device lock and raise
        `DeviceBusyError` instead of parking the caller behind a slow operation
        (RACE-1). Without it, wait until the lock is free.
        """
        with self._lock:
            reservation = self._reservations.get(reservation_id)
        if reservation is None:
            yield None
            return
        lock = self._devices.lock(reservation.device_id)
        if not lock.acquire(timeout=-1 if timeout is None else timeout):
            raise DeviceBusyError(reservation.device_id)
        try:
            with self._lock:
                current = self._reservations.get(reservation_id)
            yield reservation if current is reservation and not reservation.is_expired else None
        finally:
            lock.release()

    # ------------------------------------------------------------------
    # Store mutations use self._lock; cleanup runs only under the device lock.
    # Never wait for a device lock while holding self._lock.
    # ------------------------------------------------------------------

    def _order(self, device_id: str) -> tuple[int, int, str]:
        """The antenna order: the `antennas` section first, then by interface name."""
        index = self._configured.get(device_id)
        return (0, index, "") if index is not None else (1, 0, device_id)

    def _choose_free(self) -> str | None:
        """A free device chosen by the selection, or None. Call under self._lock."""
        free = [did for did in self._devices.ids()
                if did not in self._device_to_rid and did not in self._blocked]
        if not free:
            return None
        if self._selection == "random":
            return self._rng.choice(free)
        if self._selection == "least_reserved":
            # A free device has no current reservation: its total is what ended ones held.
            return min(free, key=lambda did: (self._held_total.get(did, 0.0), self._order(did)))
        if self._selection == "round_robin":
            # Never reserved first (in the antenna order), then the oldest reservation.
            return min(free, key=lambda did: (self._last_used.get(did, -1), self._order(did)))
        return min(free, key=self._order)

    def _remove(self, reservation_id: str, reason: str) -> None:
        r = self._reservations.pop(reservation_id, None)
        if r:
            self._device_to_rid.pop(r.device_id, None)
            self._held_total[r.device_id] = (
                self._held_total.get(r.device_id, 0.0) + r.held_seconds(time.monotonic())
            )
            self._end(reservation_id, reason)

    def _release(self, reservation: Reservation, reason: str) -> None:
        device = reservation.device_id
        if self._cleanup is not None:
            try:
                self._cleanup(device)
            except Exception as exc:
                if device in self._failing_cleanup:
                    logger.warning("Failed to clean up device %s again: %s", device, exc)
                else:
                    self._failing_cleanup.add(device)
                    # Retried by the background sweep: an ERROR only if it keeps failing (ARCH-10).
                    logger.warning("Failed to clean up device %s", device, exc_info=True)
                raise ReservationCleanupError(
                    f"Failed to clean up device {device}"
                ) from exc
        self._failing_cleanup.discard(device)
        with self._lock:
            self._remove(reservation.reservation_id, reason)

    def _cleanup_expired(self, reservation: Reservation, *, background: bool = False) -> None:
        if background and not self._cleanup_due(reservation.device_id):
            return
        # REV-11 point 3: forget a finished start (start_failed) now, not when the
        # next reservation on this device makes a call. A running start is not
        # cancelled here: it holds the device lock and ends on its own.
        self._on_expiry(reservation.device_id)
        lock = self._devices.lock(reservation.device_id)
        if not lock.acquire(blocking=False):
            return
        try:
            with self._lock:
                current = self._reservations.get(reservation.reservation_id)
            if current is reservation and reservation.is_expired:
                logger.info("Purging expired reservation for %s", reservation.device_id)
                self._release(reservation, EXPIRED)
        finally:
            lock.release()

    def _purge_expired(self, *, background: bool = False) -> None:
        """Clean up every expired reservation; a failed cleanup is repeated later (WD-6)."""
        for reservation in [r for r in self.snapshot().values() if r.is_expired]:
            try:
                self._cleanup_expired(reservation, background=background)
            except ReservationCleanupError:
                pass   # logged by _release; the device stays held until a cleanup succeeds

    def _soonest_expiry(self) -> float | None:
        """When a device should be free: the earliest expiry, or next cleanup of an expired one."""
        now = time.time()
        timed = [
            now + self._cleanup_wait(r.device_id) if r.is_expired else r.expires_at
            for r in self._reservations.values() if r.expires_at is not None
        ]
        return min(timed) if timed else None
