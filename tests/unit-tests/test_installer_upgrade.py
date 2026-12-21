"""RV-17: a second run of the installer is an upgrade (packages of requirements.lock, restart)."""

import shutil
import subprocess
from pathlib import Path

VENV_STAGE = Path("install/02-install-stages/01-venv.sh").resolve()
START_STAGE = Path("install/03-tests/01-service-start.sh").resolve()
COMMON = Path("install/common.sh").resolve()


def _script(path: Path, body: str) -> None:
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


def _venv_run(tmp_path: Path, *, pip_works: bool, answer: str) -> tuple[subprocess.CompletedProcess[str], str]:
    log = tmp_path / "calls.log"
    venv = tmp_path / "venv"
    (venv / "bin").mkdir(parents=True)
    fake_pip = f'echo "pip $*" >> "{log}"\n'
    if pip_works:
        _script(venv / "bin" / "pip", fake_pip)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    # python3 -m venv DIR: makes DIR/bin/pip that works.
    _script(bin_dir / "python3", f'echo "python3 $*" >> "{log}"\nmkdir -p "$3/bin"\n'
            f"printf '#!/bin/sh\\n{fake_pip}' > \"$3/bin/pip\"\nchmod +x \"$3/bin/pip\"\n")
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "VENV_PATH": str(venv), "WILAB_DIR": str(tmp_path)}
    result = subprocess.run(["bash", str(VENV_STAGE)], env=env, input=answer, capture_output=True,
                            text=True, timeout=10)
    return result, log.read_text() if log.exists() else ""


def test_an_existing_venv_gets_the_packages_of_the_lock(tmp_path: Path) -> None:
    """Before, the answer "n" kept the old packages after a `git pull`."""
    result, calls = _venv_run(tmp_path, pip_works=True, answer="n")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"pip install --no-cache-dir -r {tmp_path}/requirements.lock" in calls
    assert "python3 -m venv" not in calls


def test_a_broken_venv_is_made_again(tmp_path: Path) -> None:
    """A venv that a failed pip left without a working pip stayed broken."""
    result, calls = _venv_run(tmp_path, pip_works=False, answer="")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "is broken" in result.stdout
    assert f"python3 -m venv {tmp_path}/venv" in calls
    assert "-r " + str(tmp_path) + "/requirements.lock" in calls


def _start_run(tmp_path: Path, *, active: bool, access_points: bool, answer: str) -> tuple[subprocess.CompletedProcess[str], str]:
    # A copy of the stage with require_root disabled: the tests do not run as root.
    install = tmp_path / "install"
    (install / "03-tests").mkdir(parents=True)
    (install / "common.sh").write_text(COMMON.read_text() + "\nrequire_root() { :; }\n")
    stage = install / "03-tests" / START_STAGE.name
    shutil.copy(START_STAGE, stage)
    log = tmp_path / "calls.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _script(bin_dir / "systemctl", f'echo "systemctl $*" >> "{log}"\n'
            f'if [ "$1" = is-active ]; then exit {0 if active else 3}; fi\nexit 0\n')
    _script(bin_dir / "sleep", "exit 0\n")
    hostapd = tmp_path / "hostapd"
    hostapd.mkdir()
    if access_points:
        (hostapd / "ap-1234").mkdir()
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOSTAPD_RUNTIME_DIR": str(hostapd)}
    result = subprocess.run(["bash", str(stage)], env=env, input=answer, capture_output=True, text=True, timeout=10)
    return result, log.read_text() if log.exists() else ""


def test_a_running_service_without_access_points_is_restarted_without_a_question(tmp_path: Path) -> None:
    """Before, `systemctl start` kept the old code, and the tests of the installer passed on it."""
    result, calls = _start_run(tmp_path, active=True, access_points=False, answer="")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "systemctl restart wi-lab.service" in calls
    assert "Restart the service now" not in result.stdout


def test_a_running_service_with_access_points_asks_first(tmp_path: Path) -> None:
    result, calls = _start_run(tmp_path, active=True, access_points=True, answer="n")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "systemctl restart" not in calls
    assert "runs the old code" in result.stdout


def test_a_running_service_with_access_points_is_restarted_after_yes(tmp_path: Path) -> None:
    result, calls = _start_run(tmp_path, active=True, access_points=True, answer="y")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "systemctl restart wi-lab.service" in calls


def test_a_stopped_service_is_started(tmp_path: Path) -> None:
    result, calls = _start_run(tmp_path, active=False, access_points=False, answer="")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "systemctl start wi-lab.service" in calls
    assert "systemctl restart" not in calls
