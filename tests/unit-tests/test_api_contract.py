"""The API contract of 4.1 is frozen: a change of it must be deliberate and visible.

The test compares the contract part of the OpenAPI schema with the snapshot in
`data/api-contract-4.1.json`: paths, methods, operation IDs, parameters, status
codes, and for each schema its fields, types, enums and required fields. Texts
(descriptions, summaries, examples) are not part of it: a documentation fix
never breaks this test.

After a deliberate change (a new version), make the snapshot again and commit it
with the change:

    WILAB_UPDATE_CONTRACT=1 .venv/bin/pytest tests/unit-tests/test_api_contract.py
"""

import json
import os
from pathlib import Path
from typing import Any

from wilab.api import create_app

SNAPSHOT = Path(__file__).parent / "data" / "api-contract-4.1.json"

# Keys of a JSON schema that are part of the contract; all others are texts.
_SCHEMA_KEYS = {
    "type", "enum", "const", "required", "properties", "items", "anyOf", "oneOf", "allOf",
    "$ref", "additionalProperties", "format", "minimum", "maximum", "minLength", "maxLength",
    "pattern", "default", "nullable",
}


def _schema(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key not in _SCHEMA_KEYS:
                continue
            if key == "properties":
                out[key] = {name: _schema(prop) for name, prop in sorted(value.items())}
            elif key == "required":
                out[key] = sorted(value)
            else:
                out[key] = _schema(value)
        return out
    if isinstance(node, list):
        return [_schema(item) for item in node]
    return node


def _media_schema(entry: dict[str, Any]) -> Any:
    return _schema(entry.get("content", {}).get("application/json", {}).get("schema"))


def contract(openapi: dict[str, Any]) -> dict[str, Any]:
    """The part of the OpenAPI schema that a client depends on."""
    operations: dict[str, Any] = {}
    for path, item in sorted(openapi["paths"].items()):
        for method, op in sorted(item.items()):
            operations[f"{method.upper()} {path}"] = {
                "operationId": op["operationId"],
                "security": bool(op.get("security")),
                "parameters": sorted(
                    (p["in"], p["name"], bool(p.get("required"))) for p in op.get("parameters", [])
                ),
                "requestBody": _media_schema(op["requestBody"]) if "requestBody" in op else None,
                "responses": {code: _media_schema(r) for code, r in sorted(op["responses"].items())},
            }
    schemas = {name: _schema(s) for name, s in sorted(openapi["components"]["schemas"].items())}
    # JSON round trip: tuples become lists, as in the stored snapshot.
    result: dict[str, Any] = json.loads(json.dumps({"operations": operations, "schemas": schemas}))
    return result


def test_the_api_contract_matches_the_frozen_snapshot():
    current = contract(create_app().openapi())
    if os.environ.get("WILAB_UPDATE_CONTRACT") == "1":
        SNAPSHOT.write_text(json.dumps(current, indent=1, sort_keys=True) + "\n")
    frozen = json.loads(SNAPSHOT.read_text())
    added = sorted(set(current["operations"]) - set(frozen["operations"]))
    removed = sorted(set(frozen["operations"]) - set(current["operations"]))
    assert not added and not removed, f"operations added: {added}; removed: {removed}"
    for name in frozen["operations"]:
        assert current["operations"][name] == frozen["operations"][name], f"operation changed: {name}"
    assert sorted(current["schemas"]) == sorted(frozen["schemas"]), "schemas added or removed"
    for name in frozen["schemas"]:
        assert current["schemas"][name] == frozen["schemas"][name], f"schema changed: {name}"


def test_the_contract_ignores_texts():
    """A description, a summary or an example never counts as a contract change."""
    openapi = create_app().openapi()
    before = contract(openapi)
    for item in openapi["paths"].values():
        for op in item.values():
            op["summary"] = op["description"] = "changed text"
    for schema in openapi["components"]["schemas"].values():
        schema["description"] = "changed text"
        for prop in schema.get("properties", {}).values():
            prop["description"] = "changed text"
    assert contract(openapi) == before
