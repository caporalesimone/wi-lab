"""System status endpoint."""

from math import ceil
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ... import health as health_module
from ... import heartbeat, uptime
from ...api.auth import require_token
from ...api.dependencies import get_manager, get_reservation_manager
from ...devices import Device
from ...network.commands import stuck_commands
from ...reservation import ReservationManager
from ...timestamps import format_utc_timestamp
from ...version import __version__
from ...wifi.manager import NetworkManager

_CHECKS_OK_EXAMPLE = {
    "commands": {"stuck": 0},
    "loops": {"stale": []},
    "hostapd": {"running": True, "instances": 0, "missing": []},
    "dnsmasq": {"running": True, "instances": 0, "missing": []},
    "iptables_nat": {"configured": True, "missing": [], "errors": []},
    "upstream_interface": {
        "name": "eth0", "operstate": "UP", "mac": "bc:24:11:07:a6:9b",
        "mtu": 1500, "ipv4": ["192.168.10.146/24"], "ipv6": ["fd15:fccc:74a7:0:be24:11ff:fe07:a69b/64"],
        "gateway": "192.168.10.1",
    },
    "os_updates": {"service_restart_required": False, "replaced_libraries": [],
                "system_reboot_required": False, "reboot_packages": [], "since": None},
}

_CHECKS_FIELDS_EXAMPLE = {
    "checked_at": "2026-11-25T18:30:00Z", "check_interval_seconds": 10, "checks": _CHECKS_OK_EXAMPLE,
}

RESTART_MESSAGES = {
    (True, False): "Security updates were installed on the host: restart Wi-Lab "
                   "(systemctl restart wi-lab) when no access point is in use",
    (False, True): "Security updates were installed on the host: reboot it when no access point is in use",
    (True, True): "Security updates were installed on the host: reboot it when no access point is in use",
}


router = APIRouter(
    tags=["System"],
)


class DegradedReason(BaseModel):
    code: str = Field(..., description="Stable code, see docs/error-codes.md")
    interface: str | None = Field(..., description="The antenna it concerns; null for the whole service")
    message: str = Field(..., description="A sentence for display")


class RestartRequired(BaseModel):
    service: bool = Field(..., description="A library Wi-Lab loaded was replaced: `systemctl restart wi-lab`")
    system: bool = Field(..., description="An update asks for a reboot of the host")
    since: str | None = Field(..., description="When it was first seen (UTC, RFC 3339)")
    message: str = Field(..., description="A sentence for display")


class ServiceState(BaseModel):
    health: Literal["good", "degraded"] = Field(
        ..., description="`degraded`: at least one entry in `degraded_reasons`",
    )
    free_antennas: int = Field(..., description="Antennas a reservation would get now")
    degraded_reasons: list[DegradedReason] = Field(..., description="Why `health` is `degraded`; empty when `good`")
    restart_required: RestartRequired | None = Field(
        ..., description="Always present: null, or the security updates that need a restart (never automatic); "
        "it never makes `health` degraded",
    )


class SystemStatus(BaseModel):
    version: str
    started_at: str = Field(..., description="When the service started (UTC, RFC 3339)")
    uptime_seconds: int = Field(..., description="Seconds since the service started")
    service: ServiceState
    checked_at: str | None = Field(..., description=(
        "Last run of the background checks that run host commands (UTC, RFC 3339); null before the first"
    ))
    check_interval_seconds: int = Field(..., description="How often those checks run")
    checks: dict[str, Any] = Field(..., description="The detail of every check (table above)")


@router.get(
    "/status",
    response_model=SystemStatus,
    summary="Read the service health",
    operation_id="get_status",
    responses={
        200: {
            "description": (
                "Health and allocation snapshot. `service.health` is `good` or `degraded`, "
                "`service.free_antennas` how many antennas a reservation would get now; "
                "`degraded` lists why in `service.degraded_reasons` (quarantined antenna, access point "
                "being repaired, dead hostapd or dnsmasq, missing NAT rule, "
                "stuck host command, stalled loop); `checks` gives the detail of every check. The "
                "antennas one by one are in `GET /antennas`."
            ),
            "content": {"application/json": {"examples": {
                "all_free": {
                    "summary": "good - both antennas free",
                    "value": {
                        "version": __version__,
                        "started_at": "2026-11-28T08:00:00Z", "uptime_seconds": 3600,
                        "service": {"health": "good", "free_antennas": 2, "degraded_reasons": [], "restart_required": None},
                        **_CHECKS_FIELDS_EXAMPLE,
                    },
                },
                "one_reserved": {
                    "summary": "good - one antenna reserved with an access point, one free",
                    "value": {
                        "version": __version__,
                        "started_at": "2026-11-28T08:00:00Z", "uptime_seconds": 3600,
                        "service": {"health": "good", "free_antennas": 1, "degraded_reasons": [], "restart_required": None},
                        **_CHECKS_FIELDS_EXAMPLE,
                    },
                },
                "degraded_quarantine": {
                    "summary": "degraded - one antenna quarantined, an access point in repair",
                    "value": {
                        "version": __version__,
                        "started_at": "2026-11-28T08:00:00Z", "uptime_seconds": 3600,
                        "service": {"health": "degraded", "free_antennas": 0, "degraded_reasons": [
                            {"code": "antenna_quarantined", "interface": "wlan0",
                             "message": "Antenna quarantined (unavailable)"},
                            {"code": "access_point_being_repaired", "interface": "wlan1",
                             "message": "Access point in repair by the watchdog (restoring_ap)"},
                        ], "restart_required": {
                            "service": True, "system": False, "since": "2026-11-27T06:39:50Z",
                            "message": RESTART_MESSAGES[(True, False)],
                        }},
                        **_CHECKS_FIELDS_EXAMPLE,
                    },
                },
            }}},
        },
        401: {"description": "Unauthorized (missing or invalid auth token)"},
    },
)
def system_status(
    manager: NetworkManager = Depends(get_manager),
    reservation_mgr: ReservationManager = Depends(get_reservation_manager),
    _: bool = Depends(require_token)
) -> dict[str, Any]:
    """
    Version, service health and the detail of the health checks: the call clients poll. The antennas, the
    reservation limits and the same `free_antennas` are in `GET /antennas`.

    `service` is the state of Wi-Lab:

    | Field | Meaning |
    |---|---|
    | `health` | `good`: nothing is wrong. `degraded`: at least one entry in `degraded_reasons`. |
    | `free_antennas` | Antennas a reservation would get now: not reserved, not quarantined, not held by a failed cleanup. `0` means a reserve answers `409 / 1005` or `503`. |
    | `degraded_reasons` | Why `health` is `degraded`; empty when `good`. |
    | `restart_required` | `null`, or the security updates that need a restart (below). Always present. |

    A reserve is the only sure way to get an antenna: another client may take the
    last free one in between. The state of each antenna is `antennas[].state` of
    `GET /antennas`.

    Each `service.degraded_reasons` entry has a stable `code`, the `interface` it
    concerns (or `null`) and a `message` for display:

    | `code` | Meaning |
    |---|---|
    | `antenna_quarantined` | The antenna has `state` `recovering` (USB reset and probe running) or `unavailable` (re-probed every 30 s, backing off to 15 min) in `GET /antennas`. It may return by itself. Not allocatable. |
    | `access_point_being_repaired` | A reserved network is in repair (`state` `restoring_ap`, `restoring_dhcp`, `dhcp_failed` or `restore_failed`). Its owner waits. |
    | `access_point_stop_incomplete` | A `DELETE /access-point/{reservation_id}` answered `503 / 1012`: the network is half stopped (`state: stop_failed`) until its owner repeats the DELETE. |
    | `hostapd_not_running`, `dnsmasq_not_running` | The AP or DHCP process of that network is dead; the watchdog normally repairs it within seconds. |
    | `nat_rule_missing` | That network has Internet enabled but its NAT rule is missing. |
    | `command_stuck` | A host command did not exit even after SIGKILL: usually a hung Wi-Fi driver; the adapter may need a reset. |
    | `loop_stalled` | A background loop has not run for 3 minutes; Wi-Lab restarts itself when idle. |
    | `cleanup_failed` | The cleanup after a release or expiry failed; the antenna is held (`state: cleaning_up`), not allocatable, and the cleanup is repeated (5 s, 15 s, 60 s, then every 5 min). |

    `service.restart_required` is `null`, or says that security updates were installed on
    the host and need a restart, which Wi-Lab never does by itself (it is excluded
    from needrestart, so an unattended upgrade cannot drop the networks): `service`
    when a library Wi-Lab loaded was replaced (`systemctl restart wi-lab`), `system`
    when an update asks for a reboot (`/run/reboot-required`, or a kernel newer than
    the running one is installed); `since` is when it was first seen, `message` a
    sentence for display (the web UI shows it as a red bar). It does not make
    `health` `degraded`; the replaced libraries and packages are in `checks.os_updates`.

    `checks` is the detail behind `service`, for operators and a monitoring view.
    Checks that run host commands are refreshed every `check_interval_seconds`
    (10 s) in the background, `checked_at` is their last run: this call usually runs no
    command and answers at once (it runs the checks only if the background run is late). `commands` and `loops` are read live. A network
    with a start, stop or restore in progress is not judged, so a create or
    delete never makes the status flap.

    | Check | Meaning |
    |---|---|
    | `commands.stuck` | Host commands that did not exit even after SIGKILL (hung driver). |
    | `loops.stale` | Background loops that have not run for 3 minutes. |
    | `hostapd`, `dnsmasq` | Every settled network has its process alive; `missing` lists the others. |
    | `iptables_nat` | Every settled network with Internet has its `wilab-nat-<interface>` rule; `missing` lists the others, `errors` the failures reading the rules. |
    | `os_updates` | Security updates of the operating system that need a restart: libraries this process loaded that an update replaced (`service_restart_required`, `replaced_libraries`), and a reboot asked by an update or a newer installed kernel (`system_reboot_required`, `reboot_packages`); `since` is when first seen. |
    | `upstream_interface` | The host uplink, for information (it never makes `health` degraded): `name`, `operstate`, `mac`, `mtu`, global `ipv4` and `ipv6` addresses with prefix, IPv4 default `gateway`. |


    The former owner of a quarantined antenna is told by `404` with
    `reason: reservation_invalidated` on every call with its ID. The antennas are
    `GET /antennas`; one with its health `GET /antennas/{interface}`; what a network on it
    can use `GET /antennas/{interface}/capabilities`.
    """
    view = assess(manager, reservation_mgr)
    return {
        "version": __version__,
        "started_at": format_utc_timestamp(int(uptime.started_at())),
        "uptime_seconds": uptime.uptime_seconds(),
        "service": view["service"],
        "checked_at": view["checked_at"],
        "check_interval_seconds": int(health_module.CHECK_INTERVAL),
        "checks": view["checks"],
    }


# Stable codes of `degraded_reasons`.
REASON_MESSAGES = {
    "antenna_quarantined": "Antenna quarantined ({state})",
    "access_point_being_repaired": "Access point in repair by the watchdog ({state})",
    "hostapd_not_running": "hostapd is not running",
    "dnsmasq_not_running": "dnsmasq (DHCP) is not running",
    "nat_rule_missing": "NAT rule missing: no Internet access",
    "command_stuck": "{count} host command(s) stuck in the kernel; the antenna may need a reset",
    "loop_stalled": "Background loop stalled: {loops}",
    "access_point_stop_incomplete": "A stop did not complete (hostapd stuck in the kernel); the owner repeats DELETE /access-point/{{reservation_id}}",
    "cleanup_failed": "Cleanup failed {count} time(s) in a row; the antenna stays held, next attempt in {wait} s",
}


def _reason(code: str, interface: str | None = None, **values: Any) -> dict[str, Any]:
    return {"code": code, "interface": interface, "message": REASON_MESSAGES[code].format(**values)}


def antenna_state(
    manager: NetworkManager, n: Device, reservations: dict[str, Any], recovery: dict[str, bool],
    active: Any, reserved_seconds: dict[str, int], cleanup_failures: dict[str, int],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """One antenna's entry of `antennas[]` (also `GET /antennas/{interface}`) and its degraded reasons.

    `interface` comes first in every antenna object of the API. `state` is one
    value, the first that applies in the order of `AntennaStatus`.
    *reservations* and *recovery* must come from one read
    (`ReservationManager.state_snapshot`).
    """
    entry: dict[str, Any] = {"interface": n.interface, "display_name": n.display_name}
    reasons: list[dict[str, Any]] = []
    device = n.device_id
    reservation = reservations.get(device)
    # API-1: the same reservation object as the reservation and network answers.
    entry["reservation"] = None if reservation is None else {
        "reservation_id": reservation.reservation_id,
        "expires_at": format_utc_timestamp(reservation.expires_at),
        "expires_in": reservation.expires_in,
        "api_client_ip": reservation.api_client_ip,
    }
    entry["reserved_seconds"] = reserved_seconds.get(device, 0)

    repair = manager.watchdog.state(reservation) if reservation is not None else None
    job = manager.start_job(reservation) if reservation is not None else None
    stop_failed = manager.stop_failed(device)
    if repair:
        reasons.append(_reason("access_point_being_repaired", n.interface, state=repair))
    if stop_failed:
        # Its half-stopped processes are not reported again as hostapd/dnsmasq/NAT problems.
        reasons.append(_reason("access_point_stop_incomplete", n.interface))

    state: str
    if device in recovery:
        state = "recovering" if recovery[device] else "unavailable"
        reasons.append(_reason("antenna_quarantined", n.interface, state=state))
    elif reservation is None:
        state = "free"   # what a reserve can get: the same count as `free_antennas`
    elif device in cleanup_failures:
        state = "cleaning_up"
    elif stop_failed:
        state = "stop_failed"
    elif repair:
        state = repair
    elif job is not None:
        state = job.state   # starting or start_failed: not a fault
    elif device in active:
        state = "active"
    else:
        state = "reserved"
    entry["state"] = state
    return entry, reasons


def assess(manager: NetworkManager, reservation_mgr: ReservationManager) -> dict[str, Any]:
    """Service, the reasons for `degraded`, the antennas and the detailed checks.

    Shared by /status (service and checks) and /antennas (the antennas and the
    same `free_antennas`), so they never disagree (BUG-2). Host-command checks come from the background
    loop (wilab.health); nothing here runs a command.
    """
    health = manager.health.current()
    snapshot = manager.active.copy()
    checks: dict[str, Any] = {
        "commands": {"stuck": stuck_commands()},
        "loops": {"stale": heartbeat.stale_loops()},
        # Networks stopped since the check are ignored; networks started since
        # then are judged at the next check (RACE-2).
        **health.for_active(set(snapshot)),
    }

    reasons: list[dict[str, Any]] = []
    antennas = []
    reservations, recovery = reservation_mgr.state_snapshot()
    cleanup_failures = manager.cleanup_failures()
    reserved_seconds = reservation_mgr.reserved_seconds()
    for n in manager.devices.all():
        entry, found = antenna_state(
            manager, n, reservations, recovery, snapshot, reserved_seconds, cleanup_failures,
        )
        reasons.extend(found)
        if count := cleanup_failures.get(n.device_id):
            # The release answered 200; the background sweep repeats the cleanup (WD-6).
            reasons.append(_reason(
                "cleanup_failed", n.interface, count=count, wait=ceil(manager.cleanup_wait(n.device_id)),
            ))
        antennas.append(entry)
    for check, code in (
        ("hostapd", "hostapd_not_running"), ("dnsmasq", "dnsmasq_not_running"),
        ("iptables_nat", "nat_rule_missing"),
    ):
        for device in checks[check]["missing"]:
            if not manager.stop_failed(device):
                reasons.append(_reason(code, device))
    if checks["commands"]["stuck"]:
        reasons.append(_reason("command_stuck", count=checks["commands"]["stuck"]))
    if checks["loops"]["stale"]:
        reasons.append(_reason("loop_stalled", loops=", ".join(checks["loops"]["stale"])))

    # Free: what a reserve would get now (ReservationManager._choose_free).
    free = sum(1 for d in manager.devices.ids() if d not in reservations and d not in recovery)
    service = {
        "health": "degraded" if reasons else "good", "free_antennas": free, "degraded_reasons": reasons,
        "restart_required": _restart_required(checks.get("os_updates") or {}),
    }
    return {
        "service": service,
        "antennas": antennas, "checks": checks, "checked_at": health.checked_at,
    }


def _restart_required(pending: dict[str, Any]) -> dict[str, Any] | None:
    """`service.restart_required` of /status: None, or what needs a restart since when (never automatic)."""
    service = bool(pending.get("service_restart_required"))
    system = bool(pending.get("system_reboot_required"))
    if not service and not system:
        return None
    return {
        "service": service, "system": system, "since": pending.get("since"),
        "message": RESTART_MESSAGES[(service, system)],
    }
