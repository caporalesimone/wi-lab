# Wi-Lab backend architecture

This document tells you how the Wi-Lab backend works: the modules, the start of the service,
the threads and the locks, the life of a reservation, the start of an access point, the retry
layers, the watchdog, the automatic USB recovery, the manual recovery and the shutdown.

This document describes the server only. The other topics have their own home document:

| Topic | Home document |
|---|---|
| What an API client does with each answer, and the retry rules | [API client guide](api/4.2.0/api-client-guide-4.2.0.md) |
| Error codes | [Error codes](error-codes.md) |
| API reference | Swagger UI at `/docs` |
| Inputs and answer fields of each operation | [API reference](api/4.2.0/api-4.2.0.md) |
| Changes that Wi-Lab makes on the host network | [Networking](networking.md) |

Terms: an *antenna* is a Wi-Fi interface that Wi-Lab manages. A *client* is a Wi-Fi station.
An *API client* is a program that calls the API. In the code, an antenna is a `Device` and its
identifier (`device_id`) is the interface name.

## 1. Overview

Wi-Lab is one Python process (FastAPI on Uvicorn). On request, it makes an isolated access
point from an antenna. Wi-Lab does not implement Wi-Fi. It controls standard Linux tools
(hostapd, dnsmasq, iptables, tc) and keeps all its state in memory.

```mermaid
flowchart LR
    subgraph Clients["API clients"]
        UI["Angular dashboard"]
        API["API clients / Swagger UI"]
    end

    subgraph Process["Wi-Lab process (Uvicorn + FastAPI)"]
        R["Routes /api/v2<br/>reservations, antennas, access point, internet,<br/>qos, status"]
        D["AppContext (context.py)<br/>every singleton, start and stop"]
        RM["ReservationManager<br/>reservations, quarantine"]
        NM["NetworkManager<br/>life of the access point"]
        DR["DeviceRegistry (devices.py)<br/>managed antennas, antenna locks"]
        WD["NetworkWatchdog<br/>one thread for each antenna"]
        RR["RadioRecovery<br/>USB reset worker, re-probe"]
        CM["ChannelManager<br/>channel cache"]
        DS2["DeviceDiscovery (api/discovery.py)<br/>adds and retires antennas"]
        DISC["wifi/discovery.py<br/>antenna detection"]
        subgraph Drivers["Linux wrappers"]
            HA["HostapdManager"]
            DH["DhcpServer"]
            NAT["NatManager"]
            ISO["IsolationManager"]
            HG["HostGuard"]
            QOS["QosManager / QosProfileManager"]
            CP["CaptivePortal<br/>portal web server"]
        end
    end

    subgraph Linux
        HOSTAPD["hostapd + hostapd_cli"]
        DNSMASQ["dnsmasq"]
        IPT["iptables / ip6tables"]
        TC["tc / ifb"]
        IPIW["ip / iw / udevadm / networkctl"]
        USB["usbreset / sysfs"]
    end

    UI --> R
    API --> R
    R --> D
    D --> RM
    D --> NM
    D --> CM
    D --> DS2
    D --> DR
    DS2 --> DR
    RM --> DR
    NM --> DR
    DS2 --> DISC
    NM --> WD
    NM --> RR
    NM --> HA
    NM --> DH
    NM --> NAT
    NM --> ISO
    NM --> HG
    NM --> QOS
    NM --> CP
    HA --> HOSTAPD
    HA --> IPIW
    DH --> DNSMASQ
    NAT --> IPT
    ISO --> IPT
    HG --> IPT
    CP --> IPT
    QOS --> TC
    DISC --> IPIW
    CM --> IPIW
    RR --> USB
```

### Source layout

The layers are: API routes (`wilab/api/`) → managers (`wilab/wifi/`, `wilab/network/`) → host
commands. Only `wilab/network/commands.py` starts a process.

| Path | Function |
|---|---|
| `main.py` | Entry point of the process: logging, startup prechecks, configuration, Uvicorn. Also the options `--validate-config` and `--reload-drivers`. |
| `wilab/config.py` | YAML configuration. Its `customize_antennas` are only the labels of `config.yaml` and never change at runtime. Selection of the new antennas for each scan (names, `disable`, order). |
| `wilab/config_validation.py` | Read-only check of a configuration file (`--validate-config`). |
| `wilab/devices.py` | `Device` (interface, display name, USB port, kernel driver, `enable_dfs_channels`, its lock) and `DeviceRegistry`: the one list of managed antennas, in the order of their addition, shared by every manager (ARCH-4). |
| `wilab/reservation.py` | Reservations in memory, expiry, quarantine state, reasons of ended reservation IDs, idempotency keys. |
| `wilab/precheck.py` | Startup prechecks (root, commands, NetworkManager, `wpa_supplicant`, rules of a previous run). |
| `wilab/runtime_cleanup.py` | Cleanup at the start of the service: processes, runtime files and `wilab-ifbN` devices of a previous run. |
| `wilab/health.py` | Health checks that run host commands (hostapd and dnsmasq alive, NAT rules, security updates; the upstream link only for display). The `health-checks` thread does them again every 10 s. `GET /status` reads the latest result and runs no command. The reader calculates the result again only if it is older than 20 s. |
| `wilab/heartbeat.py` | Heartbeat of each background loop and the pings to the systemd watchdog. |
| `wilab/log.py` | The one logging configuration; adds the antenna and the reservation to each log record. |
| `wilab/updates.py` | Finds security updates that need a restart of the service or a reboot (shown by `GET /status`). |
| `wilab/paths.py` | The private runtime directories (`/run/wilab/hostapd`, `/run/wilab/dnsmasq`). |
| `wilab/models.py` | Pydantic models of the requests and the answers. |
| `wilab/api/__init__.py` | FastAPI application (`create_app(config)` builds its `AppContext`), lifespan (starts and stops the context), error handlers, static files of the frontend, OpenAPI. |
| `wilab/api/context.py` | `AppContext`: configuration, device registry, channel cache, QoS managers, `NetworkManager`, `ReservationManager` and device discovery. It builds them one time and connects them explicitly. `start()` and `stop()` run the background work in a fixed order (ARCH-5). |
| `wilab/api/discovery.py` | `DeviceDiscovery`: the antenna scan and the discovery thread. It adds antennas to the registry and retires the antennas that are gone. |
| `wilab/api/dependencies.py` | FastAPI dependencies that read `app.state.context` of the request; `resolve_reservation`, `hold_reservation`. |
| `wilab/api/auth.py` | Bearer token and `X-Confirm-Password` checks. |
| `wilab/api/errors.py` | Domain error codes (`ApiErrorCode`), the `detail` envelope (`domain_error`) and the `404` reasons. |
| `wilab/api/docs_page.py` | The Swagger UI page, which hides the token in the request that it shows. |
| `wilab/api/routes/*.py` | HTTP operations. `network.py` contains the asynchronous create (`StartJob` thread, paused retries, `StartOutcome`) and the stop. `recovery_responses.py` builds the answers that some routes share (`1002`, `1003`, `1006`, `1007`, `1012`). |
| `wilab/wifi/manager.py` | `NetworkManager`: start and stop of an access point, expiry loop, create jobs, cleanup backoff, shutdown. It owns the parts below. |
| `wilab/wifi/startup.py` | One start attempt through its stages (`StartAttempt`), the internal retry (`RetryPolicy`, `run_startup`) with rollback, `StartupFailure` and the stage names. |
| `wilab/wifi/failures.py` | `FailureKind`: the kind of a failed start, decided one time where the error occurs (ARCH-2). |
| `wilab/wifi/active.py` | `ActiveNetwork`: what Wi-Lab knows about an access point that runs. |
| `wilab/wifi/hostapd.py` | hostapd configuration, ownership of the process, readiness check, failure classes. |
| `wilab/wifi/hostapd_ctrl.py` | `HostapdMonitor`: the permanent control connection to one hostapd. |
| `wilab/wifi/watchdog.py` | Supervision after the start; restore of the access point and of DHCP with budgets. |
| `wilab/wifi/recovery.py` | Automatic USB reset, verification, and re-probe of quarantined antennas. |
| `wilab/wifi/interface.py` | `interface_present`, `reset_interface`, `validate_interface_exists`. |
| `wilab/wifi/discovery.py` | Finds Wi-Fi interfaces that support AP mode; udev readiness, USB port, driver, default routes. |
| `wilab/wifi/channels.py` | Regulatory domain and channel cache for each interface. The API and `NetworkManager` share one instance. If the cache refuses a channel, the manager checks it again against a new `iw` reading. The cache of an antenna is discarded after a USB recovery, a re-probe and a failed start (BUG-4). |
| `wilab/wifi/txpower.py` | `TxPowerControl`: the four TX power levels of a channel. `iw` applies the level one time after each start (`radio.tx_power_level`). The MT7921U ignores the level in AP mode. |
| `wilab/wifi/clients.py` | `ClientLister`: associated stations that have a DHCP lease, the 1.5 s client cache (also used for the channel width and the TX power of the status), the MAC lookup of the captive portal. |
| `wilab/wifi/drivers.py` | Reload of the kernel driver of the antennas (`--reload-drivers`, only with the service stopped). |
| `wilab/network/commands.py` | Host commands with a time limit; ownership of foreground processes. |
| `wilab/network/dhcp.py` | dnsmasq configuration and process. |
| `wilab/network/nat.py`, `isolation.py`, `host_guard.py` | iptables NAT to the upstream interface, isolation between access points, and the `INPUT` chain of each access point that keeps its clients away from the host. |
| `wilab/network/rules.py`, `safety.py` | Search and removal of Wi-Lab firewall rules by their comment; the list of Wi-Lab rules and the host impact notice. |
| `wilab/network/captive.py` | Optional captive portal: redirection chains for each access point and the portal web server. |
| `wilab/network/qos.py`, `qos_profile.py` | Traffic shaping (HTB, netem, IFB) and QoS profiles. |
| `wilab/network/subnet.py`, `subnet_allocator.py` | The IPv4 networks in use on the host; `SubnetAllocator` gives one `/24` of `dhcp_base_network` to each antenna, never one in use on the host. |
| `wilab/network/unmanaged.py` | The rule that keeps systemd-networkd away from the antennas. |

### Defence against faults

Wi-Fi drivers can be unstable, hostapd can stop or hang, a USB antenna can disappear, and a host
command can stay blocked. The table shows how the server finds each fault, what it does, and
what the API client sees. The sections after the table give the details.

The rules for the API client (when to repeat a request) are in the
[API client guide](api/4.2.0/api-client-guide-4.2.0.md). The codes are in
[Error codes](error-codes.md).

**During the start of an access point** (sections [5](#5-start-of-an-access-point) and
[6](#6-retry-layers))

| Fault | How the server finds it | What the server does | What the API client sees |
|---|---|---|---|
| hostapd stops with a crash signal (`SIGSEGV`, `SIGABRT`, `SIGBUS`, `SIGILL`, `SIGFPE`), or stops after its output shows a failed beacon setup and a failed interface initialization | hostapd is a foreground child process. The server reads its exit status between two status probes and reads its output continuously. | Radio failure. Rollback, then a new start: a maximum of 3 starts 1 s apart, then one start after 5 s and one after 10 s. After the third failed round: quarantine. | `state: starting`, then the access point. If all starts fail: `404` with `reservation_invalidated`. |
| hostapd does not answer, reports `DISABLED`, or is not `ENABLED` in time | `hostapd_cli status` on the private control socket, 1 s for each probe. Time limit of the driver of the antenna ([5.2](#52-hostapd-start-and-readiness)): 10 s, or 75 s with a DFS channel, by default. | Same as above. | Same as above. |
| `ip link down`, `iw set type managed` or `ip addr flush` does not end before the start of hostapd | Time limit of the command (8 s). | Same as above (`HostapdRadioFailure`, "radio preparation timed out"). | Same as above. |
| The interface of the antenna disappears (USB antenna lost, reset by the driver) | `/sys/class/net/<interface>` is absent after a failed attempt or at the interface check. | Radio failure, whatever hostapd reported. No immediate new start. The pauses of 5 s and 10 s give the antenna time to come back. After the third failed round: quarantine with a radio fault, thus USB recovery. | Same as above. |
| hostapd stops with another exit status | Exit status of the child process, without a radio symptom in its output. | Rollback. No retry. The reservation stays valid. | `state: start_failed`, `error.code: 1013`, `error.stage: hostapd`. |
| Another stage fails: Internet block, gateway address, DHCP, captive portal, NAT, isolation, host guard | The command or the process of the stage fails. | Rollback of the full access point. No retry. The reservation stays valid. | `state: start_failed`, `error.code: 1013`, `error.stage` is the stage. |
| The rollback fails (a process or a rule can still be there) | `release_device()` fails. | Quarantine. USB recovery only if the cause was a radio failure or the interface is gone. | `404` with `reservation_invalidated`. |
| An unexpected exception occurs in a start | `run_startup` and the create job catch every exception. | Rollback, then `start_failed`. The job always has a result. | `state: start_failed`, `error.code: 1013`. |

**While an access point runs** ([section 7](#7-after-the-start-watchdog))

| Fault | How the server finds it | What the server does | What the API client sees |
|---|---|---|---|
| hostapd stops | The watcher thread of the antenna reads the exit status of the process every 5 s. A lost control connection starts this check after 0.5 s. | It writes the last 40 output lines of hostapd to the journal. It restores the access point with the same settings. Budget: 3 restores in 60 minutes for each antenna. | `state: restoring_ap`. A create answers `409 / 1009`. The clients disconnect. `restarts.ap` increases. |
| hostapd hangs, or the access point is not `ENABLED` | `STATUS` on the control connection, 1 s. Three answers "not `ENABLED`" in sequence (15 s), or six probes without an answer in sequence (30 s). | Same restore as above. | Same as above. |
| The restore fails with a radio failure, or the access point fails again after the budget is used | Result of the new start; count of restores in the window. | Quarantine with a radio fault, thus USB recovery for a USB antenna. | `404` with `reservation_invalidated`. `GET /status` is `degraded` (`antenna_quarantined`). |
| The restore fails for another cause, or its cleanup fails while the interface is present | Result of the new start or of the cleanup. | New attempt after 15, 30, 60, 120 s, then every 300 s. A second failed cleanup in sequence: quarantine without USB reset. | `state: restore_failed`. The API client can wait, stop the access point or send a create. |
| dnsmasq stops | The watcher thread reads the exit status of the process every 5 s. | It starts dnsmasq again and keeps the leases. Budget: 3 restarts in 60 minutes. If the budget is used or the restart fails, it restores the full access point. | `state: restoring_dhcp`, then possibly `dhcp_failed` for one tick. `restarts.dhcp` increases. |
| The gateway address, `net.ipv4.ip_forward`, the NAT rules, the Internet block rules or the isolation rules are gone (for example after a firewall reload) | Check every 30 s on a healthy access point. | Repair in place and a `WARNING` in the journal. The access point is not interrupted. | Nothing. `restarts` does not change. |
| The captive portal server, its rules, or the host guard are gone | Same check every 30 s. | Restore of the full access point, through the restore budget. | `state: restoring_ap`; `restarts.last_reason: network_check_failed`. |
| A radar event on a DFS channel | The `STATUS` answer shows state `DFS` or another channel. | This is not a fault. The watchdog counts no miss for a maximum of `dfs_ready_seconds` of the antenna (75 s by default) and records the new channel. | The access point stays. Its answer shows the channel that hostapd uses. |
| The USB antenna disappears | hostapd stops or does not answer; then the cleanup or the new start finds that the interface is absent. | The cleanup skips the interface reset. Quarantine with a radio fault, then USB recovery. If the interface stays absent, the antenna becomes `unavailable` and discovery retires it. | `404` with `reservation_invalidated`. |
| The USB antenna comes again with the same name, as a new radio (a short USB disconnection) | At each tick (5 s), before the probe and the repairs: the `ifindex` of the interface and the index of its `phy` (`/sys/class/net/<interface>/`) are not the values of the start (USB-1). | It stops the access point at once: hostapd on the new radio can make the firmware time out and stall the host. Quarantine with a radio fault, then USB recovery. No repair in place on a new radio. | `404` with `reservation_invalidated`. The antenna is `recovering`, then `free` or `unavailable`. |

**Stop, release and expiry** (sections [4](#4-reservation-lifecycle) and
[5.3](#53-rollback-and-teardown))

| Fault | How the server finds it | What the server does | What the API client sees |
|---|---|---|---|
| hostapd does not stop (blocked in the kernel after a firmware timeout of the driver) | No exit 2 s after `SIGTERM` and 2 s after `SIGKILL`. | Stop requested by the API client: the server repeats the stop every 2 s for a maximum of 15 s. NAT, host guard and isolation stay until hostapd stops. The watchdog does not repair this access point. | `503 / 1012` with `Retry-After: 5`; `state: stop_failed`. |
| The cleanup of a release or an expiry fails | `release_device()` fails. | The reservation ID ends. The antenna stays held and is not allocatable. The server repeats the cleanup after 5, 15, 60 s, then every 300 s. | The release answers `200`. `GET /status` is `degraded` (`cleanup_failed`). |
| A start runs when a stop, a release or the shutdown arrives | The cancel event of the create job. | The wait for hostapd and the pauses stop at the next check. The start rolls back. | `200` for the stop or the release. A stop answers `503 / 1006` if the rollback is not complete after 30 s. |

**Antenna and host**

| Fault | How the server finds it | What the server does | What the API client sees |
|---|---|---|---|
| A quarantined USB antenna | Quarantine with a radio fault ([section 8](#8-quarantine-and-automatic-usb-recovery)). | A maximum of 10 rounds, a minimum of 60 s apart: `usbreset` of that one USB device, verification, and a probe access point with DHCP. | Reserve: `503 / 1002` with `Retry-After: 10` if no other antenna is free. `state: recovering`. |
| A quarantined antenna without USB recovery, or after 10 failed rounds | State `unavailable`. | A probe without USB reset after 30, 60, 120, 300, 600 s, then every 900 s ([section 8.1](#81-re-probe-of-unavailable-antennas)). A good probe makes the antenna allocatable again. | Reserve: `503 / 1003` if no antenna is usable. `state: unavailable`. |
| The interface of a free antenna is gone | Discovery does not find it for 4 scans (approximately 2 minutes). | Discovery retires the antenna. If the interface comes back, discovery adds it as a new antenna. | The antenna leaves `GET /antennas`. |
| A host command does not end | Each command has a time limit (8 s by default, 1 s for a status probe, 15 s for `usbreset`). `iptables` waits a maximum of 5 s for the xtables lock. | `SIGKILL`. The operation fails as a command failure and its caller rolls back or tries again. | The result of the operation that failed (see the tables above). |
| A host command stays blocked in the kernel | No exit 2 s after `SIGKILL` (`CommandStuck`). | The operation fails and releases the antenna lock. The server keeps a count of these processes. It does not restart itself ([section 12](#12-known-limitations)). | `GET /status` is `degraded` (`command_stuck`, `checks.commands.stuck`). |
| A slow operation holds an antenna | An API request waits a maximum of 5 s for the antenna lock. The watchdog waits a maximum of 1.5 s. The expiry loop does not wait. | The request ends without a change. The loop skips the antenna until its next pass. `GET /status` never waits. | `503 / 1006` with `Retry-After: 2`. |
| A background loop stops | Each loop records a heartbeat. No heartbeat for 3 minutes. A restore of the watchdog records the heartbeat while it waits for hostapd: a long restore on a DFS channel is not a stopped loop. | The pings to systemd stop only when no reservation is valid and no USB recovery runs. Then systemd restarts the service. | `GET /status` is `degraded` (`loop_stalled`, `checks.loops.stale`). |
| An exception occurs in a background loop | Each loop catches every exception. | The loop writes the traceback one time for a repeated error and continues. | Nothing. |
| The service stops without a shutdown | systemd (`Restart=always`, `RestartSec=10s`). | The new process removes the rules, the processes, the files and the `wilab-ifbN` devices of the previous run ([section 2](#2-start-of-the-service-and-antenna-discovery)). Reservations and quarantine are lost. | `404` with `reservation_not_found` for an old reservation ID. |
| The wall clock changes (NTP correction, a VM that continues after a pause) | Not applicable. | Expiry uses the monotonic clock (STAB-5). No reservation expires early or late. | Nothing. |
| systemd-networkd, NetworkManager or `wpa_supplicant` takes an antenna | Startup prechecks; a check when discovery adds an antenna. | A rule in `/run` makes the antennas unmanaged for systemd-networkd. For NetworkManager and `wpa_supplicant` the server only writes a warning ([section 10](#10-host-state-and-files)). | Nothing. |

### Times in the API

This is a rule for all the code. Each time that the API sends obeys it.

**The format.** A time is a string in UTC, in whole seconds, with a `Z` suffix:
`YYYY-MM-DDTHH:MM:SSZ`, for example `2026-12-01T23:00:49Z`. The string always has 20
characters. It has no fraction of a second and no offset such as `+00:00`. A time that is not
known is `null`. The contract for the API client is in the
[API reference, Rules for all the operations](api/4.2.0/api-4.2.0.md#rules-for-all-the-operations).

**Two types of time.** The server keeps each time in Unix seconds, with a fraction. The
conversion to the API string removes the fraction in one of two directions:

| Type | Function in `wilab/timestamps.py` | Rounding | Fields |
|---|---|---|---|
| An event: something that occurred | `utc_timestamp` | Down to the second | `started_at`, `checked_at`, `restart_required.since`, `restarts.last_at`, `quarantines.last_at`, `last_usb_reset_at` |
| A deadline: a time in the future that an API client can wait for | `utc_deadline` | Up to the next second | `expires_at`, `frees_at`, `next_available_at`, the expiry on the portal page |

**Why.**

- One format with one length: an API client can read it with a fixed format, also
  `%Y-%m-%dT%H:%M:%SZ`. It can also compare two times as strings. Before 4.1.0 the time
  had microseconds, but not when the fraction was exactly 0. Thus the length changed.
- An event that is rounded down is never later than the event.
- A deadline that is rounded up is never earlier than the deadline. If an API client waits
  until `next_available_at` or `frees_at`, it does not arrive too early. If it arrives too
  early, it gets the same refusal again.
- The difference from the real time is less than 1 s. The durations (`expires_in`,
  `next_available_in`, `Retry-After`) are whole seconds too.
- The expiry itself does not use these strings. It uses the monotonic clock (STAB-5).

**How to add a time to the API.**

1. Keep the time in Unix seconds (`time.time()`) or as `None`.
2. Select the type: an event or a deadline. Use the table above.
3. Convert the time with `utc_timestamp` or `utc_deadline`. Do not format a time in other
   code.
4. Add the field to the table above.
5. In the examples of Swagger and of `docs/api/<version>/api-<version>.md`, show whole seconds.

`test_timestamps.py` checks the two functions. It also makes sure that no other module of
`wilab/` formats a time (`isoformat`, `fromtimestamp`, `strftime`, `gmtime`). The name of a
hostapd debug report is the only exception, because it is a file name and not an API time.

## 2. Start of the service and antenna discovery

Wi-Lab starts **without antennas**. A discovery service starts with the API. It finds the
antennas and continues to look for new antennas during the full life of the process.

**Startup prechecks** ([wilab/precheck.py](../wilab/precheck.py)) run before the service loads
the configuration. A `fatal` result stops the service with exit code `78`. A `config.yaml` that
is not valid also stops it with exit code `78`, with the cause in a `CRITICAL` line. The unit has
`RestartPreventExitStatus=78`, thus systemd leaves it `failed` with the cause in the journal and
does not restart it. A `warning` goes to the journal and the service starts. If there is no
result, the journal shows `Startup prechecks passed`.

| Check | Level | When |
|---|---|---|
| `root` | fatal | The service does not run as root |
| `commands` | fatal | A command that the service runs is missing (`hostapd`, `hostapd_cli`, `dnsmasq`, `iw`, `ip`, `tc`, `iptables`, `ip6tables`, `udevadm`, `usbreset`, `modprobe`, `networkctl`, `sysctl`, `kill`, `ss`) |
| `network_manager` | warning | NetworkManager is active (not supported, see [section 10](#10-host-state-and-files)) |
| `wpa_supplicant` | warning | `wpa_supplicant` manages a Wi-Lab antenna (`/run/wpa_supplicant/<interface>` exists). Discovery does this check when it adds the antenna, one time for each antenna |
| `leftover_rules` | warning | Wi-Lab iptables rules of a previous run exist (the cleanup at the start removes them) |

```mermaid
sequenceDiagram
    autonumber
    participant SD as systemd
    participant M as main.py
    participant C as config.py
    participant U as Uvicorn
    participant L as lifespan (AppContext)
    participant NM as NetworkManager
    participant D as device-discovery thread
    participant DR as DeviceRegistry

    SD->>M: start wi-lab.service
    M->>M: log version, startup prechecks (fatal: exit 78)
    M->>M: host impact warning
    M->>C: load_config()
    C->>C: read config.yaml and validate (antenna labels only)
    C-->>M: AppConfig
    M->>M: create_app(config): AppContext.build(config)<br/>makes an empty DeviceRegistry and every manager, starts no thread
    M->>U: run app on 0.0.0.0, port api_port
    U->>L: lifespan startup: AppContext.start()
    L->>L: remove NAT, captive portal and host guard rules of a previous run
    L->>L: stop orphan hostapd/dnsmasq, empty the runtime directories,<br/>delete wilab-ifb devices (STAB-4)
    L->>L: set regulatory domain (iw reg set)
    L->>NM: start the expiry thread (every 5 s)
    L->>NM: start the watchdog and the re-probe loop
    L->>D: start device discovery
    L->>L: start the health-checks thread and, under systemd, the watchdog pings
    L->>SD: READY=1
    L-->>U: ready, serve requests
    D->>DR: first scan, immediately: add the antennas found
    loop for the full life of the process
        D->>D: wait 5 s while no antenna is managed, otherwise 30 s
        D->>DR: scan again: retire gone antennas, add new antennas
    end
```

Notes:

- `main.py` loads the configuration one time and builds the application with it. The
  `AppContext` and discovery use that same object (ARCH-5).
- Until the first scan adds an antenna, a reservation request gets `503 / 1003`. The first scan
  runs when the API starts, thus this time is usually short.
- `AppContext.build()` makes the `DeviceRegistry` and gives it to `NetworkManager`,
  `ReservationManager` and discovery. `ReservationManager` gets these functions of
  `NetworkManager`: `release_device` (cleanup), `cleanup_due`, `cleanup_wait`, `cancel_start`
  (before a release) and `forget_finished_start` (at expiry). No constructor starts a thread.
- `start()` does the steps of the diagram in this fixed order. `stop()` stops them at shutdown
  ([section 9](#9-expiry-and-shutdown)).
- The managed antennas exist in one place, the `DeviceRegistry` (ARCH-4). Reservations
  use its order for `antenna_selection`. The subnet allocator gives subnets in its order. `GET /status` lists
  it. Each `Device` has its lock. No other object keeps a list of antennas, and the
  configuration never changes at runtime.
- The watchdog subscribes to the registry when it starts. The registry starts one watcher
  thread for each antenna, also for an antenna that discovery adds later.
- A request handler gets the managers from `request.app.state.context`. Code outside a request
  (discovery, watchdog, `main.py`) gets them explicitly. There is no singleton at module level.

### Discovery service

```mermaid
flowchart TD
    S["device-discovery thread starts with the API"] --> SC["scan now<br/>(only the first scan logs configuration warnings)"]
    SC --> RT["retire antennas whose interface is gone<br/>for 4 scans, if nothing holds them"]
    RT --> A{"new antennas that support AP mode?"}
    A -->|yes| ADD["reset the interface, add to the DeviceRegistry<br/>(the watchdog starts to monitor them), fill the channel cache"]
    A -->|no| N
    ADD --> N{"no antenna managed?"}
    N -->|yes| F["wait 5 s"]
    N -->|no| SL["wait 30 s"]
    F --> SC
    SL --> SC
    F -.->|shutdown| X["stop"]
    SL -.->|shutdown| X
```

Each scan (`DeviceDiscovery.scan()`) does these steps:

1. It takes the scan lock, thus only one scan runs at a time.
2. It retires each antenna whose interface was absent for 4 scans in sequence, if nothing holds
   the antenna ([section 12](#12-known-limitations)).
3. It reads `customize_antennas` from `config.yaml` again. Thus new display names and new `disable` and
   `enable_dfs_channels` values apply to antennas that it finds later.
4. It finds the Wi-Fi interfaces. It keeps only those that are not managed (by interface and by
   phy), not disabled and not the upstream interface.
5. It writes the rule that keeps systemd-networkd away from the antennas
   ([section 10](#10-host-state-and-files)) and does the `wpa_supplicant` check.
6. It resets the interface of each new antenna (below). A reservation cannot get the antenna
   before the reset. The scan reads the labels from the file for this scan only and does not
   change the loaded `AppConfig`.
7. It adds the new antennas to the `DeviceRegistry`. The antennas already in the registry keep
   their position and their subnet. Then it starts a `channel-cache-scan` thread that fills the
   channel cache.

A scan never disables or renames a managed antenna. For that, restart the service. If a scan
fails (for example because `config.yaml` is not valid), discovery writes the error one time and
tries again at the next interval. The scans after the first one log at debug level, thus they
do not fill the journal.

The cost of a scan is small. On a host with two USB antennas, a scan took approximately 30 ms
of wall time and 20 ms of CPU time, with 7 short commands (`ip`, `iw`, `udevadm`). A scan does
not take the lock of a managed antenna and does not touch its interface. Thus it does not
disturb the access points that run.

**Cleanup after an unclean shutdown (STAB-4).** At the start of the service, before
discovery, `cleanup_runtime()` (`wilab/runtime_cleanup.py`) does this:

- It stops the hostapd and dnsmasq processes whose arguments point into `/run/wilab/hostapd` or
  `/run/wilab/dnsmasq`. It also looks in the `/tmp/wilab-*` directories that versions before
  4.0.0 used. Such processes stay only when systemd does not run the service.
- It empties those directories and removes the old `/tmp` directories. If one of these
  directories is a symbolic link, it removes only the link and writes a warning. Each user can
  write in `/tmp`, thus root does not delete the files of the target.
- It deletes the `wilab-ifbN` devices. QoS gives its upload devices the name `wilab-ifbN` for
  this purpose. Other software can own `ifbN` devices, thus Wi-Lab does not touch them.

When discovery adds an antenna, `reset_interface()` takes the antenna lock one time. It sets
the interface down and to managed mode, and removes its IPv4 addresses and its `root` and
`ingress` qdiscs. Thus a netem rule or a gateway address of the previous run cannot degrade the
next access point or move its subnet.

### Antenna detection

```mermaid
flowchart TD
    A["iw dev: list phy and interfaces"] --> B{"phy supports AP mode?<br/>(iw phy info)"}
    B -->|no| X1["skip"]
    B -->|yes| C{"udev initialized and<br/>INTERFACE, IFINDEX, ID_NET_NAME<br/>agree with the current name?"}
    C -->|"no, udev renames it"| W["wait 0.25 s and list again<br/>(a maximum of 5 snapshots)"]
    W --> A
    C -->|yes| P["read USB port and driver from sysfs<br/>(2-1:1.0 belongs to port 2-1)"]
    P --> E{"interface has a default route<br/>or is upstream_interface?"}
    E -->|yes| X2["skip"]
    E -->|no| F{"listed with disable: true?<br/>(excludes the full phy)"}
    F -->|yes| X3["skip"]
    F -->|no| G{"managed, or another interface<br/>of the same phy selected?"}
    G -->|yes| X4["skip"]
    G -->|no| H["add a Device<br/>display_name from config or interface name"]
    H --> O["order in one scan: configured entries first<br/>(config order), then the others in name order"]
```

Discovery skips an interface that udev still renames. It never saves the interface with its
temporary kernel name. The next scan finds the interface with its final name.

If only the name is different from the name that udev suggests (`ID_NET_NAME`) for 3 scans in
sequence, udev will not rename it (a custom udev rule or a naming policy keeps the kernel
name). Then discovery uses the interface as it is and writes one warning (BUG-5). The
first scan logs the skipped interfaces at `INFO`.

**Wi-Fi interfaces that the host uses.** `disable: true` excludes an interface on every scan,
in any state. Without it, only the default route protects a Wi-Fi interface that the host uses
as a client, and that route exists only while the interface is connected. If the interface is
disconnected during a scan, Wi-Lab can add it and use it for an access point. Thus list such
interfaces with `disable: true`. Recommended: do not connect the Wi-Lab host through Wi-Fi.

**Subnets.** `SubnetAllocator` examines the `/24` subnets from `dhcp_base_network` in the order
of the registry. It skips a subnet that overlaps an IPv4 route of the host or the subnet of
another antenna. It checks the routes before each start of an access point. It uses the
previous subnet of the antenna again if that subnet is still safe. A new antenna goes at the
end. An access point that runs keeps its subnet.

### DFS channels

The 5 GHz channels 52 to 144 are shared with radar (DFS). Before an access point transmits on
one of them, the radio must listen for radar (CAC, about 60 s). It must also continue to listen
while the access point runs. The driver of the antenna does this check, not hostapd and not
Wi-Lab.

The channel list of `iw phy <phy> channels` does not tell if the driver can do the check. The
flag `radar detection` of a channel only says that the regulations require a check on this
channel. A station can use the channel without a check, because the access point does it. Thus
the driver lists the channel also when it cannot do the check.

`ChannelManager` (`wilab/wifi/channels.py`) offers a DFS channel only when the two conditions
that follow are true:

1. The antenna has `enable_dfs_channels: true` in `config.yaml`. This field is optional. The
   default is `false`, also for an antenna that is not in `config.yaml`.
2. The driver can do the radar check of an access point. `parse_phy_capabilities` reads it from
   `iw phy <phy> info`:
   - an interface combination that contains `AP` has `radar detect widths`. Wi-Lab offers a DFS
     channel only at these widths;
   - or the driver has the extended feature `DFS_OFFLOAD` (the firmware does the check). Then
     each width is permitted.

If the first condition is true and the second is false, the log of the service gives a warning.
`GET /antennas/{interface}/capabilities` does not list a channel that is not offered, and a
create that asks for it gets `422`. The message of the `422` tells which condition is false.
`band_options` and `validate_network` use the same rule, thus a choice from the list is never
refused.

If a driver gives the radar check but the kernel refuses it, hostapd writes `nl80211: Failed to
start radar detection`. The start then fails without a retry, because each new attempt gets the
same answer. The message of `start_failed` says that the driver refused the radar check.

The antennas of the lab (`mt7921u` and `rtw89_8852be`) cannot do the radar check. On channel 52
the kernel refused it with `-16` (EBUSY) on the three antennas (manual test of 2026-12-02).

## 3. Concurrency model

The route handlers are synchronous (`def`). Starlette runs them in its pool of worker threads
(40 threads by default), not in the event loop. Thus a Linux command blocks only one worker
thread.

The start of an access point runs in its own `create-<interface>` thread (`StartJob` in
`NetworkManager.start_jobs`):

- The create answers `202` immediately.
- `GET /access-point/{reservation_id}` reads the job and does not wait for the antenna lock.
- A release or a stop sets the cancel event of the job first (`cancel_start`), thus it never
  waits for a long start. The wait for hostapd and the pauses examine this event.
- The job answers no request, thus it raises no HTTP error. `_run_start` returns a
  `StartOutcome`: `started`, `cancelled`, `ended` (the reservation ended) or `start_failed`
  (with the `1013` error). `_run_job` stores it for `GET /access-point/{reservation_id}`.

The unit tests use the same path: `create_network` in `tests/unit-tests/conftest.py` sends the
create and polls the result.

```mermaid
flowchart TB
    subgraph EventLoop["Main thread"]
        EL["Uvicorn asyncio event loop"]
    end
    subgraph Pool["Starlette worker threads"]
        H1["request handler"]
        H2["request handler"]
    end
    subgraph Background["Daemon threads"]
        EX["network-expiry (5 s)<br/>stop expired access points, clean expired reservations"]
        WDT["ap-watchdog-INTERFACE (5 s, or sooner on a wake-up)<br/>one for each antenna"]
        HM["hostapd-ctrl-INTERFACE<br/>one for each access point: events, PING, reconnection"]
        UR["usb-recovery-INTERFACE<br/>one for each USB antenna in recovery"]
        RP["unavailable-reprobe (5 s)<br/>probe unavailable antennas with backoff"]
        DS["device-discovery<br/>every 5 s while no antenna, then every 30 s"]
        CC["channel-cache-scan<br/>one for each scan that adds antennas"]
        HC["health-checks (10 s)<br/>host commands for GET /status"]
        CJ["create-INTERFACE<br/>one for each asynchronous create"]
        SN["systemd-watchdog (20 s)<br/>pings systemd while every loop runs"]
    end
    subgraph Children["Child processes"]
        HP["hostapd (foreground child, one for each access point)"]
        DQ["dnsmasq (foreground child, one for each access point)"]
        SC["short commands: ip, iw, hostapd_cli,<br/>iptables, tc, udevadm, usbreset"]
    end
    EL --> Pool
    Pool --> Children
    Background --> Children
```

Other threads: `child-output-<pid>` reads the output of each hostapd, `shutdown-<interface>`
releases one antenna at shutdown, `captive-portal-<interface>` is the web server of a captive
portal, and `qos-profile-<interface>` runs a QoS profile.

### Locks

| Lock | Owner | What it protects |
|---|---|---|
| Antenna lock (one `RLock` for each antenna) | `Device.lock`, through `DeviceRegistry.lock()` | Start, stop, status, cleanup, watchdog restore and USB recovery of one antenna. Two different antennas never wait for each other. |
| Store lock | `ReservationManager._lock` | The reservation maps, the idempotency keys and the quarantine state. Held for a short time only. A request that repeats an idempotency key that runs waits on `_key_done`, which releases the lock during the wait. |
| Firewall lock | `NetworkManager._firewall_lock` | The iptables changes (NAT, isolation, captive portal, host guard) that all antennas share, and the firewall reads of the health checks (`firewall_status()`). Thus a read never collides with a change. |
| Scan lock | `DeviceDiscovery._scan_lock` | One antenna scan at a time. |
| Job lock | `NetworkManager.start_jobs_lock` | The map of create jobs. Held for a short time only. |

Every `iptables` call goes through `execute_iptables()`, which adds `-w 5`. With the legacy
backend, iptables then waits a maximum of 5 s for the global xtables lock (Docker, ufw or
fail2ban also take it) and does not fail immediately (NET-1). The nf_tables backend
accepts `-w` and ignores it.

Rules:

- The lock order is **antenna lock, then store lock**. Code never waits for an antenna lock
  while it holds the store lock.
- `hold_reservation()` takes the antenna lock and checks again that the reservation is still
  the current one. Thus a concurrent release cannot free the antenna in the middle of an
  operation.
- An API request waits a maximum of `DEVICE_BUSY_TIMEOUT` (5 s) for the antenna lock. Then it
  answers `503 / 1006` with `Retry-After: 2` (RACE-1). Thus API clients that poll cannot
  fill the worker threads behind a slow start.
- The create job (`_run_start`, in its own thread) waits without a limit (`wait=True`). It
  holds the antenna lock for the full start, the pauses included. The `POST` itself never waits
  for the lock.
- A release (`DELETE /reservations/{reservation_id}`) cancels a start that runs, then waits for
  the antenna lock without a limit. It never answers `1006`.
- The expiry loop tries the lock and does not wait. It skips a busy antenna until its next
  pass.
- The watchdog waits for the lock for a maximum of 1.5 s (`LOCK_WAIT`). If an operation holds
  the lock for more time, the watchdog skips the antenna until its next pass. Without the wait,
  API clients that poll `GET /access-point/{reservation_id}` kept the lock almost all the time,
  and the watchdog did not check the antenna (FS-17).
- `GET /access-point/{reservation_id}` runs `iw` under the lock for the clients, the channel
  width and the TX power. Two reads in 1.5 s of the same antenna use the same answer.
- `GET /api/v2/status` reads snapshots. It never waits for an antenna lock, never runs a
  cleanup and never runs a host command: the health checks come from the `health-checks`
  thread.

## 4. Reservation lifecycle

```mermaid
stateDiagram-v2
    state "Free" as Free
    state "Reserved" as Reserved
    state "Release in progress (cleanup with the antenna lock)" as Releasing
    state "Held by a failed cleanup (ID ended, not allocatable)" as Held
    state "Quarantined, recovering" as Recovering
    state "Quarantined, unavailable" as Unavailable

    [*] --> Free
    Free --> Reserved: POST reservations
    Reserved --> Reserved: create, stop, restore of the access point
    Reserved --> Releasing: DELETE reservation or expiry
    Releasing --> Free: cleanup completed
    Releasing --> Held: cleanup failed (the release answers 200)
    Held --> Releasing: background cleanup due (5, 15, 60, 300 s)
    Reserved --> Recovering: quarantine with a radio fault on a USB antenna
    Reserved --> Unavailable: quarantine without USB recovery
    Recovering --> Free: reset and probe verified
    Recovering --> Unavailable: 10 rounds failed
    Unavailable --> Free: re-probe passed (30 s, then backoff to 15 min)
```

- A reservation holds `reservation_id` (8 hexadecimal characters), `device_id`, its expiry
  (`None` when unlimited), a count of releases in progress, and the counts of the watchdog
  repairs. The server counts radio failures for each create request, not for each reservation.
- **Expiry uses the monotonic clock** (STAB-5). The `expires_at` that the API shows is a
  wall-clock time, calculated one time. A change of the wall clock does not move the expiry.
- **Allocation** selects one antenna that is not reserved and not quarantined. The setting
  `antenna_selection` gives the rule: `sequential` (the first in the order of the registry),
  `round_robin`, `least_reserved` or `random`. A request can also name one antenna (`interface`). If no antenna is
  free, the server first cleans the expired reservations. Then it answers:

  | State of the antennas | Answer |
  |---|---|
  | One or more antennas are in USB recovery | `503 / 1002` with `Retry-After: 10` |
  | All antennas are quarantined and none recovers, or no antenna is managed | `503 / 1003` |
  | Other cases (the usable antennas are reserved, or held by a failed cleanup) | `409 / 1005` with the time of the next expiry or the next cleanup |

- **Expiry** has two paths. When a request uses an expired ID, the server cleans it and the
  request gets `404`. The expiry loop also cleans expired reservations every 5 seconds.
- **Release** does the cleanup first and frees the antenna only if the cleanup is successful.
  It always answers `200`. If the cleanup fails, the ID ends but the antenna stays held until
  a background cleanup is successful.
- **Ended IDs.** The server remembers an ended ID for one hour (`ENDED_TTL`) with the cause
  (`reservation_released`, `reservation_expired`, `reservation_invalidated`). Each call with
  that ID answers `404` with that `detail.reason`. An ID that is not known, or that ended
  earlier, answers `reservation_not_found`.
- **Idempotency key.** `POST /reservations` requires the header `Idempotency-Key`. The route
  reads it with a FastAPI `Header` parameter: it is not a field of the body, and the answer does
  not contain it. The API client makes a new key for each new reservation. After a lost answer,
  it sends the same request with the same key. The store keeps a map from each key to its reservation ID and its body
  (`duration_seconds`, `interface`):

  | Request with a key | Answer |
  |---|---|
  | The key is not known | A normal reservation. The store keeps the key only if the reservation is made. |
  | Same key, same body, the reservation is valid | `200` with the same reservation. No second antenna. |
  | Same key, different body | `409 / 1014`, `ended_reason: null`. |
  | Same key, the reservation ended | `409 / 1014`, `ended_reason` is the reason of the ended ID. |
  | Same key while the first request with that key runs | It waits for the first request (a maximum of 10 s, `KEY_WAIT_TIMEOUT`), then answers as above. After 10 s: `503 / 1006` with `Retry-After: 2`. |

  The wait uses a condition of the store lock (`_key_done`) and a set of the keys that run
  (`_pending_keys`). Thus two requests with the same key never reserve two antennas. The store
  forgets a key when its ended ID leaves the ended IDs (`ENDED_TTL`, one hour). Like the
  reservations, the keys are in memory only. The client procedure is in
  [API client guide, 12](api/4.2.0/api-client-guide-4.2.0.md#12-what-to-do-after-a-lost-answer).
- **Backoff of a failed cleanup (WD-6).** When the cleanup of an antenna fails, the expiry loop
  tries again after 5, 15, 60 s, then every 300 s (`CLEANUP_BACKOFF`), not every 5 s. An
  explicit release by the API client always does a real cleanup attempt. The server writes the
  full traceback one time for each series of failures, then short warnings. From the third
  failure in sequence, the log level is `ERROR`. A successful cleanup after failures also goes
  to the journal.
- **Quarantine** removes the reservation and blocks the antenna in one operation of the store.
  Thus the ID answers `404` and the antenna is not allocatable.
- The recovery worker or the periodic re-probe makes a quarantined antenna allocatable again
  without a restart of the service ([section 8](#8-quarantine-and-automatic-usb-recovery)).
- All this state is in memory. A restart of the service loses the reservations and the
  quarantine. It does not repair an antenna that fails.

## 5. Start of an access point

What the API client sends and how it reads the result is in the
[API client guide](api/4.2.0/api-client-guide-4.2.0.md). This section describes the server.

### 5.1 Request pipeline

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant R as network.py route
    participant RM as ReservationManager
    participant CH as ChannelManager
    participant NM as NetworkManager
    participant HA as HostapdManager
    participant OS as ip / iw / hostapd
    participant DH as DhcpServer
    participant FW as iptables (firewall lock)

    C->>R: POST /access-point/{id}
    R->>R: require_token (401)
    R->>RM: resolve_reservation (404 with the reason)
    R->>R: validate body: SSID, password, channel/band (422)
    R->>R: watchdog repairs this access point? (409 / 1009). Same body starts or runs? (202 / 200)
    R->>R: other body starts or runs? (409 / 1008). Last stop incomplete? (409 / 1012)
    R->>CH: validate_network (422)
    R-->>C: 202 starting, the create job thread does the rest
    R->>RM: (job) hold_reservation: take the antenna lock, check again
    R->>NM: (job) start_network(allow_internal_retry = first round, cancelled)
    NM->>NM: managed antenna, no access point active
    NM->>NM: release_device: remove what a failed start left
    NM->>NM: select a free subnet, gateway .1
    NM->>OS: check that the interface exists
    NM->>CH: validate_network again, select the channel block
    opt internet disabled
        NM->>FW: stage internet_block: block Internet
    end
    NM->>FW: stage host_guard: add the host guard chain
    NM->>FW: stage isolation: add the isolation rules, all or nothing
    NM->>HA: stage hostapd: start(ssid, channel, band, encryption, ...)
    HA->>HA: write hostapd.conf (ssid2 in hex) in a private directory with the control socket
    HA->>OS: ip link down, iw set type managed, ip addr flush
    HA->>OS: start hostapd -d as a foreground child
    loop until ENABLED, DISABLED or time limit (by default 10 s, 75 s for DFS)
        HA->>OS: process alive? hostapd_cli status on the private socket
    end
    HA-->>NM: access point enabled on this interface
    NM->>OS: stage gateway: ip addr add
    NM->>DH: stage dhcp: write config, dnsmasq --test, start dnsmasq as a foreground child, check that it did not stop and that its DHCP socket is bound to the interface
    opt captive_portal
        NM->>FW: stage captive_portal: install the portal chains, then start the portal web server
    end
    opt internet enabled
        NM->>FW: stage nat: enable NAT
    end
    alt a stage failed
        NM->>NM: release_device rollback
        NM->>NM: internal retry (a maximum of 3 starts), or raise StartupFailure
    end
    NM->>OS: set the TX power level (a failure is only a warning)
    NM->>NM: active[antenna] = ActiveNetwork
    NM-->>R: status (the job ends, GET /access-point/{reservation_id} shows the access point)
```

Before the stages, `_start_network` selects the subnet and examines the interface. If they fail,
`error.stage` is `subnet` or `interface`.

- **`subnet`.** The selection reads the host routes (`ip -j -4 route show table all`, 5 s). A
  driver that waits for its firmware can hold the kernel network lock (RTNL), and `ip route`
  waits for the same lock. Thus a read that fails or times out is repeated: a maximum of 3
  reads, 2 s apart (`SUBNET_ATTEMPTS`, `SUBNET_RETRY_DELAY`). Only the first start of a create
  repeats the read (`allow_internal_retry`): the later rounds read one time. Thus the worst case of
  a create on a channel that is not DFS stays at approximately 100 s. A cancel or the end of the
  reservation stops the repetition. After the last read, or if no `/24` is free, the start ends
  with `stage: subnet`. This is not a radio failure: the antenna is not quarantined (FS-25).

The stage order is the order in `StartAttempt.run()` (`wilab/wifi/startup.py`). The names in
`STARTUP_STAGES` are the values of `error.stage`:

| Order | Stage (`error.stage`) | What it does | Condition |
|---|---|---|---|
| 1 | `internet_block` | Adds the rules that block Internet for this interface. | Only when Internet is disabled |
| 2 | `host_guard` | Adds the chain that keeps the clients away from the host. | Always |
| 3 | `isolation` | Adds the isolation rules between the access points. | Always |
| 4 | `hostapd` | Prepares the interface, starts hostapd, waits for `ENABLED`. | Always |
| 5 | `gateway` | Adds the gateway address to the interface. | Always |
| 6 | `dhcp` | Starts dnsmasq, and makes sure that its DHCP socket is bound to the interface (`ss`, up to 2 s). dnsmasq does not stop when it cannot bind the socket: without this check, the access point had no DHCP (USB-1). | Always |
| 7 | `captive_portal` | Installs the portal chains and starts the portal web server. | Only with `captive_portal.enabled` |
| 8 | `nat` | Adds the NAT rules to the upstream interface. | Only when Internet is enabled |

The firewall rules that protect the host and the other access points (stages 1 to 3) are in
place before hostapd starts. Thus a client that connects immediately never finds them missing
(FS-14). These rules do not need the interface to be up.

One more value, `interface`, comes from the checks before the first stage: the interface is
not usable or `iw` cannot read its channels. NAT, isolation and host guard are part of the
start (NET-2, SEC-3). Thus an access point never reports success without its firewall.

Before these stages, the server validates the body, and no antenna is touched until then:

- The server converts the body (sections `radio`, `wifi`, `internet`, `captive_portal`, model
  `NetworkCreateBody`) to the flat `NetworkCreateRequest` that the manager uses.
  `GET /access-point/{reservation_id}` builds the `NetworkResponse` with sections from the
  internal `NetworkStatus` (API-8).
- `ssid` must be 1 to 32 bytes in UTF-8. `password` must be 8 to 63 bytes for the WPA modes.
  No control character (CR and LF included) is permitted in them. `channel` must be a standard
  channel of `band`.
- The rules between fields run in a Pydantic `model_validator`, because a field validator sees
  only the fields declared before it.
- As a second protection, the hostapd configuration contains the SSID as `ssid2=<hex>`. The
  generator refuses line breaks in the SSID, the password and the country code. Thus no value
  can add lines to `hostapd.conf`.

### 5.2 hostapd start and readiness

Wi-Lab starts hostapd as a **foreground child process** that it owns, not as a daemon. Thus
Wi-Lab knows immediately when hostapd stops, and how. The table shows how the server
classifies each result:

| What occurs | Exception | Kind |
|---|---|---|
| hostapd stops with `SIGSEGV` | `HostapdSegfault` (a subclass of `HostapdCrash`) | Radio failure |
| hostapd stops with `SIGABRT`, `SIGBUS`, `SIGILL` or `SIGFPE` | `HostapdCrash` (a subclass of `HostapdRadioFailure`). The message gives the name of the signal. | Radio failure (ARCH-11 D2) |
| hostapd stops with `SIGTERM`, `SIGKILL`, `SIGINT` or `SIGHUP` (a stop, not a crash) | `HostapdError` ("stopped by signal ...") | Not a radio failure |
| hostapd stops after its output reported a failed beacon setup and a failed interface initialization | `HostapdInitFailure` (a subclass of `HostapdRadioFailure`) | Radio failure, on every attempt and request (HAP-3) |
| hostapd stops after its output reported `Failed to request a scan of neighboring BSSes` (the firmware did not answer the scan of neighbouring networks, state `HT_SCAN`, usually `ret=-110`) | `HostapdScanFailure` (a subclass of `HostapdRadioFailure`) | Radio failure: the server retries it (seen in the long run of 2026-11-28 at 80 MHz on 5 GHz) |
| hostapd exits with another exit code | `HostapdError` | Not a radio failure |
| `ip link down`, `iw set type managed` or `ip addr flush` reaches its time limit | `HostapdRadioFailure` ("radio preparation timed out") | Radio failure |
| `hostapd_cli status` gives no answer until the time limit of the readiness | `HostapdRadioFailure` | Radio failure |
| State `DISABLED`, or not `ENABLED` on the correct interface before the time limit | `HostapdRadioFailure` ("AP not ready"), or `HostapdInitFailure` if the output shows a failed beacon setup | Radio failure |
| The start is cancelled (release, stop, shutdown) | `HostapdCancelled` | Not a failure |

Details:

- Each status probe waits a maximum of 1 s. The server checks the process between two probes,
  because `hostapd_cli` continues to wait for an answer from a hostapd that stopped.
- After `DISABLED`, Wi-Lab waits a maximum of 0.5 s (`DISABLED_SETTLE`) for hostapd to stop.
  Then it classifies from the exit status and the output. The result is the same if the probe
  saw `DISABLED` first or the exit first (HAP-2).
- The access point is ready only when `hostapd_cli` on the private control socket of the
  instance reports `state=ENABLED` and `bss[0]` equal to the interface.
- The server does not compare the SSID. hostapd prints `ssid[0]` with escapes (`\xNN` for
  bytes that are not ASCII, `\"`, `\\`), thus an SSID such as `Caffè` never agrees. The control
  directory is private to the instance, thus the state and the interface identify the access
  point. The watchdog probe uses the same rule.
- The time limit is `ready_seconds`. It is `dfs_ready_seconds` when the channel block contains
  a 5 GHz DFS channel (52 to 144), because of the radar check. Both are in the section
  `access_point_start` of `config.yaml`: 10 s and 75 s in `config.example.yaml`.
- A kernel driver can have its own limits in `access_point_start.drivers`. The limits of an
  antenna come from its driver (`Device.driver`), else from the default values
  (`NetworkManager.start_limits`). Some drivers need more time to set the beacon: an
  `rtw88_8822bu` antenna on a USB 2.0 port of a virtual machine needs about 14 s. The journal
  shows the limits of each antenna when discovery adds it.
- The configuration enables `ieee80211d` on all bands and `ieee80211h` on 5 GHz.

Wi-Lab assigns the gateway and starts DHCP only after the access point is ready. The order is
**access point → gateway → DHCP**.

**Diagnostics.** When the readiness fails, Wi-Lab writes one `hostapd startup failure` record
with the interface, the elapsed time and the time limit, the presence of the socket, the last
known state, the result of the last probe, and the exit status if there is one.

- The server reads the output of the child continuously. It keeps in memory the last twelve
  event labels from a fixed list and includes them in the failure record.
- It also keeps the last 80 output lines. When a start fails, and when the watchdog finds that
  hostapd stopped on an active access point, it writes the last 40 lines to the journal as one
  `WARNING` (HAP-8).
- It discards the lines that can contain keys or passwords (`PSK`, `PMK`, `key`,
  `passphrase`, ...) before it writes. The SSID can be in the lines.
- It makes no file unless `hostapd_debug_dir` is set. With that setting, it also saves a report
  with the configuration without passwords and the last 400 lines (with the same filter). It
  keeps a maximum of 100 reports.
- The diagnostics do not change the time limits or the classification. An exit status of `1`
  alone does not identify the cause.

### 5.3 Rollback and teardown

When a start fails, `release_device()` rolls it back with the usual teardown. The stop, the
release, the expiry, the watchdog and the recovery use the same teardown (`_stop_network`):

```mermaid
flowchart LR
    A["stop the QoS profile and remove the tc rules"] --> B["stop hostapd: close the control connection,<br/>SIGTERM, then SIGKILL, remove config and control socket"]
    B --> C["interface down, managed mode, remove addresses<br/>(skipped if the interface is gone)"]
    C --> D["release NAT and Internet block<br/>(only if hostapd stopped)"]
    D --> CPS["stop the captive portal: web server,<br/>then chains and sign-ins"]
    CPS --> HG["remove the host guard chain<br/>(only if hostapd stopped)"]
    HG --> E["remove the isolation rules<br/>(only if hostapd stopped)"]
    E --> F["stop dnsmasq"]
    F --> G{"did a step fail?"}
    G -->|no| H["remove from the active access points"]
    G -->|yes| I["NetworkStopError: the entry stays,<br/>the caller repeats the teardown"]
```

- Each step runs even if an earlier step fails. The error lists all the failed steps.
- Between two access points, the interface is always `managed` and `DOWN`.
- **hostapd that does not stop (REV-7).** The server sends `SIGTERM`, waits 2 s, sends
  `SIGKILL` and waits 2 s more. If hostapd is still there, it can still transmit. Thus NAT, the
  host guard and the isolation rules stay, to keep its clients away from the host and from the
  other access points. A later teardown removes them when hostapd is gone.
- **Who repeats a failed teardown (REV-9).** Only a stop that the API client requested
  marks the access point `stop_failed`, for the API client to repeat. The server repeats a
  failed rollback, expiry or background cleanup itself, with the backoff of
  [section 4](#4-reservation-lifecycle).
- **Interface gone.** If `/sys/class/net/<interface>` is absent (USB antenna lost, firmware
  failure with a USB reset by the driver, driver removed), the teardown skips the interface
  reset with a warning. It does not fail on `Cannot find device`. An interface that the kernel
  makes again starts `DOWN`, in managed mode and without addresses. The firewall, QoS and DHCP
  steps do not need the interface. Without this rule, each teardown of a lost antenna failed
  and the antenna stayed quarantined until a restart.

### 5.4 Captive portal

`captive_portal.enabled` is optional in the create request. If it is absent or `false`, nothing
of this section occurs. If it is `true`, Wi-Lab builds a `CaptivePortal` for the access point
after DHCP starts. A failure in this stage is not a radio failure: the server rolls the start
back and the job ends as `start_failed` with `error.stage: captive_portal`.

```mermaid
sequenceDiagram
    autonumber
    participant ST as Client
    participant DN as dnsmasq (captive DNS)
    participant FW as iptables wilab-cp chains
    participant PS as Portal web server (gateway:8081)
    participant NM as NetworkManager

    ST->>DN: DHCP: address, router, configured DNS server
    ST->>FW: DNS query to the configured server
    FW->>DN: DNAT to gateway:53
    DN-->>ST: every name resolves to the gateway
    ST->>FW: HTTP connectivity check (any host)
    FW->>PS: DNAT to gateway:captive_portal_port (8081)
    PS-->>ST: 302 to the portal page on the gateway
    ST->>FW: HTTPS or other forwarded traffic
    FW-->>ST: rejected (TCP reset or ICMP)
    ST->>PS: GET / shows the access point and client details
    ST->>PS: POST /login (Sign in)
    PS->>NM: MAC for the source IP: DHCP lease, else neighbour table
    PS->>FW: insert RETURN for this MAC + IP in the two chains (firewall lock)
    PS-->>ST: 303 to the portal: "signed in"
    Note over ST,FW: this client now uses the configured DNS and the<br/>Internet setting of the access point, the other clients stay captive
```

| Element | Only on an access point with a captive portal |
|---|---|
| dnsmasq | Listens on gateway:53 (`except-interface=lo`) and answers `address=/#/<gateway>`. The clients still receive the configured DNS server. |
| `nat` chain `wilab-cp-<interface>` | `PREROUTING` jumps to it first for traffic that enters the access point. `RETURN` rules for each signed-in client, then DNAT of UDP/TCP 53 to gateway:53 and of TCP 80 to gateway:`captive_portal_port` (8081). |
| `filter` chain `wilab-cp-<interface>` | `FORWARD` jumps to it first. `RETURN` rules for each signed-in client, then a reject of all other traffic. |
| Portal web server | HTTP server with threads, bound only to gateway:`captive_portal_port`. The port is 8081 in the example configuration, not 80, thus the Wi-Lab API can listen on port 80 of every address. One port is sufficient for all access points because each server binds its own gateway. If the port is in use, the start fails with a message that names the setting. A `Content-Length` that is not valid answers `400`. `GET /` shows the page, `POST /login` signs in the caller, other requests redirect to the page. |

- The chains are complete before the server adds the jump rules. Thus traffic of a client that
  is not signed in is never forwarded.
- A signed-in client goes around the portal chains only. The Internet block and NAT apply as
  for any access point. With `internet.enabled: false`, a signed-in client stays offline.
- The sign-ins are in memory. The teardown stops the web server and waits for its requests,
  then removes the chains. A sign-in cannot add rules after that.
- The watchdog restores an access point with a captive portal as such, without the previous
  sign-ins. A restart of DHCP only keeps the captive DNS mode.
- When the service starts, it removes each `wilab-cp-*` chain and each `wilab-captive-*` jump
  that a previous process left.
- The portal identifies a client by its HTTP connectivity checks. The server does not send DHCP
  option 114 (RFC 8910) and does not intercept HTTPS. A connection that was redirected before
  the sign-in keeps its translation until it closes.

## 6. Retry layers

Wi-Lab recovers from radio problems at three levels, from the fastest to the strongest. The API
client sends one create and polls. It does not repeat a create because a start failed (see the
[API client guide](api/4.2.0/api-client-guide-4.2.0.md)).

```mermaid
flowchart TD
    S["POST create: 202, create job"] --> ST["start the access point (round 1)"]
    ST --> OUT{"result"}
    OUT -->|success| OK["job removed, GET: the access point"]
    OUT -->|"radio failure of hostapd (segfault, beacon/init failure,<br/>radio or readiness time limit), round 1, fewer than 3 starts,<br/>reservation valid after the 1 s wait"| IR["layer 1: rollback, wait 1 s,<br/>start again in the same round"]
    IR --> OUT2{"result of the new start"}
    OUT2 -->|success| OK
    OUT2 -->|"radio failure again, starts left"| IR
    OUT2 -->|"hostapd failed again, no start left or reservation near its expiry"| CL
    OUT2 -->|"another stage failed"| G
    OUT -->|"not a radio failure: exit status, gateway, DHCP, captive portal,<br/>NAT, isolation, host guard, interface check"| G["start_failed, error 1013 with stage<br/>reservation kept"]
    OUT -->|"interface gone (any stage)"| CL
    OUT -->|"radio failure, no internal retry (rounds 2 and 3)"| CL["failures += 1 (this create)"]
    OUT -->|rollback failed| Q
    CL --> N{"failures"}
    N -->|"1 or 2"| T{"reservation time left for<br/>the pause and one more start?"}
    T -->|yes| P["layer 2: pause 5 s (then 10 s),<br/>one more start, same job"]
    P --> OUT
    T -->|no| REL["release the reservation as expired, no quarantine<br/>GET: 404 reservation_expired"]
    N -->|3| Q["layer 3: quarantine the antenna, invalidate the reservation<br/>GET: 404 reservation_invalidated"]
    Q --> U{"USB antenna, radio fault,<br/>not the upstream interface?"}
    U -->|yes| REC["schedule USB recovery<br/>state = recovering"]
    U -->|no| UN["state = unavailable"]
```

| Layer | Where | Cause | Limit |
|---|---|---|---|
| 1. Internal retry | In one round (`RetryPolicy` and `run_startup` in `wifi/startup.py`) | Radio failure of the `hostapd` stage, on the two bands: hostapd segfault, failed beacon setup and interface initialization (`HostapdInitFailure`), failed scan of the neighbour access points (`HostapdScanFailure`), time limit of the radio preparation or of the readiness. First round of the create only. | A maximum of 3 starts (`STARTUP_ATTEMPTS`), 1 s apart (`STARTUP_RETRY_DELAY`), while the reservation is valid. There is no time budget (REV-5): each start has its full readiness time limit. If the last start fails, the round counts as **one** radio failure. |
| 2. Paused retry | Same create job (`_start_with_retries` in `api/routes/network.py`, `CREATE_RETRY_DELAYS`) | Radio failure of a round | 3 rounds for each create, with pauses of 5 s and 10 s. Each pause occurs only if the reservation has time for the pause and one start (`ready_seconds` or `dfs_ready_seconds` of the antenna, plus `START_MARGIN` of 5 s). The job holds the antenna lock during the pauses. |
| 3. Quarantine and USB recovery | Background worker | Third radio failure of a create, a rollback that failed, or a failed watchdog restore | 10 rounds, a minimum of 60 s apart, USB antennas only. After that, and for each other quarantine, a periodic re-probe ([8.1](#81-re-probe-of-unavailable-antennas)). |

Notes:

- Layer 1 exists because these failures are short. In test runs, almost each one was successful
  on an immediate new start.
- **Durations.** A start without failures takes approximately 0.5 s. One internal retry adds
  approximately 2 to 3 s, two add approximately 5 to 6 s. With every round of layer 2 and the
  default time limits, the worst case is approximately 80 s on a channel that is not DFS
  (approximately 100 s if the read of the host routes is repeated). On a DFS channel each start
  can wait 75 s for the radar check, thus the worst case is some minutes. With a longer limit
  for a driver, the worst case is approximately 5 times the limit, plus 20 s.
- **The read of the host routes.** It is repeated inside one start (a maximum of 3 reads, see
  the `subnet` step above), not with the rounds of layer 2.
- **What is not retried.** Failures of the gateway, DHCP, captive portal, NAT, isolation and
  host guard stages, and a hostapd exit without a radio symptom, are not retried. If the
  rollback is successful, the job stays as `state: start_failed` with `error` (`1013`
  and the failed `stage`). This does not count as a radio failure. The reservation stays valid
  and keeps the antenna. A new create or a stop of the access point removes the failed job.
- **The kind belongs to the exception, not to the attempt (HAP-3, ARCH-2).** A radio
  failure is a radio failure in each round and in a watchdog restore. If a create had a radio
  failure, a later hostapd exit without a radio symptom in the same round is also a radio
  failure. The create job and the watchdog each have one table from `FailureKind` to an action
  (`_ON_START_FAILURE`, `_ON_RESTORE_FAILURE`).
- **Interface gone.** If the interface is absent after a failed start, or at the interface
  check, the failure is a **radio failure**, whatever hostapd reported: the antenna
  disconnected. Layer 1 does not retry it, because no start is possible until the kernel makes
  the interface again. The pauses of layer 2 give it time to come back. If it is still absent
  in the third round, the server quarantines the antenna with a radio fault, which permits USB
  recovery.
- **Cancel.** If a stop or a release cancels the start, the job ends as `cancelled`, without a
  quarantine. If the rollback of a cancelled start fails, the operation that cancelled it does
  the cleanup (REV-2). A release gives it to the background cleanup. A stop answers
  `503 / 1012`.
- **After each failed start** the job discards the channel cache of the antenna. The next
  start reads the channel list again (BUG-4).
- **Design rule.** Do not classify a hostapd exit status `1` as a radio failure from the exit
  status alone. That change makes permanent failures that are not radio failures cause a
  quarantine after three attempts. A more specific signal is necessary first.

### 6.1 End-to-end sequence (server view)

This is the flow of the diagram in
[API client guide, 9](api/4.2.0/api-client-guide-4.2.0.md#9-sequence-diagram), seen from the server:
which component decides each answer, which lock is held, and which background loop acts by
itself.

- `RM`: `ReservationManager` (store lock, antenna locks).
- `NM`: `NetworkManager` (antenna lock, firewall lock).
- `CM`: `ChannelManager` (cached `iw` reading).
- `H`: the hostapd child process.
- `FW`: dnsmasq, gateway and iptables (NAT, isolation, host guard, captive portal).
- `WD`: the watcher thread of the antenna.
- `EX`: the expiry loop.

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant A as API routes
    participant J as Create job (thread)
    participant RM as ReservationManager
    participant NM as NetworkManager
    participant CM as ChannelManager
    participant H as hostapd
    participant FW as dnsmasq and iptables
    participant WD as Watchdog (one for each antenna)
    participant EX as Expiry loop

    rect rgba(128,128,128,0.08)
    Note over C,EX: Reserve
    C->>A: POST /reservations {duration_seconds}
    A->>A: duration against min_timeout, max_timeout, allow_unlimited_reservation
    alt not valid
        A-->>C: 422
    end
    A->>RM: create(duration)
    RM->>RM: clean expired reservations (their cleanup runs here, with the antenna lock)
    Note over RM: a failed cleanup keeps its antenna held (repeated with backoff),<br/>it counts as reserved below
    alt a free antenna that is not quarantined (selected by antenna_selection)
        RM-->>A: Reservation(id, device, expiry)
        A-->>C: 200 reservation_id, interface, expires_at, expires_in
    else an antenna is in USB recovery
        A-->>C: 503 / 1002 Retry-After 10
    else all antennas quarantined, none in recovery (or no antenna found yet)
        A-->>C: 503 / 1003
    else the usable antennas are reserved (or held by a failed cleanup)
        A-->>C: 409 / 1005 next_available_at, next_available_in (expiry or next cleanup)
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,EX: Antenna options (no reservation)
    C->>A: GET /antennas/{interface}/capabilities
    A->>CM: get_channels(interface)
    CM->>CM: cached, else iw phy channels and iw phy info (6 GHz ignored,<br/>DFS only with enable_dfs_channels and the radar check of the driver)
    alt the reading fails
        A-->>C: 503
    else
        A->>A: band_options(): same rules as validate_network
        A-->>C: 200 interface, encryptions, bands
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,EX: Create (POST /access-point/{id})
    C->>A: body {radio, wifi, internet, captive_portal}
    A->>RM: resolve id
    alt not known, expired, released or invalidated
        A-->>C: 404
    end
    A->>A: NetworkCreateBody to flat request, field rules (FieldError keeps the path)
    alt body not valid
        A-->>C: 422 "radio.channel_width: ..."
    end
    alt watchdog state restoring_ap, restoring_dhcp or dhcp_failed
        A-->>C: 409 / 1009 restoration_in_progress
    end
    alt a start of this reservation runs
        A-->>C: same body 202 starting, other body 409 / 1008
    else the access point runs and its last stop did not complete (stop_failed)
        A-->>C: 409 / 1012 stop_incomplete
    else the access point runs
        A-->>C: same body 200 the access point, other body 409 / 1008
    end
    A->>CM: validate_network(band, channel, width, generation, encryption)
    alt refused (refused again after one new iw reading)
        A-->>C: 422 "radio.channel: ..." or "radio.channel_width: ..."
    end
    A->>J: StartJob(reservation, request) in NetworkManager.start_jobs, thread started
    A-->>C: 202 state starting (same schema as GET /access-point/{reservation_id})
    J->>RM: hold the reservation, wait for the antenna lock
    loop Layer 2: a maximum of 3 rounds, pauses 5 s and 10 s (antenna lock held, cancel examined)
    J->>NM: start_network(device, request, allow_internal_retry = round 1, cancelled)
    NM->>NM: release_device(): remove what an earlier start left
    alt this cleanup fails
        NM->>RM: quarantine the antenna, invalidate the reservation
        Note over J: job removed, GET answers 404 reservation_invalidated
    end
    NM->>NM: subnet (a maximum of 3 reads in round 1), interface check
    loop Layer 1: a maximum of 3 starts, no time budget (round 1 only)
        NM->>H: ip link down, iw set type managed, hostapd -d hostapd.conf
        H-->>NM: output events, control socket, state ENABLED (time limit by default 10 s, 75 s on DFS)
        alt radio failure (segfault, beacon or init failure, readiness time limit)
            NM->>NM: report in hostapd_debug_dir if set, rollback, wait 1 s, start again
        end
    end
    alt access point ready
        NM->>FW: host guard, isolation (before hostapd), then gateway address, dnsmasq, captive portal, NAT (if Internet)
        alt one of them fails
            NM->>NM: rollback of the full access point
            Note over J: job kept as start_failed with error 1013 and stage, reservation kept
        else all installed
            NM->>NM: TX power level (a refusal is one warning), active[device] = access point
            Note over J: job removed, GET answers the access point
        end
    else radio failure after layer 1
        NM->>NM: rollback, failures += 1
        alt failures 1 or 2, time left for the pause and one start
            J->>J: pause 5 s (then 10 s), next round
        else failures 1 or 2, the reservation expires too soon
            J->>RM: release the reservation as expired (no quarantine)
            Note over J: job removed, GET answers 404 reservation_expired
        else failures 3, or the rollback failed
            NM->>RM: quarantine the antenna, invalidate the reservation
            Note over J: job removed, GET answers 404 reservation_invalidated
            Note over RM: USB antenna: reset and probe (recovering)<br/>otherwise periodic re-probe (unavailable)
        end
    else not a radio failure (hostapd exit status, interface check)
        NM->>NM: rollback
        Note over J: job kept as start_failed with error 1013 and stage, reservation kept
    end
    end
    loop every 1 s to 2 s until state is not starting
        C->>A: GET /access-point/{reservation_id}
        A-->>C: starting from the job (no antenna lock), then the result
    end
    opt DELETE /access-point/{reservation_id} or DELETE /reservations/{id} during the start
        A->>J: cancel: the wait for hostapd and the pauses stop at the next check, rollback
        A-->>C: 200 (start cancelled, or reservation released)
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,EX: While the access point runs
    loop Every 5 s (a maximum wait of 1.5 s for the antenna lock)
        WD->>NM: active access point? stop_failed? reservation valid?
        alt stop_failed (a stop did not complete)
            WD->>WD: no action (a repair cancels the stop of the API client)
        else hostapd stopped, or not ENABLED 3 times (a probe without answer counts half)
            WD->>WD: state restoring_ap (budget 3 in 60 min for each antenna)
            WD->>NM: start the access point again with the same request
            alt radio failure in the restore, or 4th failure in the window
                WD->>RM: quarantine, invalidate (the owner then gets 404)
            else the restore fails for another cause
                WD->>WD: restore_failed, new attempt after 15, 30, 60, 120 s, then every 5 min
            end
        else dnsmasq stopped
            WD->>FW: start dnsmasq again (restoring_dhcp), after 3 in 60 min restore the access point
        else every 30 s (6 healthy ticks)
            WD->>FW: check gateway, ip_forward, NAT, Internet block, isolation, host guard, captive portal
        end
    end
    C->>A: GET /access-point/{reservation_id}, stop, Internet, QoS
    A->>RM: hold the reservation, wait a maximum of 5 s for the antenna lock
    alt lock still held after 5 s (a start or a restore runs)
        A-->>C: 503 / 1006 Retry-After 2 (nothing changed)
    else no access point runs (stop, Internet, QoS)
        A-->>C: 409 / 1007
    else
        A-->>C: 200 (GET adds state from WD, or stop_failed from NM)
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,EX: Stop (DELETE /access-point/{id})
    C->>A: DELETE /access-point/{reservation_id}
    A->>NM: stop_network(device, client=True) with the antenna lock
    NM->>H: SIGTERM, after 2 s SIGKILL, wait 2 s more
    alt hostapd blocked in the kernel (firmware timeout of the driver)
        NM->>FW: remove QoS, captive portal and DHCP, keep NAT, host guard and isolation
        NM->>NM: keep the access point in active, mark stop_failed
        loop every 2 s, a maximum of 15 s
            A->>NM: stop_network again
        end
        A-->>C: 503 / 1012 stop_incomplete, Retry-After 5 (still blocked after 15 s)
        C->>A: DELETE /access-point/{reservation_id} again after Retry-After
        A->>NM: stop_network: hostapd stopped, NAT, host guard and isolation removed
        A-->>C: 200
    else
        NM->>FW: release NAT, captive portal, host guard, isolation, DHCP
        A-->>C: 200
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,EX: Release and expiry
    C->>A: DELETE /reservations/{id}
    A->>RM: delete: release_requests += 1, cancel a create that runs (it rolls back), antenna lock
    RM->>NM: release_device(): tracked stop of all that still runs
    alt the stop fails
        NM->>NM: cleanup backoff 5, 15, 60, 300 s
        RM->>RM: expire the reservation now: ID ended, antenna held
        A-->>C: 200 (the expiry loop repeats the cleanup, /status: cleanup_failed)
    else
        A-->>C: 200
    end
    loop Every 5 s
        EX->>RM: expired reservations whose cleanup is due
        RM->>NM: release_device()
        alt the cleanup fails
            NM->>NM: next attempt after the backoff, the antenna stays held
        else
            RM->>RM: antenna free again
        end
    end
    end
```

## 7. After the start: watchdog

Each antenna has a watcher thread (`ap-watchdog-<interface>`). It runs every 5 seconds
(`TICK`), or sooner when the control connection of its hostapd wakes it (below). One pass is
`NetworkWatchdog.tick(reservations, watch)`.

- All that the watchdog remembers about the antenna between two passes (probe misses, restore
  times, a pending restore) is in its `DeviceWatch`. Thus a test can run thousands of ticks
  with a simulated clock and no thread.
- A tick waits a maximum of 1.5 s (`LOCK_WAIT`) for the antenna lock. If the lock is not free
  then, the tick does nothing.
- A tick never raises an exception (WD-9). For a repeated error it writes the traceback
  one time.

### Control connection to hostapd (PERF-4)

Each access point that runs has a `HostapdMonitor`
([wilab/wifi/hostapd_ctrl.py](../wilab/wifi/hostapd_ctrl.py)). It holds two client sockets on
the private control socket of hostapd for the life of the access point: one with `ATTACH` for
events, one for commands.

```mermaid
stateDiagram-v2
    [*] --> connecting: access point ENABLED
    connecting --> connected: ATTACH OK, STATUS
    connecting --> connecting: failed, backoff 0.2, 0.5, 1, 2 s, then 2 s
    connected --> connected: events (AP-ENABLED/AP-DISABLED)
    connected --> lost: socket error, or PING without answer in 1 s after 2 s of silence
    lost --> connecting: wake the watchdog
    connected --> [*]: access point stopped (the stop closes the monitor first)
```

- The "`ENABLED`?" probe of the watchdog sends `STATUS` on this connection. Thus no
  `hostapd_cli` process starts every 5 s. When the monitor is not connected, the probe uses
  `hostapd_cli status`. Thus no answer depends on the monitor.
- The process (`poll()`) still decides that hostapd stopped, because the socket file can stay
  on disk after hostapd is gone. The monitor only makes the detection faster. A lost
  connection, `AP-DISABLED` or `CTRL-EVENT-TERMINATING` wakes the watchdog of the antenna,
  which then runs a tick after 0.5 s (`WAKE_GAP`) and does not wait for the end of its 5 s.
- After each reconnection the monitor reads `STATUS` again, because the events of the interval
  are lost. The monitor does not keep the list of the stations: the client list reads `iw`.
- An unexpected error in the thread of the monitor does not end it: the monitor logs the error
  one time, marks the connection lost (this wakes the watchdog) and connects again.

### One tick

```mermaid
flowchart TD
    T["tick every 5 s, or after a wake-up"] --> L{"antenna lock free in 1.5 s?"}
    L -->|no| T
    L -->|yes| A{"active access point with a current reservation,<br/>not expired, no release in progress?"}
    A -->|no| CLR["clear the repair state"] --> T
    A -->|yes| SF{"stop_failed?"}
    SF -->|yes| T
    SF -->|no| P{"hostapd process alive?"}
    P -->|no| RA
    P -->|yes| E{"ENABLED?<br/>(STATUS on the control connection,<br/>else hostapd_cli, 1 s)"}
    E -->|"state DFS (radar check, a maximum of dfs_ready_seconds)"| T
    E -->|"no answer in 1 s"| MH["misses += 1/2"] --> M3
    E -->|"not ENABLED"| M["misses += 1"] --> M3{"3 misses in sequence?"}
    M3 -->|no| T
    M3 -->|yes| RA
    E -->|yes| DH{"dnsmasq alive?"}
    DH -->|"yes, every 6th healthy tick"| V{"check of the access point (WD-7):<br/>captive portal or host guard gone?"}
    V -->|"no (other losses repaired in place)"| T
    V -->|"yes: restore on the next tick"| RA
    DH -->|"no, fewer than 3 DHCP restarts<br/>in the last 60 min"| RD["restoring_dhcp: start dnsmasq again only"]
    DH -->|"no, 3 DHCP restarts in the last 60 min"| DF["state = dhcp_failed<br/>until the next tick"]
    RD -->|success| T
    RD -->|"restart failed"| DF
    DF -->|"next tick"| RA
    RA{"3 restores on this antenna<br/>in the last 60 min?"}
    RA -->|no| RS["restoring_ap: teardown, start again with the<br/>original request and the internal retry"]
    RA -->|yes| Q["teardown, quarantine with a radio fault,<br/>invalidate the reservation"]
    RS -->|success| T
    RS -->|"radio failure, or cleanup failed<br/>with the interface gone"| Q
    RS -->|"other failure, or cleanup failed<br/>with the interface present (REV-10)"| RF["state = restore_failed<br/>reservation kept"]
    RF --> RT{"new attempt due?<br/>15, 30, 60, 120 s, then 300 s"}
    RT -->|"no, or the API client sent a create or a stop"| T
    RT -->|yes| RS2["teardown, start again"]
    RS2 -->|success| T
    RS2 -->|"other failure"| RF
    RS2 -->|"radio failure, or the cleanup failed again"| Q
    RD -->|"cleanup of dnsmasq not safe"| Q2["teardown, quarantine without USB reset"]
```

**Probe misses (WD-10).** A probe that gets no answer in 1 s counts as half a miss. On a
host with a high load, three slow probes in 15 s can otherwise restart a healthy access point,
disconnect each client and use one of the restores of the budget. Six probes in sequence
without an answer (30 s) still cause a restore, because a hostapd that hangs never answers.

**Budgets.** The numbers come from `watchdog` in `config.yaml`:

```yaml
watchdog:
  ap_restores:   {limit: 3, window_minutes: 60}
  dhcp_restarts: {limit: 3, window_minutes: 60}
  # drivers:
  #   mt7921u:
  #     ap_restores: {limit: 5}
```

| Value | Source | Default |
|---|---|---|
| Restores of the access point for each antenna | `watchdog.ap_restores` | 3 in 60 minutes |
| Restarts of DHCP only for each antenna | `watchdog.dhcp_restarts` | 3 in 60 minutes |
| Values for one kernel driver | `watchdog.drivers.<driver>` (optional) | The values above |
| Time between two ticks | `TICK` | 5 s |
| Shortest time between two ticks after a wake-up | `WAKE_GAP` | 0.5 s |
| Misses that cause a restore | `MISS_LIMIT` (6 half misses) | 3 answers "not `ENABLED`", or 6 probes without an answer |
| Healthy ticks between two checks of the access point | `VERIFY_EVERY` | 6 (30 s) |
| Delays after a failed restore | `RETRY_BACKOFF` | 15, 30, 60, 120 s, then every 300 s |

Rules:

- An access point without connected clients is not a failure.
- **Restore budget (WD-1).** The window is a sliding window. A further failure in the window,
  after the budget is used, quarantines the antenna with a radio fault. The budget belongs to
  the antenna, not to the access point: a stop and a new create do not reset it. Thus a long
  reservation can survive one failure each day without a limit, while an antenna whose access
  point continues to fail leaves the pool. `GET /antennas/{interface}` shows the use of the
  two budgets (`health`), with the past quarantines and USB resets. The journal shows the
  budget of each antenna when discovery adds it.
- **Check of the access point (WD-7).** Every 6th tick (30 s) of a healthy access point, the
  watchdog checks what the access point needs apart from its processes. It repairs these items
  in place and writes a `WARNING` with what was lost:
  - the gateway address on the interface (then it starts dnsmasq again). If dnsmasq does not
    start, the journal tells it, and the DHCP repair (WD-3) follows at the next tick;
  - `net.ipv4.ip_forward`;
  - the NAT rules (Internet enabled) or the Internet block rules (Internet disabled, installed
    again in order);
  - the isolation rules between the subnets of the access points.

  A reload of the host firewall (firewalld, ufw, Docker) or an administrator can remove them.
  If the captive portal server, its rules or the host guard are gone, the watchdog restores the
  full access point on the next tick, through the restore budget. If a check command fails
  (for example because another tool holds the xtables lock), the watchdog skips this check and
  does not restore the access point (REV-3). The watchdog does not check that the
  antenna really transmits beacons.
- **DHCP repair (WD-3).** The watchdog starts a stopped dnsmasq again alone and keeps the
  access point up and the leases. If a DHCP restart fails, or dnsmasq stops again after the
  budget is used, the next tick restores the full access point through the restore budget.
  `dhcp_failed` is visible only in the time between the two ticks.
- **Failed restore (WD-2).** A restore that fails for a cause that is not a radio failure is
  not silent. `state` becomes `restore_failed` (thus `GET /status` is `degraded`) and
  the watchdog tries again with `RETRY_BACKOFF` while the reservation is valid. The attempts
  stop when one is successful, when the reservation ends (release, expiry, quarantine), or when
  the API client sends a create or a stop. A radio failure in an attempt quarantines the
  antenna. These attempts do not use the restore budget.
- **Failed cleanup (REV-10).** If the cleanup of a restore (or the rollback of its start) fails
  while the interface is present, this is a failed restore as above. Each attempt does the
  cleanup first. Only a second failure in sequence quarantines the antenna, without USB reset.
  If the interface is gone, the failure is a radio fault (USB recovery).
- **Radar event (REV-12).** On a DFS channel, a radar event makes hostapd move to another
  channel (the state stays `ENABLED`) or do a new radar check (state `DFS`). These are not
  faults. The watchdog counts no miss during the check, for a maximum of `dfs_ready_seconds`
  of the antenna (75 s by default), and records the channel that hostapd uses.
- **A stop that did not complete.** The watchdog does not repair an access point with
  `stop_failed`. A repair cancels the stop that the API client requested.
- The restore keeps the reservation and its expiry. The clients must connect again. The
  teardown removes QoS, and the server does not apply it again.
- The watchdog counts each restore and each DHCP restart on the `Reservation` (`ap_restarts`,
  `dhcp_restarts`, last time and cause) when the repair starts, successful or not.
  `GET /access-point/{reservation_id}` shows them in `restarts`. The counts never decrease
  during the reservation. The repairs in place (gateway address, rules) do not interrupt the
  access point and are not counted.
- A release, an expiry or the shutdown cancels a pending restore, and stops a restore that
  runs in less than one second (REV-6). If a restore completed after the cancel, the
  watchdog removes its result with the antenna lock before the antenna can be used again.
- While `restoring_ap`, `restoring_dhcp` or `dhcp_failed` is set, a create answers
  `409 / 1009`.

## 8. Quarantine and automatic USB recovery

A quarantined antenna is not allocatable. `NetworkManager.quarantine_radio()` starts a recovery
worker (`usb-recovery-<interface>`) only if all these conditions are true:

- the antenna is a USB antenna (found in sysfs by discovery);
- the cause was a radio fault;
- the antenna is not the configured `upstream_interface`.

In the other cases the antenna becomes `unavailable` immediately
([section 8.1](#81-re-probe-of-unavailable-antennas)).

```mermaid
sequenceDiagram
    autonumber
    participant RT as Create job or watchdog
    participant RM as ReservationManager
    participant WK as Recovery worker
    participant NM as NetworkManager
    participant K as Kernel / USB / sysfs

    RT->>RM: quarantine(reservation, recovering)
    RT->>WK: schedule(antenna, port, band, channel)
    loop a maximum of 10 rounds, a minimum of 60 s apart
        WK->>NM: take the antenna lock, release_device
        WK->>K: set the interface down (refused for an interface with a default route)
        WK->>K: precheck: managed, DOWN, no default route
        WK->>K: map the interface to the port: function port:1.0, not a hub,<br/>one function, one interface
        WK->>K: same MAC as in the first round
        WK->>K: usbreset BUS/DEV (time limit 15 s)
        WK->>K: wait a maximum of 10 s for the same MAC on the same port
        WK->>K: down, managed, up, down, idle again
        WK->>NM: probe: hidden WPA2 access point with a random key on the failed channel<br/>(channel 36 for a DFS channel), gateway, DHCP without router and DNS
        NM->>K: access point ENABLED and dnsmasq alive?
        WK->>NM: teardown of the probe, check managed and DOWN
        Note over WK: a successful round ends the loop
    end
    WK->>RM: finish_recovery(recovered)
    Note over RM: recovered: the antenna is allocatable again<br/>otherwise: unavailable, re-probe (8.1)
```

- A failed precheck or a failed step ends that round without a reset. The worker tries again
  in the next round.
- The worker resets **one USB device** that only this interface uses. It never resets a hub or
  a device with more than one function.
- After a USB reset the antenna is a new device for the kernel and can come up again. Thus the
  worker sets it down before each check. See [section 10](#10-host-state-and-files) for
  systemd-networkd.
- The probe never uses a DFS channel. Thus it never holds the antenna lock for a radar check.
- The probe is a check on the server only. It does not prove that a real client can associate
  and get a lease.
- The probe discards the channel cache of the antenna, because a reset antenna reports its
  channels again (BUG-4).
- The other antennas stay fully available during the recovery.
- If the 10 rounds fail, the journal shows an `ERROR` (`USB recovery exhausted`).
- For hardware that does not recover, use the [manual recovery](#82-manual-recovery).

### 8.1 Re-probe of unavailable antennas

An antenna becomes `unavailable` in these cases:

- It was quarantined without USB recovery: not a USB antenna, not a radio fault, a failed
  cleanup, or the upstream interface.
- The USB recovery used its 10 rounds.

The `unavailable-reprobe` thread runs every 5 s and probes each such antenna with a backoff:
first attempt 30 s after it became unavailable, then after 60 s, 120 s, 300 s, 600 s and every
900 s (`REPROBE_DELAYS`).

```mermaid
flowchart TD
    T["every 5 s: recovery_snapshot()"] --> U{"unavailable and due?"}
    U -->|no| T
    U -->|yes| P{"interface present?"}
    P -->|no| F["count the failure, increase the delay"]
    P -->|yes| L["antenna lock: release_device,<br/>set down, idle check"]
    L --> PR["probe: hidden WPA2 access point on the last band/channel<br/>(2.4 GHz channel 6 if not known, 36 for DFS), gateway, DHCP"]
    PR -->|ok| OK["teardown, idle check,<br/>finish_recovery(recovered): allocatable"]
    PR -->|fails| F
    F --> T
```

- The re-probe does no USB reset. It only verifies. An antenna that needs a reset and used its
  USB recovery stays unavailable.
- The re-probe never touches an interface that has a default route (`_quiesce` refuses it).
- The re-probe leaves the antennas in recovery (`recovering`) to the USB worker.
- Journal: `Adapter X passed the probe and is allocatable again` (warning) or
  `Adapter X still unavailable after re-probe N; next attempt in S s` (info).

### 8.2 Manual recovery

Use this procedure in these cases:

- The automatic recovery was not possible (not a USB antenna, refused target, upstream
  interface).
- The automatic recovery used all its attempts (`state: unavailable`) and the
  periodic re-probe continues to fail.

The procedure resets **one USB device**, never a hub or the controller. A successful reset does
not find or correct the cause. The quarantine is in memory: a restart of the service removes it
but does not repair the antenna. If the antenna is not on the USB bus (`lsusb` does not list
it), connect it again (physically, or attach the USB passthrough to the VM again) before any
recovery.

Observed case: a MediaTek `mt7921u` antenna in a KVM guest had an interface that did not come
up (`RTNETLINK answers: Connection timed out`). A reset of that USB device restored it. This is
an observation, not a guarantee for other hardware.

**Before you start**

- A stop of Wi-Lab has an effect on every antenna. Agree a maintenance window. Make sure that
  `GET /api/v2/status` shows no reservations and no active access points. Tell the owners to
  release their reservations. Do not use `DELETE /api/v2/reservations/all`.
- Make sure that nothing outside Wi-Lab uses the antenna, and that it is not the management
  interface or the upstream interface (`ip -br link`, `ip route show default`, `iw dev`).
- Keep console access (for example KVM), because the management connection can be lost.
- Do not share tokens, reservation IDs, WPA passwords, configuration files or logs that are
  not redacted. `/run/wilab/hostapd/` can contain a password.

**Procedure** (the interface name is an example):

```sh
IFACE=wlx001122334455
journalctl -u wi-lab.service --since '15 minutes ago' --no-pager   # failure context
sudo journalctl -k --since '15 minutes ago' --no-pager             # USB, firmware, segfaults

sudo systemctl stop wi-lab.service

# Map the interface to exactly one USB device; stop if anything is ambiguous.
USB_DEVICE=$(dirname "$(readlink -f "/sys/class/net/$IFACE/device")")
cat "$USB_DEVICE"/{idVendor,idProduct,busnum,devnum}; lsusb -t
BUS=$(cat "$USB_DEVICE/busnum"); DEVICE=$(cat "$USB_DEVICE/devnum")   # read right before the reset
sudo usbreset "$(printf '%03d/%03d' "$BUS" "$DEVICE")"

# Verify: same name, driver bound, link can go up and back down.
ip -br link; iw dev; sudo journalctl -k --since '2 minutes ago' --no-pager
sudo timeout 15s ip link set dev "$IFACE" up && sudo timeout 15s ip link set dev "$IFACE" down

sudo systemctl start wi-lab.service
```

- Select the device by its bus and device numbers, never by its vendor and product IDs:
  identical antennas have the same IDs. The bus and device numbers change after a new
  connection.
- While Wi-Lab is stopped, its rule in `/run` still keeps systemd-networkd away from the
  antenna (until a reboot). The interface keeps its `wlx<MAC>` name. If it comes back with
  another name, discovery adds it as a new antenna.
- If the link still does not come up before the time limit, the antenna is not recovered.
  Start Wi-Lab (the other antennas continue to operate) and escalate.
- Validate with Wi-Lab: reserve the antenna, create a temporary WPA2 access point, connect an
  external client (association and DHCP), then release. A check with the API or `iw` alone
  does not prove that clients can connect.

If the antenna fails again, record the interface, the USB topology, the driver, the firmware,
the kernel version and the `hostapd` version. On a VM, compare with the physical host and
examine the USB passthrough and the power. Do not reset the shared controller, do not load
shared driver modules again, and do not try again in a loop.

## 9. Expiry and shutdown

```mermaid
sequenceDiagram
    participant EX as Expiry thread
    participant NM as NetworkManager
    participant RM as ReservationManager

    loop every 5 s
        EX->>NM: for each active access point after its expiry
        NM->>NM: tracked stop (skipped if the antenna lock is busy or a failed cleanup waits)
        EX->>RM: expire(): release expired reservations, cleanup first
    end
```

A failed stop of an expired access point never raises an error in a request. It goes to the
cleanup backoff of [section 4](#4-reservation-lifecycle) (REV-12).

**Shutdown.** The unit has `KillMode=mixed`: systemd sends `SIGTERM` only to Wi-Lab, not to
hostapd and dnsmasq, and sends `SIGKILL` to the processes that are left after Wi-Lab exits
(FS-13). On `SIGTERM`, Uvicorn gives the requests that run 10 s
(`timeout_graceful_shutdown`). Then the lifespan calls `AppContext.stop()`, which does these
steps in this order:

1. It stops the pings to systemd and the health checks, tells the watchdog to stop (it must not
   restore an access point that the shutdown removes), and sends `STOPPING=1`.
2. It stops device discovery and waits a maximum of 10 s for its thread.
3. It calls `NetworkManager.shutdown_all()`:
   1. It stops the recovery worker, the re-probe loop, the watchdog and the expiry loop.
   2. It cancels every create that runs, all at the same time. Each rolls back in parallel and
      does not hold its antenna lock through its retries and pauses.
   3. It runs `release_device()` for every antenna, all antennas in parallel. Thus no hostapd,
      dnsmasq, iptables or tc state stays.

`shutdown_all()` takes a maximum of 20 s (`SHUTDOWN_TIMEOUT`) and writes the antennas that it
did not release. The full stop stays in the `TimeoutStopSec=60s` of the unit, thus systemd
never kills the service in the middle of the cleanup (STAB-8). A failure of the cleanup
goes to the journal with its traceback.

## 10. Host state and files

| State | Location | Life |
|---|---|---|
| Reservations, quarantine, active access points, watchdog states | Process memory | Lost at a restart. |
| hostapd configuration and control socket | `/run/wilab/hostapd/ap-*/` (private: `RuntimeDirectory=wilab`, mode 0700; STAB-2) | Removed at teardown. Contains the WPA password. |
| dnsmasq configuration and leases | `/run/wilab/dnsmasq/` | Removed at teardown, the leases included. Thus the next user of the antenna never gets the previous clients. A watchdog restart of dnsmasq alone keeps the leases (NET-7). |
| NAT and isolation rules | iptables `nat` and `FORWARD` | Removed at teardown. The prechecks report the rules of a previous run and the start of the service removes them. |
| Captive portal chains and sign-ins | iptables `wilab-cp-<interface>` chains; sign-ins in process memory | Removed at teardown and at the start of the service. |
| Host guard | iptables and ip6tables `wilab-in-<interface>` chains, reached from `INPUT` | Removed at teardown and at the start of the service. |
| Traffic shaping | tc qdiscs, `wilab-ifbN` devices | Removed at teardown and at the start of the service. |
| Exclusion from the host network manager | `/run/systemd/network/00-wilab-unmanaged.network` | Written when discovery adds antennas; removed by a reboot. |

dnsmasq runs as a foreground child of the service (`--keep-in-foreground`), as hostapd does,
without a PID file. The teardown stops the child that it owns and reads its exit status
(ARCH-6).

When discovery adds antennas, Wi-Lab keeps systemd-networkd away from **those interfaces
only**: a rule that matches only the names of the antennas sets `Unmanaged=yes`.
`networkctl reload` configures again only the links whose configuration changed, thus the
other interfaces are not touched. The details are in [Networking](networking.md).

**NetworkManager is not supported.** Wi-Lab needs Ubuntu Server with the host network on
systemd-networkd, and never communicates with NetworkManager. If NetworkManager runs, it can
take an antenna back (after its own restart or a USB reset) and stop an access point. Make
sure that it manages no interface (`nmcli device status`), then disable it:
`sudo systemctl disable --now NetworkManager && sudo systemctl mask NetworkManager`.

Recommended host setup: do not use Wi-Fi for the connectivity of the Wi-Lab host, and give
every Wi-Fi interface of the host to Wi-Lab. Keep each other Wi-Fi interface out with
`disable: true` (see [Antenna detection](#antenna-detection)).

**Upstream interface.** With `upstream_interface: auto`, the server finds the upstream
interface from the default route on each use (STAB-6). Thus it follows a route that moves
(cable on another port, VPN, failover): a new access point uses the new interface. Before 30 s
are gone, the check of the access point (WD-7) moves the NAT rules of the access points that
run, and writes "NAT upstream <old> -> <new>". A change of the default route goes to the
journal one time as a warning. Set `upstream_interface` to force an interface.

## 11. Observability

- Each API `5xx` writes `API failure operation=<route> http_status=<code>
  detail_code=<code>` without IDs, tokens or bodies:
  `journalctl -u wi-lab.service -g 'API failure operation='`. The level is `ERROR` for a
  `500`, `INFO` for `1006` and `WARNING` for the other `503` answers.
- Each log record of an operation on a reservation contains the antenna and the reservation
  (`ant=...`, `res=...`).
- Discovery logs each added antenna with its USB port (or `non-USB`), its driver and its
  watchdog budgets. The first scan also logs the skipped interfaces with the cause.
- `GET /api/v2/antennas` shows the `state` of each antenna: quarantine, cleanup, start, repair
  by the watchdog, or the access point. `GET /api/v2/antennas/{interface}` adds `health`: the use of the watchdog
  budgets, the quarantines and the last USB reset.
- `GET /api/v2/status` shows `service.health`, the `degraded_reasons` and, in `checks`, the
  detail of each health check. The codes of `degraded_reasons` are in
  [Error codes](error-codes.md).

## 12. Known limitations

- **The server reports a command that stays blocked in the kernel, but cannot correct it.** A
  Wi-Fi driver that hangs can leave `ip`, `iw` or `usbreset` in a kernel call that no signal
  interrupts, not even `SIGKILL`.
  - Wi-Lab kills each command at its time limit and stops the wait `KILL_GRACE` (2 s) after
    the `SIGKILL` (STAB-1). The caller gets `CommandStuck` (a `CommandTimeout`). Thus the
    operation fails and releases the antenna lock, and the thread, the lock and the API are
    not blocked.
  - The server writes a `WARNING` for the process and counts it in `GET /api/v2/status` →
    `checks.commands.stuck`. The service is `degraded` (`command_stuck`) until the process
    stops. On the MT7921U, such a process usually stops by itself in some seconds.
  - The process, and any kernel lock that it holds, stays. Other commands can then reach their
    time limit too. A cleanup that fails three times in sequence writes an `ERROR`.
  - To recover the antenna, it can be necessary to disconnect it or to restart the VM or the
    host. The maintainer makes this decision. A blocked command never makes Wi-Lab restart
    itself, because a new process stops on the same kernel lock.
- **The service restarts itself only when idle (STAB-1).** The unit is `Type=notify` with
  `WatchdogSec=90s`.
  - Each background loop (`expiry`, `discovery`, `reprobe`, `health`, `watchdog:<interface>`)
    records a heartbeat on each pass (`wilab/heartbeat.py`). A thread pings systemd every
    20 s.
  - If a loop did not run for 3 minutes, `GET /status` lists it in `checks.loops.stale` and is
    `degraded` (`loop_stalled`).
  - The pings stop, and thus systemd restarts the service, only while no reservation is valid
    and no USB recovery runs. The server reads this state without locks, thus a blocked lock
    holder cannot block the check.
  - With a valid reservation the service continues to run and restarts when it is idle.
  - Only the Wi-Lab service restarts, never the host. The restarts count for the start limit
    of the unit.
- **Antennas are added and retired at runtime (WD-5).** Discovery retires an antenna
  when its interface was absent for 4 scans (approximately 2 minutes) while nothing holds it:
  no reservation, no USB recovery in progress, no access point, no process and no failed
  cleanup.
  - An `unavailable` quarantine ends when the antenna is retired.
  - An antenna that comes back keeps its `wlx<MAC>` name and the re-probe examines it. If it
    was retired, discovery adds it again as a new antenna, with new watchdog budgets.
  - An antenna that comes back with a different name is added as a new antenna, and discovery
    retires the old entry.
- **A scan does not apply changes of `config.yaml` to a managed antenna.** A new display name,
  `disable` or `enable_dfs_channels` value for a managed antenna needs a restart of the service.
- All coordination state is in memory. Wi-Lab assumes one Wi-Lab process for each host.
