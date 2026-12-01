"""KEEPALIVE: the server keeps an idle HTTP connection longer than the polling interval of a client."""

import ast
from pathlib import Path

import main

MAIN = Path(__file__).resolve().parents[2] / "main.py"


def test_uvicorn_gets_the_keep_alive_of_the_service() -> None:
    tree = ast.parse(MAIN.read_text())
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run" and getattr(node.func.value, "id", None) == "uvicorn"
    ]
    assert len(calls) == 1
    keywords = {kw.arg: kw.value for kw in calls[0].keywords}
    value = keywords["timeout_keep_alive"]
    assert isinstance(value, ast.Name) and value.id == "KEEP_ALIVE_SECONDS"


def test_keep_alive_is_longer_than_the_polling_intervals() -> None:
    # The client guide recommends polls each 1 s to 30 s: the keep-alive must be longer; the default of uvicorn (5 s) was the
    # interval of a client, and a reuse at the moment of the close failed.
    assert main.KEEP_ALIVE_SECONDS > 30
