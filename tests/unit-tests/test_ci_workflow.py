"""The CI is disabled until 5.0.0 (release plan): nothing in the workflow can run."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml"


def test_ci_is_disabled_and_marked_for_refactoring():
    text = WORKFLOW.read_text()
    assert "CI DISABLED - REFACTORING NEEDED" in text
    # Only comments: no trigger, no job.
    assert yaml.safe_load(text) is None
    assert all(not line or line.startswith("#") for line in text.splitlines())


def test_the_old_workflow_is_kept_as_the_starting_point():
    text = WORKFLOW.read_text()
    old = "\n".join(line[2:] if line.startswith("# ") else "" for line in text.splitlines())
    assert "make test-local" in old and "scripts/export_api_docs.py" in old and "npm run build:prod" in old
