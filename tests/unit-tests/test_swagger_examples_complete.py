"""Every Swagger example shows every field, also the optional ones (4.1.0 rule).

An API client reads the examples to know which data it can send and which data it gets.
A request body example must contain each field of its schema, with null or the default when the
field is optional. A response example must contain each field that the server sends: only the
fields that the server leaves out on purpose are exceptions (see `_SENT_ONLY_SOMETIMES`).
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from wilab.api import create_app

# Fields that the server sends only in some answers, so a complete example can omit them.
_SENT_ONLY_SOMETIMES = {
    "captive_authorized",   # only when the access point has a captive portal
    "next_available_at",    # only with the error code 1005
    "next_available_in",    # only with the error code 1005
    "ended_reason",         # only with the error code 1014
}


@pytest.fixture
def spec() -> dict[str, Any]:
    # Function scope: the autouse fixtures that select the test configuration must run first.
    return TestClient(create_app()).get("/openapi.json").json()


def _resolve(schemas: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in schema:
        schema = schemas[schema["$ref"].rsplit("/", 1)[-1]]
    for option in schema.get("anyOf", []):
        if option.get("type") != "null":
            return _resolve(schemas, option)
    return schema


def _missing(schemas: dict[str, Any], schema: dict[str, Any], value: Any, path: str = "") -> list[str]:
    """The paths of the fields of `schema` that `value` does not contain."""
    schema = _resolve(schemas, schema)
    out: list[str] = []
    if "properties" in schema and isinstance(value, dict):
        for name, sub in schema["properties"].items():
            if name not in value:
                out.append(path + name)
            else:
                out += _missing(schemas, sub, value[name], f"{path}{name}.")
    elif "items" in schema and isinstance(value, list):
        for item in value:
            out += _missing(schemas, schema["items"], item, f"{path}[].")
    return out


def _examples(media: dict[str, Any]) -> dict[str, Any]:
    examples = {name: ex.get("value") for name, ex in (media.get("examples") or {}).items()}
    if "example" in media:
        examples["example"] = media["example"]
    return examples


def _operations(spec: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(f"{method.upper()} {path}", op) for path, item in spec["paths"].items() for method, op in item.items()]


def test_every_request_body_has_an_example_with_every_field(spec: dict[str, Any]) -> None:
    schemas = spec["components"]["schemas"]
    problems = []
    for name, op in _operations(spec):
        media = op.get("requestBody", {}).get("content", {}).get("application/json")
        if media is None:
            continue
        examples = _examples(media)
        if not examples:
            problems.append(f"{name}: no example")
        for example, value in examples.items():
            missing = _missing(schemas, media["schema"], value)
            if missing:
                problems.append(f"{name} [{example}]: {missing}")
    assert problems == []


def test_every_response_example_has_every_field_the_server_sends(spec: dict[str, Any]) -> None:
    schemas = spec["components"]["schemas"]
    problems = []
    for name, op in _operations(spec):
        for code, response in op["responses"].items():
            media = response.get("content", {}).get("application/json")
            if media is None:
                continue
            for example, value in _examples(media).items():
                missing = [
                    path for path in _missing(schemas, media["schema"], value)
                    if path.rsplit(".", 1)[-1] not in _SENT_ONLY_SOMETIMES
                ]
                if missing:
                    problems.append(f"{name} {code} [{example}]: {missing}")
    assert problems == []


def test_the_check_finds_a_missing_optional_field() -> None:
    schemas = {"Radio": {"properties": {"band": {"type": "string"}, "hidden": {"type": "boolean"}}}}
    body = {"properties": {"radio": {"$ref": "#/components/schemas/Radio"}}}
    assert _missing(schemas, body, {"radio": {"band": "5ghz"}}) == ["radio.hidden"]
    assert _missing(schemas, body, {"radio": {"band": "5ghz", "hidden": False}}) == []
