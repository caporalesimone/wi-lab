"""The installer stage 05: a warning when the host has no antenna with AP mode, never a stop."""

import subprocess
from pathlib import Path

import pytest

STAGE = Path("install/01-preconditions/05-network.sh").resolve()

IW_DEV = """phy#1
\tInterface wlxap
\t\ttype managed
phy#0
\tInterface wlpnoap
\t\ttype managed
"""

PHY_INFO_AP = """Wiphy phy1
\tSupported interface modes:
\t\t * IBSS
\t\t * managed
\t\t * AP
\t\t * monitor
\tBand 1:
"""

PHY_INFO_NO_AP = """Wiphy phy0
\tSupported interface modes:
\t\t * managed
\t\t * monitor
\tBand 1:
\t\t * AP
"""


def _fake_iw(tmp_path: Path, iw_dev: str) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "dev.txt").write_text(iw_dev)
    (tmp_path / "phy1.txt").write_text(PHY_INFO_AP)
    (tmp_path / "phy0.txt").write_text(PHY_INFO_NO_AP)
    iw = bin_dir / "iw"
    iw.write_text(
        "#!/bin/sh\n"
        f'if [ "$1" = dev ]; then cat "{tmp_path}/dev.txt"; exit 0; fi\n'
        f'if [ "$1" = phy ]; then cat "{tmp_path}/$2.txt"; exit 0; fi\n'
        "exit 1\n"
    )
    iw.chmod(0o755)
    return bin_dir


def _run(tmp_path: Path, iw_dev: str) -> subprocess.CompletedProcess[str]:
    bin_dir = _fake_iw(tmp_path, iw_dev)
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "WILAB_SETUP_STATE_FILE": str(tmp_path / "state.env"),
    }
    return subprocess.run(
        ["bash", str(STAGE)], env=env, input="\n", capture_output=True, text=True, timeout=10
    )


def test_finds_only_the_antennas_with_ap_mode(tmp_path: Path) -> None:
    result = _run(tmp_path, IW_DEV)
    assert result.returncode == 0
    assert "Wi-Fi antennas with AP mode: wlxap" in result.stdout
    assert "wlpnoap" not in result.stdout
    assert "Press Enter" not in result.stdout
    assert "WIFI_ANTENNAS_FOUND=1" in (tmp_path / "state.env").read_text()


@pytest.mark.parametrize("iw_dev", ["", "phy#0\n\tInterface wlpnoap\n"])
def test_no_antenna_warns_and_waits_for_a_key(tmp_path: Path, iw_dev: str) -> None:
    result = _run(tmp_path, iw_dev)
    assert result.returncode == 0
    assert "no Wi-Fi antenna with AP mode" in result.stdout
    assert "Press Enter to continue" in result.stdout
    assert "WIFI_ANTENNAS_FOUND=0" in (tmp_path / "state.env").read_text()


def test_no_input_does_not_stop_the_installation(tmp_path: Path) -> None:
    bin_dir = _fake_iw(tmp_path, "")
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "WILAB_SETUP_STATE_FILE": str(tmp_path / "state.env")}
    result = subprocess.run(
        ["bash", str(STAGE)], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0


def test_the_stage_does_not_read_config_yaml() -> None:
    assert "$WILAB_DIR/config.yaml" not in STAGE.read_text()
