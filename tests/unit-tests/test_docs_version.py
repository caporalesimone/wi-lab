"""The versioned API documents have the version of `VERSION` in their file names.

`docs/api-<version>.md` (the API reference) and `docs/api-client-guide-<version>.md` (the API client
guide) must exist for the current version, and only for it. Each reference to them in the
repository names the current version. `scripts/update_version.sh` renames the files and updates
the references; this test finds what it did not do.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text().strip()
DOCS = ("api", "api-client-guide")

_VERSIONED = re.compile(r"(?<![\w-])(api|api-client-guide)-(\d+\.\d+\.\d+)\.md")
_REMOVED = re.compile(r"ap-creation-procedure\.md|api-getting-started|(?<![\w/-])api\.md|docs/api\.md")
_SCANNED_SUFFIXES = {".md", ".py", ".sh", ".ts", ".vue", ".js", ".yaml", ".yml", ".txt"}
_SKIPPED_DIRS = {".git", ".venv", "node_modules", "dist", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def _scanned_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if any(part in _SKIPPED_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.is_file() and path.suffix in _SCANNED_SUFFIXES and path != Path(__file__).resolve():
            files.append(path)
    return files


def _text(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path == ROOT / "CHANGELOG.md":
        # Only the section of the current version: the other versions name the files of their time.
        section = re.search(rf"(?ms)^## \[{re.escape(VERSION)}\].*?(?=^## \[|\Z)", text)
        return section.group(0) if section else ""
    return text


def _tells_history(path: Path) -> bool:
    """The changelog and the activities of a release can name the documents that a release removed."""
    relative = path.relative_to(ROOT).parts
    return relative == ("CHANGELOG.md",) or (len(relative) > 2 and relative[0] == "docs" and relative[2] == "activities")


def test_version_is_semantic() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION), VERSION


def test_each_versioned_document_exists_for_the_current_version() -> None:
    missing = [doc for doc in DOCS if not (ROOT / "docs" / f"{doc}-{VERSION}.md").is_file()]
    assert missing == [], f"no docs/<doc>-{VERSION}.md for {missing}"


def test_no_versioned_document_of_a_different_version() -> None:
    others = [
        path.name for path in (ROOT / "docs").glob("*.md")
        if (match := _VERSIONED.fullmatch(path.name)) and match.group(2) != VERSION
    ]
    assert others == []


def test_each_reference_names_the_current_version() -> None:
    problems = []
    for path in _scanned_files():
        for number, line in enumerate(_text(path).splitlines(), start=1):
            where = f"{path.relative_to(ROOT)}:{number}"
            problems += [
                f"{where}: {match.group(0)}" for match in _VERSIONED.finditer(line) if match.group(2) != VERSION
            ]
            if not _tells_history(path):
                problems += [f"{where}: removed document {match.group(0)}" for match in _REMOVED.finditer(line)]
    assert problems == []
