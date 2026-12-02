"""The two formats of a time in the API (RV-09): `YYYY-MM-DDTHH:MM:SSZ`, in UTC, whole seconds.

The rule is in docs/architecture.md, section "Times in the API". Each time that the API sends
goes through one of these two functions; no other code formats a time for the API.

- `utc_timestamp`: an event that occurred (a check, a restart, the start of the service).
  The fraction of a second is removed: the time is never later than the event.
- `utc_deadline`: a time in the future that an API client can wait for (an expiry, the time
  when a budget or an antenna is free). The time goes up to the next whole second: an API
  client that waits until it is never early.
"""

import math
from datetime import UTC, datetime

_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_timestamp(epoch: float | None) -> str | None:
    """An event in Unix seconds as `YYYY-MM-DDTHH:MM:SSZ`, rounded down; None stays None."""
    if epoch is None:
        return None
    return datetime.fromtimestamp(math.floor(epoch), tz=UTC).strftime(_FORMAT)


def utc_deadline(epoch: float | None) -> str | None:
    """A deadline in Unix seconds as `YYYY-MM-DDTHH:MM:SSZ`, rounded up; None stays None."""
    if epoch is None:
        return None
    return datetime.fromtimestamp(math.ceil(epoch), tz=UTC).strftime(_FORMAT)
