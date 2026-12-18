"""NM-1: the installer stages that disable NetworkManager and wpa_supplicant, and the uninstall.

The host commands (`systemctl`, `nmcli`, `ip`, `netplan`, `networkctl`, `ping`, `sleep`) are
stubs in the `PATH`. Each stub reads the state of the fake host from a folder, and `systemctl`
writes each call to the file `calls`. Thus the tests cover each branch without a VM. They do not
show how a real NetworkManager behaves: the test on a VM stays open.

Not covered: the branch of `07-wpa-supplicant.sh` that finds the default route on a Wi-Fi
interface. It reads `/sys/class/net/<interface>/wireless` of the real host.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NM_STAGE = ROOT / "install/01-preconditions/06-network-manager.sh"
WPA_STAGE = ROOT / "install/01-preconditions/07-wpa-supplicant.sh"
UNINSTALL = ROOT / "uninstall.sh"
NM = "NetworkManager.service"
WPA = "wpa_supplicant.service"

STUBS = {
    "systemctl": r"""
S="$STUB_STATE"
echo "systemctl $*" >> "$S/calls"
case "$1" in
  is-enabled)
    f="$S/enabled.$2"
    if [ -f "$f" ]; then cat "$f"; [ "$(cat "$f")" = enabled ]; exit $?; fi
    echo not-found; exit 1;;
  is-active)
    [ -f "$S/active.${@: -1}" ]; exit $?;;
  disable)
    shift
    for u in "$@"; do
      [ "$u" = --now ] && continue
      rm -f "$S/active.$u"
      [ -f "$S/enabled.$u" ] && echo disabled > "$S/enabled.$u"
      if [ "$u" = NetworkManager.service ] && [ -f "$S/route_lost_on_disable" ]; then
        rm -f "$S/route_default"
      fi
    done;;
  mask) echo masked > "$S/enabled.$2";;
  unmask) echo disabled > "$S/enabled.$2";;
  enable)
    shift
    for u in "$@"; do
      [ "$u" = --now ] && continue
      echo enabled > "$S/enabled.$u"; touch "$S/active.$u"
    done;;
  list-units) cat "$S/list-units" 2>/dev/null;;
esac
exit 0
""",
    "ip": r"""
case "$*" in
  "-o route show default"|"route show default") cat "$STUB_STATE/route_default" 2>/dev/null;;
  "-o addr show") cat "$STUB_STATE/addr" 2>/dev/null;;
esac
exit 0
""",
    "nmcli": 'cat "$STUB_STATE/nmcli" 2>/dev/null; exit 0\n',
    "netplan": '[ "$1" = get ] && cat "$STUB_STATE/netplan.$2" 2>/dev/null; exit 0\n',
    "networkctl": 'cat "$STUB_STATE/networkctl" 2>/dev/null; exit 0\n',
    "ping": '[ ! -f "$STUB_STATE/ping_fails" ]\n',
    "sleep": "exit 0\n",
}


@dataclass
class Host:
    """The fake host: the state files and the stubs."""

    state: Path
    bin: Path

    def set(self, name: str, content: str) -> None:
        (self.state / name).write_text(content)

    def enabled(self, unit: str, value: str) -> None:
        self.set(f"enabled.{unit}", value + "\n")

    def active(self, unit: str) -> None:
        self.set(f"active.{unit}", "")

    def enabled_state(self, unit: str) -> str:
        path = self.state / f"enabled.{unit}"
        return path.read_text().strip() if path.exists() else "not-found"

    def is_active(self, unit: str) -> bool:
        return (self.state / f"active.{unit}").exists()

    def calls(self) -> list[str]:
        path = self.state / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def changes(self) -> list[str]:
        """The calls of `systemctl` that change a unit."""
        verbs = ("disable", "mask", "unmask", "enable")
        return [c for c in self.calls() if c.split()[1] in verbs]

    def run(
        self, command: list[str], answers: str = "", ssh: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "STUB_STATE": str(self.state)}
        if ssh:
            env["SSH_CONNECTION"] = ssh
        return subprocess.run(command, env=env, input=answers, capture_output=True, text=True, timeout=30)


@pytest.fixture
def host(tmp_path: Path) -> Host:
    state, stub_bin = tmp_path / "state", tmp_path / "bin"
    state.mkdir()
    stub_bin.mkdir()
    for name, body in STUBS.items():
        stub = stub_bin / name
        stub.write_text("#!/bin/bash\n" + body)
        stub.chmod(0o755)
    return Host(state, stub_bin)


def _safe_nm_host(host: Host) -> None:
    """NetworkManager runs, but systemd-networkd has the host network: it can be disabled."""
    host.enabled(NM, "enabled")
    host.active(NM)
    host.set("netplan.network.renderer", "networkd\n")
    host.set("route_default", "default via 192.168.10.1 dev eth0 proto static\n")
    host.set("addr", "2: eth0    inet 192.168.10.146/24 brd 192.168.10.255 scope global eth0\n")
    host.set("nmcli", "eth0:unmanaged\nwlx1:unmanaged\n")
    host.set("networkctl", "  2 eth0 ether routable configured\n")


def _nm(host: Host, answers: str = "", ssh: str | None = None) -> subprocess.CompletedProcess[str]:
    return host.run(["bash", str(NM_STAGE)], answers, ssh)


# --- 06-network-manager.sh ---------------------------------------------------------------


def test_nm_masked_is_left_as_it_is(host: Host) -> None:
    host.enabled(NM, "masked")
    result = _nm(host)
    assert result.returncode == 0, result.stdout
    assert "NetworkManager is masked" in result.stdout
    assert host.changes() == []


def test_nm_not_installed_is_left_as_it_is(host: Host) -> None:
    result = _nm(host)
    assert result.returncode == 0, result.stdout
    assert "NetworkManager is not running" in result.stdout
    assert host.changes() == []


def test_nm_safe_and_the_user_says_yes_is_disabled_and_masked(host: Host) -> None:
    _safe_nm_host(host)
    result = _nm(host, "y\n")
    assert result.returncode == 0, result.stdout
    assert "network access unchanged" in result.stdout
    assert host.enabled_state(NM) == "masked"
    assert not host.is_active(NM)
    assert f"systemctl mask {NM}" in host.calls()


def test_nm_safe_and_the_user_says_no_stays_active(host: Host) -> None:
    _safe_nm_host(host)
    result = _nm(host, "n\n")
    assert result.returncode == 0, result.stdout
    assert "NetworkManager left active" in result.stdout
    assert host.changes() == []
    assert host.is_active(NM)


def test_nm_safe_and_no_answer_stays_active(host: Host) -> None:
    """The default of the question is "no"."""
    _safe_nm_host(host)
    result = _nm(host, "\n")
    assert result.returncode == 0, result.stdout
    assert host.changes() == []


def test_nm_disable_that_loses_the_default_route_is_rolled_back(host: Host) -> None:
    _safe_nm_host(host)
    host.set("route_lost_on_disable", "")
    result = _nm(host, "y\n")
    assert result.returncode == 1, result.stdout
    assert "re-enabled it" in result.stdout
    assert host.enabled_state(NM) == "enabled"
    assert host.is_active(NM)
    calls = host.calls()
    assert calls.index(f"systemctl mask {NM}") < calls.index(f"systemctl unmask {NM}")


def test_nm_disable_that_loses_the_gateway_is_rolled_back(host: Host) -> None:
    _safe_nm_host(host)
    host.set("ping_fails", "")
    result = _nm(host, "y\n")
    assert result.returncode == 1, result.stdout
    assert host.enabled_state(NM) == "enabled"
    assert host.is_active(NM)


@pytest.mark.parametrize(("change", "reason"), [
    ({"netplan.network.renderer": "NetworkManager\n"}, "netplan uses NetworkManager as renderer"),
    ({"route_default": ""}, "this host has no default route"),
    ({"nmcli": "eth0:connected\n"}, "eth0 is connected for NetworkManager, not unmanaged"),
    ({"nmcli": "wlx1:unmanaged\n"}, "eth0 is unknown for NetworkManager, not unmanaged"),
    ({"networkctl": "  2 eth0 ether routable unmanaged\n"}, "eth0 is not configured by systemd-networkd"),
    ({"nmcli": "eth0:unmanaged\nwlan9:connected\nwlan8:connecting (getting IP configuration)\n"},
     "NetworkManager has connected devices: wlan9 wlan8"),
], ids=["netplan-renderer", "no-default-route", "default-device-managed", "default-device-unknown",
        "not-networkd", "connected-device"])
def test_nm_that_manages_the_host_network_is_never_touched(host: Host, change: dict, reason: str) -> None:
    _safe_nm_host(host)
    for name, content in change.items():
        host.set(name, content)
    refused = _nm(host, "n\n")
    assert refused.returncode == 1, refused.stdout
    assert f"cannot be disabled safely: {reason}" in refused.stdout
    accepted = _nm(host, "y\n")
    assert accepted.returncode == 0, accepted.stdout
    assert "outside the requirements" in accepted.stdout
    assert host.changes() == []
    assert host.is_active(NM)


def test_nm_managing_the_interface_of_the_ssh_session_is_never_touched(host: Host) -> None:
    """The SSH session comes on eth1, not on the interface of the default route."""
    _safe_nm_host(host)
    host.set("addr", "2: eth0    inet 192.168.10.146/24 scope global eth0\n"
                     "3: eth1    inet 10.0.0.2/24 scope global eth1\n")
    host.set("nmcli", "eth0:unmanaged\neth1:connected\n")
    result = _nm(host, "n\n", ssh="10.0.0.5 50000 10.0.0.2 22")
    assert result.returncode == 1, result.stdout
    assert "eth1 is connected for NetworkManager" in result.stdout
    assert host.changes() == []


# --- 07-wpa-supplicant.sh ----------------------------------------------------------------


def _safe_wpa_host(host: Host) -> None:
    host.enabled(WPA, "enabled")
    host.active(WPA)
    host.set("netplan.network.wifis", "null\n")
    host.set("route_default", "default via 192.168.10.1 dev eth0 proto static\n")


def _wpa(host: Host, answers: str = "") -> subprocess.CompletedProcess[str]:
    return host.run(["bash", str(WPA_STAGE)], answers)


def test_wpa_masked_is_left_as_it_is(host: Host) -> None:
    host.enabled(WPA, "masked")
    result = _wpa(host)
    assert result.returncode == 0, result.stdout
    assert "wpa_supplicant is masked" in result.stdout
    assert host.changes() == []


def test_wpa_not_running_is_left_as_it_is(host: Host) -> None:
    host.enabled(WPA, "disabled")
    result = _wpa(host)
    assert result.returncode == 0, result.stdout
    assert "wpa_supplicant is not running" in result.stdout
    assert host.changes() == []


def test_wpa_is_left_while_nm_is_active(host: Host) -> None:
    _safe_wpa_host(host)
    host.active(NM)
    result = _wpa(host, "y\n")
    assert result.returncode == 0, result.stdout
    assert "NetworkManager is active" in result.stdout
    assert host.changes() == []


@pytest.mark.parametrize(("name", "content", "reason"), [
    ("netplan.network.wifis", "wlan0:\n  access-points: {}\n", "netplan has Wi-Fi networks"),
    ("list-units", "wpa_supplicant@wlan0.service loaded active running WPA\n",
     "client units are active: wpa_supplicant@wlan0.service"),
], ids=["netplan-wifis", "client-units"])
def test_wpa_used_by_the_host_as_a_client_is_left(host: Host, name: str, content: str, reason: str) -> None:
    _safe_wpa_host(host)
    host.set(name, content)
    result = _wpa(host, "y\n")
    assert result.returncode == 0, result.stdout
    assert f"wpa_supplicant left active: {reason}" in result.stdout
    assert host.changes() == []


def test_wpa_unused_and_the_user_says_yes_is_masked(host: Host) -> None:
    _safe_wpa_host(host)
    result = _wpa(host, "y\n")
    assert result.returncode == 0, result.stdout
    assert "wpa_supplicant disabled and masked" in result.stdout
    assert host.enabled_state(WPA) == "masked"
    assert not host.is_active(WPA)


def test_wpa_unused_and_the_user_says_no_stays_active(host: Host) -> None:
    _safe_wpa_host(host)
    result = _wpa(host, "n\n")
    assert result.returncode == 0, result.stdout
    assert "wpa_supplicant left active" in result.stdout
    assert host.changes() == []


# --- uninstall.sh, step 4 ----------------------------------------------------------------


def _uninstall_step_4(tmp_path: Path) -> Path:
    """Step 4 of uninstall.sh alone: the rest of the script needs root and changes the host."""
    text = UNINSTALL.read_text()
    start = text.index("# STEP 4: Offer to re-enable")
    end = text.index("# STEP 5:")
    script = tmp_path / "step4.sh"
    script.write_text(f'source "{ROOT}/install/common.sh"\n' + text[start:end])
    return script


def test_uninstall_re_enables_wpa_supplicant_then_nm(host: Host, tmp_path: Path) -> None:
    host.enabled(WPA, "masked")
    host.enabled(NM, "masked")
    result = host.run(["bash", str(_uninstall_step_4(tmp_path))], "y\ny\n")
    assert result.returncode == 0, result.stdout
    assert host.enabled_state(WPA) == host.enabled_state(NM) == "enabled"
    assert host.is_active(WPA) and host.is_active(NM)
    assert host.changes() == [
        f"systemctl unmask {WPA}", f"systemctl enable --now {WPA}",
        f"systemctl unmask {NM}", f"systemctl enable --now {NM}",
    ]


def test_uninstall_leaves_masked_units_when_the_user_says_no(host: Host, tmp_path: Path) -> None:
    host.enabled(WPA, "masked")
    host.enabled(NM, "masked")
    result = host.run(["bash", str(_uninstall_step_4(tmp_path))], "n\n\n")
    assert result.returncode == 0, result.stdout
    assert result.stdout.count("left masked") == 2
    assert host.changes() == []


def test_uninstall_asks_nothing_for_units_that_are_not_masked(host: Host, tmp_path: Path) -> None:
    host.enabled(WPA, "enabled")
    result = host.run(["bash", str(_uninstall_step_4(tmp_path))])
    assert result.returncode == 0, result.stdout
    assert "Re-enable it?" not in result.stdout
    assert host.changes() == []
