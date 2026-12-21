"""The versioned API documents are in `docs/api/<version>/`, with the version in their file names.

Each version has a folder `docs/api/<version>/` with `api-<version>.md` (the API reference),
`api-client-guide-<version>.md` (the API client guide) and `changelog-api.md` (the changes of the
API since the previous version, for the developers of the API clients). The first folder (4.1.1)
has no `changelog-api.md`. The folder of the current version (`VERSION`) is the live one. The
folders of the previous versions do not change.

`scripts/update_version.sh` makes the folder of the new version and updates the references; this
test finds what it did not do.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text().strip()
API_DIR = ROOT / "docs" / "api"
DOCS = ("api", "api-client-guide")
CHANGELOG_API = "changelog-api.md"

_VERSIONED = re.compile(r"(?<![\w-])(api|api-client-guide)-(\d+\.\d+\.\d+)\.md")
_FOLDER = re.compile(r"(?<![\w-])api/(\d+\.\d+\.\d+)/")
_REMOVED = re.compile(
    r"ap-creation-procedure\.md|api-getting-started|(?<![\w/-])api\.md|docs/api\.md"
    r"|docs/(api|api-client-guide)-\d+\.\d+\.\d+\.md"
)
_SCANNED_SUFFIXES = {".md", ".py", ".sh", ".ts", ".vue", ".js", ".yaml", ".yml", ".txt"}
_SKIPPED_DIRS = {".git", ".venv", "node_modules", "dist", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
_SERIES = re.compile(r"\d+\.x")


def _key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _folders() -> list[str]:
    return sorted((path.name for path in API_DIR.iterdir() if path.is_dir()), key=_key)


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


def _kind(path: Path) -> str:
    """How the references of a file are checked.

    - "frozen": the folder of a previous version, and the changelog of the API (it names the previous
      version). Not checked.
    - "history": the changelog and the documents of the completed activities (`docs/<N>.x/`). They
      name the version of their time: it must have a folder.
    - "current": each other file. It names the current version only.
    """
    relative = path.relative_to(ROOT).parts
    if relative[:2] == ("docs", "api"):
        frozen = len(relative) > 3 and (relative[2] != VERSION or relative[3] == CHANGELOG_API)
        return "frozen" if frozen else "current"
    if relative == ("CHANGELOG.md",) or (len(relative) > 2 and relative[0] == "docs" and _SERIES.fullmatch(relative[1])):
        return "history"
    return "current"


def test_version_is_semantic() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION), VERSION


def test_each_versioned_document_exists_for_the_current_version() -> None:
    missing = [doc for doc in DOCS if not (API_DIR / VERSION / f"{doc}-{VERSION}.md").is_file()]
    assert missing == [], f"no docs/api/{VERSION}/<doc>-{VERSION}.md for {missing}"


def test_each_folder_holds_the_documents_of_its_version() -> None:
    problems = []
    for folder in _folders():
        assert re.fullmatch(r"\d+\.\d+\.\d+", folder), f"docs/api/{folder} is not a version"
        expected = {f"{doc}-{folder}.md" for doc in DOCS}
        if folder != _folders()[0]:
            expected.add(CHANGELOG_API)
        present = {path.name for path in (API_DIR / folder).iterdir()}
        if present != expected:
            problems.append(f"docs/api/{folder}: missing {sorted(expected - present)}, extra {sorted(present - expected)}")
    assert problems == []


def test_no_folder_of_a_later_version() -> None:
    assert [folder for folder in _folders() if _key(folder) > _key(VERSION)] == []


def test_no_versioned_document_outside_docs_api() -> None:
    misplaced = [
        str(path.relative_to(ROOT)) for path in (ROOT / "docs").rglob("*.md")
        if _VERSIONED.fullmatch(path.name) and API_DIR not in path.parents
    ]
    assert misplaced == []


def test_each_reference_names_the_correct_version() -> None:
    folders = set(_folders())
    problems = []
    for path in _scanned_files():
        kind = _kind(path)
        if kind == "frozen":
            continue
        for number, line in enumerate(_text(path).splitlines(), start=1):
            where = f"{path.relative_to(ROOT)}:{number}"
            versions = [match.group(2) for match in _VERSIONED.finditer(line)]
            versions += [match.group(1) for match in _FOLDER.finditer(line)]
            if kind == "current":
                problems += [f"{where}: {version}, not {VERSION}" for version in versions if version != VERSION]
                problems += [f"{where}: removed document {match.group(0)}" for match in _REMOVED.finditer(line)]
            elif path != ROOT / "CHANGELOG.md":
                problems += [f"{where}: no folder docs/api/{version}" for version in versions if version not in folders]
    assert problems == []


def test_the_title_of_each_guide_names_its_version() -> None:
    for folder in sorted(p for p in API_DIR.iterdir() if p.is_dir()):
        guide = folder / f"api-client-guide-{folder.name}.md"
        first = guide.read_text().splitlines()[0]
        assert first == f"# API client guide ({folder.name})", f"{guide}: {first}"


def test_the_guide_names_no_previous_version_as_the_current_one() -> None:
    guide = (API_DIR / VERSION / f"api-client-guide-{VERSION}.md").read_text()
    stale = [m.group(0) for m in re.finditer(r"\b[Ii]n (\d+\.\d+\.\d+)\b", guide) if m.group(1) != VERSION]
    assert stale == [], stale
