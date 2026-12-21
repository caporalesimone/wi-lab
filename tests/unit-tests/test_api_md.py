"""`docs/api/<version>/api-<version>.md` agrees with the OpenAPI schema (the inputs and the answers of each operation).

The document is written by hand, for people. This test checks the facts that the schema also
knows: each operation has a section, each input (path, query, header, body field) has a row,
and the requirement, the default and the permitted values agree. Each field of each successful
answer has a row, or the section links an operation that gives the same object; the type, the
values, the limits and `null` agree. The Rules and Meaning columns are free text.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from wilab.api import create_app

_ROOT = Path(__file__).resolve().parents[2]
_VERSION = (_ROOT / "VERSION").read_text().strip()
API_MD = _ROOT / "docs" / "api" / _VERSION / f"api-{_VERSION}.md"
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
            current = sections.setdefault(heading.group(1), {"text": [], "rows": {}, "answers": {}})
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
        elif line.startswith("| `") and len(cells) == 3:
            name = cells[0].strip("`")
            assert name not in current["answers"], f"two answer rows for {name}"
            current["answers"][name] = {"values": cells[1], "meaning": cells[2]}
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


# ---------------------------------------------------------------------------
# Answers: each field of each successful answer (2xx) has a row.
# ---------------------------------------------------------------------------

_ANSWER_HEADER = "| Field | Type and values | Meaning |"
# "the same object as in [`op`]" or "the same object as `field` of [`op`]".
_SAME_AS = re.compile(r"same object as (?:in |`([\w.\[\]]+)` of )\[`(\w+)`\]")


def _answer_fields(spec: dict[str, Any], op: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Each field of the successful answers, by its path (`a.b`, `a[].b`, `[].b` for a root array)."""
    schemas = spec["components"]["schemas"]
    fields: dict[str, dict[str, Any]] = {}

    def walk(schema: dict[str, Any], prefix: str) -> None:
        for name, sub in schema.get("properties", {}).items():
            field = _resolve(schemas, sub)
            fields[prefix + name] = field
            if "properties" in field:
                walk(field, f"{prefix}{name}.")
            elif field.get("type") == "array":
                item = _resolve(schemas, field["items"])
                if "properties" in item:
                    walk(item, f"{prefix}{name}[].")

    for code, answer in op["responses"].items():
        body = answer.get("content", {}).get("application/json")
        if not code.startswith("2") or body is None or "schema" not in body:
            continue
        root = _resolve(schemas, body["schema"])
        if root.get("type") == "array":
            walk(_resolve(schemas, root["items"]), "[].")
        else:
            walk(root, "")
    return fields


def _success_codes(op: dict[str, Any]) -> list[str]:
    return [code for code in op["responses"] if code.startswith("2")]


def _free_objects(fields: dict[str, dict[str, Any]]) -> list[str]:
    """Fields that are an object without a schema of their fields (`checks` of the status)."""
    return [name for name, schema in fields.items() if schema.get("type") == "object" and "properties" not in schema]


def _type_word(schema: dict[str, Any]) -> str | None:
    if "enum" in schema:
        return None
    if "properties" in schema:
        return "object"
    return schema.get("type")


def test_each_success_code_is_documented(spec: dict[str, Any]) -> None:
    sections = _sections()
    problems = [
        f"{operation_id}: no '**Answer `{code}`' for {code}"
        for operation_id, (_method_path, op) in _operations(spec).items()
        for code in _success_codes(op)
        if f"**Answer `{code}`" not in "\n".join(sections[operation_id]["text"])
    ]
    assert problems == []


def test_each_answer_field_has_a_row_that_agrees_with_the_schema(spec: dict[str, Any]) -> None:
    sections = _sections()
    operations = _operations(spec)
    problems: list[str] = []
    for operation_id, (_method_path, op) in operations.items():
        fields = _answer_fields(spec, op)
        section = sections[operation_id]
        rows = section["answers"]
        text = " ".join(section["text"])
        same = _SAME_AS.search(text)
        if not rows:
            if same is None:
                problems.append(f"{operation_id}: no answer table and no link to the same object")
                continue
            field, other = same.groups()
            if other not in operations:
                problems.append(f"{operation_id}: links {other}, which is not an operation")
                continue
            reference = _answer_fields(spec, operations[other][1])
            if field is not None:
                reference = {
                    name.removeprefix(f"{field}."): schema
                    for name, schema in reference.items() if name.startswith(f"{field}.")
                }
            if fields != reference:
                problems.append(f"{operation_id}: the answer is not the same object as in {other}")
            if not sections[other]["answers"]:
                problems.append(f"{operation_id}: links {other}, which has no answer table")
            continue
        if _ANSWER_HEADER not in "\n".join(section["text"]):
            problems.append(f"{operation_id}: the answer table header is not the standard one")
        free = _free_objects(fields)
        extra = [
            name for name in set(rows) - set(fields)
            if not any(name.startswith(f"{parent}.") for parent in free)
        ]
        missing = set(fields) - set(rows)
        if extra or missing:
            problems.append(f"{operation_id}: rows not in the schema {sorted(extra)}, fields without a row {sorted(missing)}")
            continue
        for name, schema in fields.items():
            values, where = rows[name]["values"], f"{operation_id}.{name}"
            word = _type_word(schema)
            if word is not None and word not in values:
                problems.append(f"{where}: type {word} not in '{values}'")
            for value in schema.get("enum", []):
                if f"`{value}`" not in values:
                    problems.append(f"{where}: value `{value}` missing")
            for bound in ("minimum", "maximum"):
                if bound in schema and f"`{_number(schema[bound])}`" not in values:
                    problems.append(f"{where}: {bound} {_number(schema[bound])} missing")
            if bool(schema.get("nullable")) != ("`null`" in values):
                problems.append(f"{where}: nullable {bool(schema.get('nullable'))}, values '{values}'")
            if not rows[name]["meaning"]:
                problems.append(f"{where}: no meaning")
    assert problems == []
