"""`docs/api.md` agrees with the OpenAPI schema (the input reference of each operation).

The document is written by hand, for people. This test checks the facts that the schema also
knows: each operation has a section, each input (path, query, header, body field) has a row,
and the requirement, the default and the permitted values agree. The Rules column is free text.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from wilab.api import create_app

API_MD = Path(__file__).resolve().parents[2] / "docs" / "api.md"
_HEADER = "| Field | Location | Type and values | Required | Default | Rules |"


@pytest.fixture
def spec() -> dict[str, Any]:
    # Function scope: the autouse fixtures that select the test configuration must run first.
    return TestClient(create_app()).get("/openapi.json").json()


def _sections() -> dict[str, dict[str, Any]]:
    """For each `### `operation_id`` section: its first line and its table rows by field."""
    sections: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    for line in API_MD.read_text().splitlines():
        heading = re.fullmatch(r"### `(\w+)`", line)
        if heading:
            current = sections.setdefault(heading.group(1), {"text": [], "rows": {}})
            continue
        if line.startswith("## "):
            current = None
        if current is None:
            continue
        current["text"].append(line)
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("| `") and len(cells) == 6:
            name = cells[0].strip("`")
            assert name not in current["rows"], f"two rows for {name}"
            current["rows"][name] = dict(zip(("location", "values", "required", "default", "rules"), cells[1:], strict=True))
    return sections


def _resolve(schemas: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in schema:
        own = {key: value for key, value in schema.items() if key != "$ref"}   # a default next to $ref
        schema = {**schemas[schema["$ref"].rsplit("/", 1)[-1]], **own}
    options = [option for option in schema.get("anyOf", []) if option.get("type") != "null"]
    if len(options) == 1:
        merged = {**_resolve(schemas, options[0]), "nullable": True}
        if "default" in schema:
            merged["default"] = schema["default"]
        return merged
    return schema


def _inputs(spec: dict[str, Any], op: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Each input of the operation: location, required, and its schema."""
    schemas = spec["components"]["schemas"]
    inputs = {
        p["name"]: {"location": p["in"], "required": bool(p.get("required")), "schema": _resolve(schemas, p["schema"])}
        for p in op.get("parameters", [])
    }

    def walk(schema: dict[str, Any], prefix: str) -> None:
        for name, sub in schema.get("properties", {}).items():
            field = _resolve(schemas, sub)
            inputs[prefix + name] = {
                "location": "body", "required": name in schema.get("required", []), "schema": field,
            }
            if "properties" in field:
                walk(field, f"{prefix}{name}.")

    body = op.get("requestBody", {}).get("content", {}).get("application/json")
    if body is not None:
        walk(_resolve(schemas, body["schema"]), "")
    return inputs


def _number(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else str(value)


def _operations(spec: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    return {
        op["operationId"]: (f"{method.upper()} {path.removeprefix('/api/v2')}", op)
        for path, item in spec["paths"].items() for method, op in item.items()
    }


def test_each_operation_has_one_section(spec: dict[str, Any]) -> None:
    assert sorted(_sections()) == sorted(_operations(spec))


def test_each_section_names_its_method_and_path(spec: dict[str, Any]) -> None:
    sections = _sections()
    for operation_id, (method_path, _op) in _operations(spec).items():
        assert f"`{method_path}`" in "\n".join(sections[operation_id]["text"]), operation_id


def test_each_input_has_a_row_that_agrees_with_the_schema(spec: dict[str, Any]) -> None:
    sections = _sections()
    problems: list[str] = []
    for operation_id, (_method_path, op) in _operations(spec).items():
        rows = sections[operation_id]["rows"]
        inputs = _inputs(spec, op)
        text = "\n".join(sections[operation_id]["text"])
        if not inputs:
            if "No parameters." not in text:
                problems.append(f"{operation_id}: no inputs, but no 'No parameters.'")
            continue
        if _HEADER not in text:
            problems.append(f"{operation_id}: the table header is not the standard one")
        if sorted(rows) != sorted(inputs):
            problems.append(f"{operation_id}: rows {sorted(rows)} != inputs {sorted(inputs)}")
            continue
        for name, item in inputs.items():
            row, schema = rows[name], item["schema"]
            where = f"{operation_id}.{name}"
            if row["location"] != item["location"]:
                problems.append(f"{where}: location {row['location']} != {item['location']}")
            if item["required"] != (row["required"] == "yes") or row["required"] not in ("yes", "no", "conditional"):
                problems.append(f"{where}: required '{row['required']}', schema {item['required']}")
            if item["required"]:
                expected_default = "—"
                ok = row["default"] == expected_default
            elif "default" in schema:
                default = schema["default"]
                expected_default = f"`{default}`" if isinstance(default, str) else f"`{json.dumps(default)}`"
                ok = row["default"] == expected_default
            else:
                expected_default = "`null` ..."
                ok = row["default"].startswith("`null`")
            if not ok:
                problems.append(f"{where}: default '{row['default']}', expected {expected_default}")
            for value in schema.get("enum", []):
                if f"`{value}`" not in row["values"]:
                    problems.append(f"{where}: value `{value}` missing")
            for bound in ("minimum", "maximum"):
                if bound in schema and f"`{_number(schema[bound])}`" not in row["values"]:
                    problems.append(f"{where}: {bound} {_number(schema[bound])} missing")
            if schema.get("nullable") and "null" not in row["values"]:
                problems.append(f"{where}: null is accepted but not in the values")
    assert problems == []
