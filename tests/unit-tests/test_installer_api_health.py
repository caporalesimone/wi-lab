"""The installer test stage 03-api-health: GET /api/v2/status with `service.health` passes."""

import copy
import json
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from wilab.api.routes.status import router

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "install/03-tests/03-api-health.sh"
VENV = Path(sys.executable).parent.parent
TOKEN = "token-for-the-installer-test"


def _swagger_example() -> dict:
    """The example of the 200 answer of get_status, as Swagger shows it."""
    route = next(r for r in router.routes if getattr(r, "operation_id", None) == "get_status")
    examples = route.responses[200]["content"]["application/json"]["examples"]  # type: ignore[attr-defined]
    # A copy: a test changes it, and the example belongs to the router.
    return copy.deepcopy(next(iter(examples.values()))["value"])


@pytest.fixture
def server() -> Iterator[tuple[ThreadingHTTPServer, dict]]:
    answer: dict = {"code": 200, "body": _swagger_example()}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            ok = self.path == "/api/v2/status" and self.headers.get("Authorization") == f"Bearer {TOKEN}"
            code = answer["code"] if ok else 401
            data = json.dumps(answer["body"]).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd, answer
    httpd.shutdown()
    httpd.server_close()


def _run(tmp_path: Path, port: int) -> subprocess.CompletedProcess[str]:
    (tmp_path / "config.yaml").write_text(f"auth_token: {TOKEN}\napi_port: {port}\n")
    env = {
        "PATH": "/usr/bin:/bin",
        "WILAB_DIR": str(tmp_path),
        "VENV_PATH": str(VENV),
        "WILAB_API_TEST_RETRIES": "2",
        "WILAB_API_TEST_DELAY": "0",
    }
    return subprocess.run(["bash", str(STAGE)], env=env, capture_output=True, text=True, timeout=30)


def test_the_real_status_answer_passes(tmp_path: Path, server: tuple[ThreadingHTTPServer, dict]) -> None:
    httpd, _ = server
    result = _run(tmp_path, httpd.server_address[1])
    assert result.returncode == 0, result.stdout + result.stderr
    assert "service.health is good" in result.stdout
    assert TOKEN not in result.stdout + result.stderr


def test_degraded_also_passes(tmp_path: Path, server: tuple[ThreadingHTTPServer, dict]) -> None:
    httpd, answer = server
    answer["body"]["service"]["health"] = "degraded"
    assert _run(tmp_path, httpd.server_address[1]).returncode == 0


def test_a_200_without_service_health_fails(tmp_path: Path, server: tuple[ThreadingHTTPServer, dict]) -> None:
    httpd, answer = server
    answer["body"] = {"status": "ok"}
    result = _run(tmp_path, httpd.server_address[1])
    assert result.returncode == 1
    assert "HTTP 200 without service.health" in result.stdout


def test_an_error_answer_fails(tmp_path: Path, server: tuple[ThreadingHTTPServer, dict]) -> None:
    httpd, answer = server
    answer["code"] = 503
    result = _run(tmp_path, httpd.server_address[1])
    assert result.returncode == 1
    assert "last HTTP 503" in result.stdout


def test_the_token_is_not_in_the_arguments_of_curl(tmp_path: Path, server: tuple[ThreadingHTTPServer, dict]) -> None:
    """RV-18: `ps` showed the token while the test ran (`curl -H "Authorization: Bearer ..."`)."""
    httpd, _ = server
    real_curl = shutil.which("curl")
    assert real_curl is not None
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "curl-args.log"
    wrapper = bin_dir / "curl"
    wrapper.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\nexec "{real_curl}" "$@"\n')
    wrapper.chmod(0o755)
    (tmp_path / "config.yaml").write_text(f"auth_token: {TOKEN}\napi_port: {httpd.server_address[1]}\n")
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin", "WILAB_DIR": str(tmp_path), "VENV_PATH": str(VENV),
        "WILAB_API_TEST_RETRIES": "2", "WILAB_API_TEST_DELAY": "0",
    }
    result = subprocess.run(["bash", str(STAGE)], env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr   # the server still got the token
    assert log.read_text()
    assert TOKEN not in log.read_text()
