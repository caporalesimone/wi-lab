"""The documents name only operations that exist, and never an operation that was removed."""

import re
from pathlib import Path

import pytest

from wilab.api import create_app

ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = sorted((ROOT / "docs").glob("*.md")) + [ROOT / "README.md", ROOT / "CLAUDE.md"]

# `METHOD /path` in backticks, with or without the /api/v2 prefix.
_OPERATION = re.compile(r"`(GET|POST|PUT|DELETE|PATCH) (/[^`\s]*)`")
# Routes of the captive portal page on the access point gateway: not the API.
_NOT_API = {("GET", "/"), ("POST", "/login")}
# Operations removed in 4.0.0 (CHANGELOG): a document must not tell a client to call them.
_REMOVED = re.compile(
    r"internet/(enable|disable)"
    r"|reservations/\{[a-z_]+\}/(network|txpower|internet)"
    r"|GET /monitoring|/api/v2/monitoring"
    r"|/api/v1/"
)


def _operations() -> set[tuple[str, str]]:
    paths = create_app().openapi()["paths"]
    return {(method.upper(), path.removeprefix("/api/v2")) for path, item in paths.items() for method in item}


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: p.name)
def test_every_operation_named_in_a_document_exists(document):
    operations = _operations()
    unknown = []
    for match in _OPERATION.finditer(document.read_text()):
        method, path = match[1], match[2].removeprefix("/api/v2").rstrip("/") or "/"
        if "..." in path or "…" in path or (method, path) in _NOT_API:
            continue   # a shortened path, or the captive portal
        path = path.replace("{id}", "{reservation_id}")
        if (method, path) not in operations:
            unknown.append(f"{method} {path}")
    assert not unknown, f"{document.name} names operations that do not exist: {unknown}"


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: p.name)
def test_no_document_names_a_removed_operation(document):
    found = [match[0] for match in _REMOVED.finditer(document.read_text())]
    assert not found, f"{document.name} names removed operations: {found}"


# The API clients of the e2e and long-run tests: they must call the 4.0 operations too.
CLIENTS = sorted((ROOT / "tests" / "e2e-tests").glob("*.py")) + sorted((ROOT / "tests" / "long-run").glob("*.py"))


@pytest.mark.parametrize("client", CLIENTS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_no_test_client_calls_a_removed_operation(client):
    """The long run of 2026-11-28 still called `internet/enable` and got 405 for 18 minutes."""
    found = [match[0] for match in _REMOVED.finditer(client.read_text())]
    assert not found, f"{client.name} calls removed operations: {found}"
