"""The repository has no CI until 5.0.0 (release plan): no workflow can start a run."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_there_is_no_workflow():
    assert not (ROOT / ".github" / "workflows").exists()
