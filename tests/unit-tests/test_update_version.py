"""`scripts/update_version.sh` on a small copy of the repository, and the paths of `make lint-fix` (FS-24a).

The script updates VERSION, `frontend/package.json` and the root package of
`frontend/package-lock.json`, renames the versioned API documents, and stops with an error if a
file does not have the new version.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "update_version.sh"
# The names are built here: test_docs_version.py finds a literal name of a different version.
OLD, NEW = "1.2.3", "1.3.0"


def _lock(root_version: str) -> str:
    lock = {
        "name": "wi-lab-frontend",
        "version": root_version,
        "lockfileVersion": 3,
        "requires": True,
        "packages": {
            "": {"name": "wi-lab-frontend", "version": root_version},
            # A dependency with the same version as the project must not change.
            "node_modules/some-lib": {"version": "1.2.3"},
        },
    }
    return json.dumps(lock, indent=2) + "\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts" / "update_version.sh")
    (tmp_path / "VERSION").write_text("1.2.3\n")
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend" / "package.json").write_text('{\n  "name": "wi-lab-frontend",\n  "version": "1.2.3"\n}\n')
    (tmp_path / "frontend" / "package-lock.json").write_text(_lock("1.2.3"))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / f"api-{OLD}.md").write_text("# API\n")
    (tmp_path / "docs" / f"api-client-guide-{OLD}.md").write_text(f"See [api-{OLD}.md](api-{OLD}.md).\n")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def _bump(repo: Path, version: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(repo / "scripts" / "update_version.sh"), "--bump-to", version],
        cwd=repo, capture_output=True, text=True, check=False,
    )


def test_bump_updates_every_file(repo: Path) -> None:
    result = _bump(repo, "1.3.0")
    assert result.returncode == 0, result.stderr
    assert (repo / "VERSION").read_text().strip() == "1.3.0"
    assert json.loads((repo / "frontend" / "package.json").read_text())["version"] == "1.3.0"
    lock = json.loads((repo / "frontend" / "package-lock.json").read_text())
    assert lock["version"] == "1.3.0"
    assert lock["packages"][""]["version"] == "1.3.0"
    assert lock["packages"]["node_modules/some-lib"]["version"] == "1.2.3"
    assert (repo / "docs" / f"api-{NEW}.md").is_file()
    assert f"api-{NEW}.md" in (repo / "docs" / f"api-client-guide-{NEW}.md").read_text()


def test_bump_stops_if_a_file_does_not_have_the_new_version(repo: Path) -> None:
    # package.json has a version that the script does not expect: sed finds nothing.
    (repo / "frontend" / "package.json").write_text('{\n  "version": "1.2.2"\n}\n')
    result = _bump(repo, "1.3.0")
    assert result.returncode == 1
    assert "package.json has '1.2.2'" in result.stderr
    assert "Aligned versions" not in result.stdout
    # Nothing was changed: the check runs before each write, so a second run is possible.
    assert (repo / "VERSION").read_text().strip() == OLD
    assert (repo / "docs" / f"api-{OLD}.md").is_file()
    assert f'"version": "{OLD}"' in (repo / "frontend" / "package-lock.json").read_text()


def test_lint_fix_examines_the_same_paths_as_lint() -> None:
    """`make lint-fix` corrects what `make lint` finds: the same paths (FS-24a)."""
    makefile = (ROOT / "Makefile").read_text()

    def paths(target: str, command: str) -> list[str]:
        block = makefile.split(f"\n{target}: ", 1)[1].split("\n\n", 1)[0]
        line = next(line for line in block.splitlines() if f"bin/ruff {command} " in line)
        return [word for word in line.split() if word.endswith("/") or word.endswith(".py")]

    assert paths("lint", "check") == paths("lint-fix", "check") == paths("lint-fix", "format")
