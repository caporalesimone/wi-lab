"""The installer stage 03-config: a config.yaml that is not valid YAML stops the installation at the start."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "install/01-preconditions/03-config.sh"

BROKEN_INDENT = (
    "auth_token: private-token\n"
    "watchdog:\n"
    "  ap_restores:   {limit: 3, window_minutes: 60}\n"
    "  dhcp_restarts: {limit: 3, window_minutes: 60}\n"
    "    mt7921u:\n"
    "      ap_restores: {limit: 5}\n"
)


def _run(tmp_path: Path, config_text: str) -> subprocess.CompletedProcess[str]:
    for name in ("main.py", "requirements.txt"):
        shutil.copy(ROOT / name, tmp_path / name)
    (tmp_path / "config.yaml").write_text(config_text)
    env = {
        "PATH": "/usr/bin:/bin",
        "WILAB_DIR": str(tmp_path),
    }
    return subprocess.run(["bash", str(STAGE)], env=env, capture_output=True, text=True, timeout=30)


def test_the_example_config_passes(tmp_path: Path) -> None:
    result = _run(tmp_path, (ROOT / "config.example.yaml").read_text())
    assert result.returncode == 0, result.stdout + result.stderr
    assert "config.yaml is valid YAML" in result.stdout


def test_a_wrong_indentation_stops_with_the_position(tmp_path: Path) -> None:
    result = _run(tmp_path, BROKEN_INDENT)
    assert result.returncode == 1
    assert "not valid YAML: line 5, column 5: expected <block end>" in result.stdout
    assert "private-token" not in result.stdout + result.stderr


@pytest.mark.parametrize("text", ["", "- a\n- b\n"])
def test_a_file_that_is_not_a_mapping_stops(tmp_path: Path, text: str) -> None:
    result = _run(tmp_path, text)
    assert result.returncode == 1
    assert "must be a YAML mapping" in result.stdout


def test_the_field_values_are_not_checked_here(tmp_path: Path) -> None:
    """Only the YAML syntax: the service checks each field when it starts."""
    result = _run(tmp_path, "api_port: not-a-number\n")
    assert result.returncode == 0


def test_the_installer_writes_no_state_file() -> None:
    """RV-16: the installer wrote `/tmp/wilab-setup-state.env` as root, and nothing read it."""
    sources = [Path("install.sh"), *Path("install").rglob("*.sh")]
    text = "\n".join(path.read_text() for path in sources)
    for name in ("state_set", "state_get", "state_has", "state_init", "wilab-setup-state", "WILAB_SETUP_STATE_FILE"):
        assert name not in text, name
