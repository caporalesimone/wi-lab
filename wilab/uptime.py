"""When the service started, for the uptime in `GET /status`.

The uptime uses the monotonic clock: a step of the wall clock (NTP, a resumed VM)
does not change it. `started_at` is the wall-clock time of the start, shown to
API clients only.
"""

import time

_started_monotonic = time.monotonic()
_started_at = time.time()


def mark_started() -> None:
    """Set the start to now. The service calls it when it starts."""
    global _started_monotonic, _started_at
    _started_monotonic = time.monotonic()
    _started_at = time.time()


def uptime_seconds() -> int:
    """Seconds since the service started."""
    return int(time.monotonic() - _started_monotonic)


def started_at() -> float:
    """Wall-clock time (epoch seconds) of the start of the service."""
    return _started_at
