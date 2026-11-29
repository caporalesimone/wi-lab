"""The repository has no CI until 5.0.0 (release plan): no workflow can start a run."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TODO = ROOT / "TODOs" / "infrastructure" / "ci-cd" / "ci.md"


def test_there_is_no_workflow():
    assert not (ROOT / ".github" / "workflows").exists()


def test_the_old_workflow_is_kept_in_the_todo_as_an_example():
    text = TODO.read_text()
    example = text.split("```yaml\n", 1)[1].split("```", 1)[0]
    workflow = yaml.safe_load(example)
    assert set(workflow["jobs"]) == {"backend", "frontend"}
    assert "make test-local" in example and "npm run build:prod" in example
