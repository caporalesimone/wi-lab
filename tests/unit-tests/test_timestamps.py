"""RV-09: each time in the API is `YYYY-MM-DDTHH:MM:SSZ`; events round down, deadlines round up."""

import pathlib
import re

import pytest

from wilab.timestamps import utc_deadline, utc_timestamp

_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_WILAB = pathlib.Path(__file__).resolve().parents[2] / "wilab"

# 2026-12-01T23:00:49Z
_SECOND = 1796166049


@pytest.mark.parametrize("fraction", [0.0, 0.000001, 0.062288, 0.5, 0.999999])
def test_an_event_rounds_down_to_the_second(fraction):
    assert utc_timestamp(_SECOND + fraction) == "2026-12-01T23:00:49Z"


def test_a_deadline_rounds_up_to_the_next_second():
    assert utc_deadline(_SECOND) == "2026-12-01T23:00:49Z"
    for fraction in (0.000001, 0.062288, 0.5, 0.999999):
        assert utc_deadline(_SECOND + fraction) == "2026-12-01T23:00:50Z"


def test_the_length_never_changes():
    """`isoformat()` removed the fraction only when it was 0: two lengths. Now one."""
    for epoch in (0, 1.5, _SECOND, _SECOND + 0.062288, 4102444799.9):
        for value in (utc_timestamp(epoch), utc_deadline(epoch)):
            assert value is not None and _FORMAT.match(value), value


def test_null_stays_null():
    assert utc_timestamp(None) is None and utc_deadline(None) is None


def test_no_other_module_formats_a_time():
    """Only wilab/timestamps.py formats a time for the API (docs/architecture.md, "Times in the API").

    The name of a hostapd debug report (`hostapd.py`) is a file name, not an API time.
    """
    pattern = re.compile(r"isoformat\(|fromtimestamp\(|strftime\(|gmtime\(")
    allowed = {("wifi/hostapd.py", 'stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())')}
    found = {
        (str(path.relative_to(_WILAB)), line.strip())
        for path in _WILAB.rglob("*.py") if path.name != "timestamps.py" or path.parent != _WILAB
        for line in path.read_text().splitlines() if pattern.search(line)
    }
    assert found <= allowed, found - allowed
