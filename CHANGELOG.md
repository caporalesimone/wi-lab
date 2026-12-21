# Changelog

All notable changes to Wi-Lab are documented in this file.

How it is written: in each version the sections come in the order Breaking Changes, Features, Bug
Fixes, Maintenance, CI/CD, Tests, then a pointer to the API documentation. Entries are short and
written for whoever uses or installs Wi-Lab. The details of the API are not here: they are in
Swagger and in `docs/`. Each version shows only the differences from the version before it.

---

## [4.2.0] - 2026-12-21

The API contract does not change, except one rule of the experimental QoS operations (a strict
body). An API client of 4.1.1 operates without a change. The changes that an API client can see are
in [docs/api/4.2.0/changelog-api.md](docs/api/4.2.0/changelog-api.md).

### 📊 Statistics

| Item | Count |
|---|---:|
| ⚠️ Breaking changes | 0 |
| ✨ New features | 0 |
| 🐛 Bug fixes | 14 |
| 🔧 Maintenance changes | 8 |
| ✅ Test changes | 4 |
| 📦 Commits since 4.1.1 | ~55 |

Counts are the entries of the sections below, as of 2026-12-21. The number of commits is `git rev-list --count 4.1.1..HEAD`, rounded to the nearest 5.

### 🐛 Bug Fixes

- A stop during `restore_failed` always stops the retries of the watchdog. Before, when the cleanup of the old access point failed, the watchdog started the access point again some seconds after the stop.
- The stop after a start that failed cleans the antenna only for its own reservation. Before, in a narrow window, it could wait for up to 40 s and stop the access point of another API client.
- The stop of what a failed start left answers `503 / 1012` only after 15 s of repeats, and sets `state: stop_failed`. Before, it answered at once, the state showed `reserved`, and a create could send the antenna to quarantine.
- An unexpected error in the hostapd monitor does not end its thread silently. Before, the watchdog then detected a stopped hostapd more slowly for the life of the access point.
- The watchdog does not keep one object in memory for each antenna name that went away.
- The NAT check of `GET /status` finds a missing rule of `wlan1` also when `wlan10` has one.
- A USB antenna that comes again as a new radio under an access point ends the reservation, as a lost antenna. Before, the watchdog did not see it, and the firmware of the new radio could stall the host.
- A dnsmasq that cannot bind its DHCP socket to the antenna is a failure of the DHCP start. Before, the access point was active, but no client got an address.
- An access point with Internet on removes an Internet block rule of its antenna that an earlier run of the service left. Before, the rule refused each packet of the clients.
- On a host where the kernel has no IPv6, a create operates. Before, each create failed at the stage `host_guard`.
- The body of the QoS profile start is strict, as the documents tell: `"1000"` or `true` for a number answers `422`.
- A second run of the installer is an upgrade: it installs the packages of `requirements.lock` in the existing venv and restarts the service. Before, it kept the old packages and tested the old service.
- A hostapd that crashes with `SIGABRT`, `SIGBUS`, `SIGILL` or `SIGFPE` at the start is a radio failure, as a `SIGSEGV`. Before, the create ended in `start_failed` without a retry.
- The API client guide gives its real version in the title, in chapter 14 and in the example of `GET /status`. Before, it told 4.1.0. The guide of 4.1.1 is also corrected.

### 🔧 Maintenance

- The API test of the installer gives the token to `curl` through standard input: `ps` does not show it.
- The installer does not write the state file `/tmp/wilab-setup-state.env` as root any more: nothing read it.
- `make lint` enforces the rules "no `print`" and "type hints on every function"; `make type-check` also examines `main.py` and `scripts/`.
- `frontend/README.md` tells the real configuration, build and answers of the web UI; `frontend/SETUP.md` (old, in Italian) is removed.
- The old scripts of `diagnostics/` are removed: they were not up to date. `docs/troubleshooting.md` gives the commands for each problem.
- A function without a caller is removed. Swagger shows the correct `404` texts for the start and the stop of a QoS profile.
- `README.md` is in ASD-STE100 Simplified Technical English.
- `scripts/update_version.sh` writes the new version in the title of the API client guide.

### ✅ Tests

- `WILAB_E2E_EXCLUDE` keeps antennas out of the e2e tests, for example the internal antenna of the host (see `docs/e2e-testing.md`).
- Unit tests examine each branch of the NetworkManager and `wpa_supplicant` stages of the installer, with stubs.
- A unit test makes sure that the documents list each `error.stage` and each antenna state of the code.
- The unit test of the expiry of a reservation does not fail at random any more.

### 🔌 API documentation (4.2.0)

| Document | Content |
|---|---|
| [docs/api/4.2.0/changelog-api.md](docs/api/4.2.0/changelog-api.md) | **New.** Each change of the API since 4.1.1 that an API client can see, and what to do. |
| [docs/api/4.2.0/api-client-guide-4.2.0.md](docs/api/4.2.0/api-client-guide-4.2.0.md) | The example of `GET /status` shows each field of `checks`. |
| [docs/api/4.2.0/api-4.2.0.md](docs/api/4.2.0/api-4.2.0.md) | No change of the inputs and of the answers. The QoS bodies now obey the rule of the strict types that exists. |
| Swagger (`/docs` on the server) | The body of `start_qos_profile` is strict. The `404` texts of the QoS profile are correct. |

---

## [4.1.1] - 2026-12-09

### ⚠️ Breaking Changes

**Configuration**

- The section `access_point_start` is required. Add it to `config.yaml` before the restart: copy it from `config.example.yaml`. With `ready_seconds: 10` and `dfs_ready_seconds: 75`, the server operates as in 4.1.0.

**API clients** (the API does not change; only the recommended times change)

- The recommended limit for the poll of a start is 180 s (before: 120 s). On a DFS channel it stays 8 minutes. Update the poll limit of your API client. Refer to [API client guide, 14](docs/api/4.1.1/api-client-guide-4.1.1.md#14-times-and-timeouts).
- An antenna with longer time limits in `config.yaml` makes a start longer: refer to [API client guide, 8.4](docs/api/4.1.1/api-client-guide-4.1.1.md#84-the-start-in-the-background).

### 🐛 Bug Fixes

- The time limit of an access point start is a setting, also for each driver. A slow antenna (`rtw88_8822bu`: about 14 s) no longer fails each start at 10 s.
- The installer does not stop if `config.yaml` lists no antenna. If the host has no antenna yet, it shows a warning.
- The installer installs `make`. The `Makefile` starts, stops and restarts the service.
- The installer stops at the start if `config.yaml` is not valid YAML, and shows the line and the column of the error. Before, the error showed only when the service did not start.
- `--validate-config` shows the line and the column of a YAML error.
- The API test of the installer does not fail when the API answers: it examines `service.health`, not a `status` field.

### 🔌 API documentation (4.1.1)

| Document | Content |
|---|---|
| [docs/api/4.1.1/api-client-guide-4.1.1.md](docs/api/4.1.1/api-client-guide-4.1.1.md) | The recommended limit for the poll of a start: 180 s ([14](docs/api/4.1.1/api-client-guide-4.1.1.md#14-times-and-timeouts)). The time limits of a start for each driver ([8.4](docs/api/4.1.1/api-client-guide-4.1.1.md#84-the-start-in-the-background)). |
| [docs/api/4.1.1/api-4.1.1.md](docs/api/4.1.1/api-4.1.1.md) | No change of the inputs and of the answers. |
| Swagger (`/docs` on the server) | No change of the contract. |

---

## [4.1.0] - 2026-12-02

### ⚠️ Breaking Changes

**API** (the details are in [API documentation](#-api-documentation-410))

- `radio.enable_generation_fallback` is required in the create body.
- `internet.enabled` and `captive_portal.enabled` are required in the create body, with `true` or `false`.

**Configuration**

- `internet_enabled_by_default` is removed. The server ignores it in an old `config.yaml`.
- The section `antennas` is renamed `customize_antennas`. The server does not start with the old name.
- `antennas[].show_dfs_channels` is renamed `customize_antennas[].enable_dfs_channels`. It is optional, with the default `false`. The server does not start with the old name.

### 🐛 Bug Fixes

- Each time in the API is in whole seconds, as the documents show. A deadline is rounded up.
- A DFS channel is offered only if the driver of the antenna can do the radar check. Before, a create on it failed with `start_failed`.
- `journalctl -p err` shows the full traceback of an error, not only its first line.
- The precheck and the installer examine `sysctl` and `kill`.
- The cleanup at the start does not empty the target of a symbolic link `/tmp/wilab-*`.
- Each stop of an access point is approximately 1 s faster: it does not wait for the timeout of the hostapd monitor.
- A long restore of the watchdog on a DFS channel does not make `GET /status` `degraded` with `loop_stalled`.
- The watchdog checks an access point also while an API client polls it and the driver is slow.
- A create does not fail at once when the host routes cannot be read for some seconds; if it fails, `error.stage` is `subnet`.
- An API client that polls each 5 s does not get network errors: the server keeps an idle connection for 60 s.
- The journal lines of the requests on an access point have `[ant=… res=…]`.
- A poll never reads `start_failed` without its `error`.
- The watchdog does not count the radar check of a new access point as a failure.
- The installer does not print the API token, and its API tests repeat while the service starts.

### 🔧 Maintenance

- `scripts/update_version.sh` updates `frontend/package-lock.json`, and stops if a file does not have the new version.

### 🔌 API documentation (4.1.0)

| Document | Content |
|---|---|
| [docs/api-client-guide-4.1.0.md](docs/api-client-guide-4.1.0.md) | **New.** One guide for API clients: a simple path for a simple API client, then all the rules and the retry rules. It replaces `docs/ap-creation-procedure.md` and `docs/api-getting-started-4.0.1.md`. |
| [docs/api-4.1.0.md](docs/api-4.1.0.md) | **New.** Every input of each operation (requirement, default, values and rules), and every field of its answer. |
| Swagger (`/docs` on the server) | The reference of every operation. |

---

## [4.0.1] - 2026-11-30

### ⚠️ Breaking Changes

**API** (the details are in [API documentation](#-api-documentation-401))

- `POST /reservations` requires the header `Idempotency-Key`. A repeat with the same key answers the same reservation and never reserves a second antenna. A request without it answers `422`.

### 🐛 Bug Fixes

- The documents said that no call returns `reservation_id` again. `GET /antennas` shows it.
- Web UI: a free card and a card reserved by another user have the same size.

### 🔌 API documentation (4.0.1)

| Document | Content |
|---|---|
| `docs/ap-creation-procedure.md` | How to create an access point, and the retry rules (a lost answer of the reserve: 3.3). |
| [docs/error-codes.md](docs/error-codes.md) | The new code `1014 idempotency_key_conflict`. |
| Swagger (`/docs` on the server) | The reference of every operation. |

---

## [4.0.0] - 2026-11-29

> **4.0.0 breaks backward compatibility.** An API client and a `config.yaml` written for 3.x do
> not work with 4.0.0. There are no compatibility aliases.
>
> **4.0.0 is a transition version.** It prepares the refactoring of 5.0.0.

### 📊 Statistics

| Item | Count |
|---|---:|
| ⚠️ Breaking changes | 17 |
| ✨ New features | 29 |
| 🐛 Bug fixes | 39 |
| 🔧 Maintenance changes | 29 |
| ✅ Test changes | 8 |
| 📦 Commits since 3.0.0 | ~280 |

Counts are the entries of the sections below, as of 2026-11-29. The number of commits is `git rev-list --count 3.0.0..HEAD`, rounded to the nearest 5.

### ⚠️ Breaking Changes

**API** (the details are in [API documentation](#-api-documentation))

- The API prefix is `/api/v2`. Every `/api/v1` path answers `404`.
- All paths changed: reservations are under `/reservations`, access points under `/access-point/{reservation_id}`, antennas under `/antennas`.
- The create of an access point is asynchronous: `POST` answers `202`, then the client polls `GET` until `state` is no longer `starting`.
- The create body and the access point answer are grouped in sections: `radio`, `wifi`, `internet`, `captive_portal`.
- Every error body is `{"detail": {"code", "reason", "message"}}`. Every `409` and `503` has a code, and every `404` on a reservation ID has a stable `reason`.
- Requests are strict: an unknown field, a wrong JSON type, `band: "dual"` and `encryption: "wpa"` answer `422`.
- Timestamps are RFC 3339 UTC with a `Z` suffix.
- Internet access is one operation: `PUT /access-point/{reservation_id}/internet` with `{"enabled": true|false}`.
- `GET /status` has a new structure: `version`, `service` (`health`: `good` or `degraded`, with the reasons) and the health checks. The antennas and their state are in `GET /antennas`.
- Removed: the TX power endpoints (the level is set only in the create), `GET /debug` and `available-channels` (use `GET /antennas/{interface}/capabilities`).
- Release all is `DELETE /reservations/all` and needs the `X-Confirm-Password` header.
- A release stops the access point and cleans up before it frees the antenna. If the cleanup fails, the server keeps the antenna and repeats the cleanup.
- `GET /qos/profiles` needs the token, like every other operation.

**Configuration and host**

- Every `config.yaml` setting is required, except `hostapd_debug_dir` and `antennas`. New settings include `log_level`, `dns_server`, `watchdog`, `antenna_selection`, `captive_portal_port` and `protected_commands_password`. A missing key stops the service and names it: start from `config.example.yaml`.
- The `networks` section is renamed `antennas`, and each entry must set `show_dfs_channels`. Wi-Lab manages every Wi-Fi radio that can be an access point: set `disable: true` for a radio that the host needs.
- Ubuntu Server 25.04 or newer is required. The host network must be on systemd-networkd: NetworkManager is not supported, and the installer offers to disable it.
- The systemd unit changed (`Type=notify`, `WatchdogSec=90s`, `KillMode=mixed`, `TimeoutStopSec=60s`, `RuntimeDirectory=wilab`, `RestartPreventExitStatus=78`): run the installer again.

### ✨ Features

- Captive portal, optional in the create (`captive_portal.enabled`): clients stay behind a page until they press Sign in.
- Channel width (20, 40, 80 MHz) and Wi-Fi generation (4, 5, 6) in the create; the defaults keep the behavior of 3.x.
- The access point announces the optional 802.11n/ac features of its antenna; `radio.enable_ht_vht_capab: false` keeps the minimal access point of 3.x.
- `radio.enable_generation_fallback: false` accepts only clients of the requested Wi-Fi generation or newer.
- New `encryption: "wpa1"` (legacy WPA/TKIP) to test old clients, on antennas that support it.
- DFS channels are offered for each antenna with `antennas[].show_dfs_channels`.
- Antennas API: `GET /antennas` lists the antennas with their `state` (one value: free, reserved, access point, start, repair, cleanup or quarantine), the reservation ID and the IP address of the API client that reserved each one, `GET /antennas/{interface}` gives one antenna with its `health`, and `.../capabilities` gives its encryptions, bands, channels and widths.
- `POST /reservations` takes an optional `interface` to reserve one given antenna.
- `antenna_selection` in `config.yaml` sets how a reservation without `interface` chooses the antenna: `sequential` (the first free antenna in a fixed order), `round_robin` (the antennas in turn), `least_reserved` (the antenna with the least real time reserved; the example default) or `random`.
- The same create body can be repeated safely: no second access point starts.
- The server retries a radio failure during the create: 3 starts, then again after pauses, without a time budget. If every start fails, the antenna is quarantined.
- Watchdog: it repairs a running access point (hostapd, dnsmasq, gateway, firewall rules, captive portal) with the same reservation and expiry.
- The repair budgets of the watchdog are in the `watchdog:` section of `config.yaml`, with optional values for each kernel driver.
- The access point answer has a `restarts` section that counts the repairs of the watchdog: read it before and after a test.
- Antenna recovery: a quarantined USB antenna is reset through its USB port and returns only after a test access point starts.
- Antenna discovery: Wi-Lab finds the antennas at startup and every 30 s, so an antenna connected later needs no restart.
- `GET /status` has `started_at` and `uptime_seconds`; the web UI shows the uptime in its toolbar.
- `GET /antennas` has `reserved_seconds` for each antenna: the real time that reservations held it since the service started, not the requested duration. Each card of the web UI shows it.
- `GET /status` has `restart_required`: which installed security updates need a restart or a reboot. Wi-Lab never restarts by itself.
- Startup prechecks: without root or a required command, the service exits with code `78` and systemd does not restart it.
- `--validate-config` checks a `config.yaml` offline, with clear errors and warnings.
- Optional `hostapd_debug_dir`: each failed hostapd start writes a report there, without passwords.
- `make reload-drivers` reloads the kernel driver of the antennas, for an antenna whose firmware hangs.
- The DHCP subnet of an access point never overlaps an IPv4 route of the host.
- The API schema and the Swagger and ReDoc pages can be exported for offline use.
- Web UI: each card shows the state of its antenna.
- Web UI: the card of an antenna that another user reserved shows "Reserved by" with the IP address of that user, and its access point read only: grey, without the password, without buttons.
- Web UI: the reservation dialog can choose the antenna; the create dialog offers only what the antenna supports, with the captive portal, the 802.11n/ac features and the generation fallback.
- Web UI: a banner shows why the service is `degraded` and when a restart is required; a busy antenna (`503 / 1006`) is retried automatically.

### 🐛 Bug Fixes

Only defects that 3.0.0 had. Defects made and corrected during the development of 4.0.0 are not listed.

**Security**

- The web UI route no longer serves files outside its directory: `//etc/shadow` or `/../config.yaml` exposed any file of the host without authentication. If the API port was reachable from outside the lab, change `auth_token`.
- Clients of an access point can no longer reach the Wi-Lab host (API, SSH, other services, also over IPv6).
- Access points are isolated from each other with any `dhcp_base_network`, not only `192.168.*`.
- Each masquerade rule is restricted to the subnet of its access point.
- Swagger UI no longer shows the token in clear in its cURL command.
- The Bearer token is compared in constant time.
- The create request is validated before it touches the antenna: no line injection into `hostapd.conf`.

**Access point start and stop**

- The gateway and DHCP start only after the access point is enabled. A start that fails or times out is rolled back.
- A start whose NAT or isolation rules cannot be installed fails instead of reporting success.
- A stop that cannot end hostapd no longer answers `200` with the process left behind: it answers `503 / 1012`, and the client repeats it.
- Stopping an access point on a disconnected antenna completes its cleanup.
- After a stop, the radio is left down in managed mode.
- `wpa3` and `wpa2-wpa3` write `wpa_key_mgmt` and `ieee80211w` only once; the mixed mode requires PMF for WPA3 clients only.
- 5 GHz channels read before the regulatory domain was applied are no longer refused until a restart.
- 6 GHz channels are no longer listed as 5 GHz channels.
- Weather-radar channels 120, 124 and 128 are no longer offered: their 10-minute radar check always failed the start.
- Every `422` message starts with the path of the refused field (`radio.channel: ...`).

**Service and host**

- Other requests, other antennas and the status stay responsive during a slow start or cleanup.
- A host command stuck in the kernel no longer freezes the API: the operation fails and `GET /status` reports it.
- `GET /status` no longer runs host commands at each call: it reads checks refreshed every 10 s.
- The health checks look at Wi-Lab's own processes and rules: a rule of Docker no longer hides a missing Wi-Lab rule, and a link that is down is no longer reported up.
- After an unclean shutdown, startup removes Wi-Lab's stale rules, orphan processes and files, without flushing host chains.
- `systemctl stop` lets Wi-Lab stop its access points in order, within the 60 s timeout.
- A clock jump (NTP, a resumed VM) no longer expires or stretches reservations and access points.
- Runtime files of hostapd and dnsmasq move from `/tmp` to `/run/wilab`, readable by root only.
- Wi-Lab radios are kept away from systemd-networkd from discovery on, also after a USB re-enumeration; 3.0.0 released a radio only at each start.
- With `upstream_interface: auto`, Wi-Lab follows the default route when it moves, without a restart.
- `iptables` calls wait up to 5 s for the xtables lock instead of failing at once.
- The API listens on the configured port instead of always 8080.
- A wrong `config.yaml` (YAML error, empty `auth_token`, bad `country_code`, `dns_server` or ports) stops the service with a clear message.
- An unexpected server error answers `500` without closing the connection.
- Normal outcomes are no longer written as errors in the journal.
- The installer's API test checks `GET /api/v2/status`; it called an endpoint that did not exist.
- `uninstall.sh` removes what a stopped service leaves; `config.yaml` is kept.

**Internet, DHCP and QoS**

- Disabling Internet also resets the connections already open.
- The DHCP leases of an access point are deleted when it ends.
- Active QoS profiles stop when their access point is released or expires.

**Web UI**

- A reload keeps the saved reservations unless the server answers `404`.
- A connection error no longer suggests a CORS problem.

### 🔧 Maintenance

- Documentation rewritten in ASD-STE100 Simplified Technical English and checked against the code. `CLAUDE.md` holds the project rules.
- New AP creation procedure (`docs/ap-creation-procedure.md`) for API client developers: the sequence from reservation to release, each answer, and the complete retry rules.
- New [docs/error-codes.md](docs/error-codes.md): every `detail.code`, its HTTP status, `Retry-After` and the client action.
- New [architecture](docs/architecture.md) guide: startup, threads, creation, retries, watchdog and recovery.
- Swagger: new introduction (quick start, conventions, error tables, retry rules), a stable `operationId` and a schema for every answer, so a client can be generated from `/openapi.json`.
- API texts use "antenna" and "access point" only.
- The journal tells real problems apart: `ERROR` only when someone must act. Lines carry their syslog priority and `[ant=… res=…]`.
- At `log_level: INFO` the successful reads of the HTTP access log are not written.
- Journal entries for server errors include the operation, the HTTP status and the error code, without request data.
- Each access point keeps one control connection to hostapd: a crashed access point is restored in about a second.
- dnsmasq runs as a foreground child like hostapd, without PID files.
- An access point start runs fewer host commands; Internet and QoS requests no longer read the radio.
- A command timeout is the value passed, without a hidden minimum.
- hostapd advertises the country code (`ieee80211d=1`) on all bands and enables DFS/TPC (`ieee80211h=1`) on 5 GHz.
- `requirements.lock` pins the tested dependency versions; `make lock` regenerates it.
- Dependencies: `jq`, `network-manager` and the system `python3-pip` are no longer installed; `ip6tables`, `hostapd_cli`, `networkctl` and `usbreset` are checked.
- The network manager is split into smaller modules.
- Start failures are classified once, where they happen.
- A running access point is stored apart from its API answer; the watchdog restarts it from the original request.
- One device registry holds the antennas and their locks.
- The parts of the service are built once and started and stopped in a fixed order.
- The create job reports its outcome as a value; error codes are in one enum.
- Dead code removed, `flush_all_rules` included, which would have emptied the whole NAT table of the host.
- `wilab/wifi` is a regular Python package.
- The size limit of each component style in the web UI is doubled (warning at 4 kB, error at 8 kB): the web UI will be made again in 5.0.0.
- One `pyproject.toml` configures pytest, ruff and mypy; `make lint` and `make type-check` are clean. `update_version.sh` moves to `scripts/`.
- QoS catalogue rewritten with realistic values. Same ids.
- QoS is marked experimental in Swagger and in `docs/`: it will change in a future version. Do not use it in a stable test setup.
- Documented the safe recovery of a blocked USB antenna.

### ✅ Tests

- Tests are split into `tests/unit-tests/` (mocked hardware) and the new `tests/e2e-tests/`, which run on the Wi-Lab machine against the running service (`make test-e2e`, see `docs/e2e-testing.md`).
- The e2e tests cover the API contract, the asynchronous create and its cancels, the firewall rules, the watchdog repairs, the loss of an antenna and unclean restarts.
- The API contract (paths, fields, types, codes) is frozen in a snapshot: a change of it fails a unit test.
- A test makes sure that the documents name only operations that exist.
- A 14-hour simulation in about a second (`test_soak.py`): every access point must survive crashes and failures within the watchdog budgets (T-20).
- The long run adds a burst test with a chaos monkey that kills hostapd and dnsmasq, and checks that memory, descriptors and threads did not grow (PERF-7).
- The web UI route is tested against `..`, absolute and `//` paths (T-01).
- Web UI specs for the create (`make frontend-test`); unit coverage of the backend is 94 %.

### 🔌 API documentation

The API changed too much to list each difference from 3.x here. Write the API client again from
these documents:

| Document | Content |
|---|---|
| `docs/ap-creation-procedure.md` | **Start here.** How to create an access point: reservation, create, polling, stop, release, and the retry rules. |
| Swagger (`/docs` on the server) | The reference of every operation, with schemas, examples and error tables. A client can be generated from `/openapi.json`. |
| [docs/error-codes.md](docs/error-codes.md) | Every error code and the client action. |

**Not stable in 4.0:** `radio.tx_power_level` (no effect on the MT7921U). The API of the series 4 is being stabilized: each change is small, and it is agreed before it is made.

**QoS is experimental.** All of QoS (the API, the profiles and the behavior) will change in a future version. Do not use it in a stable test setup.

---

## [3.0.0] - 2026-04-18

### ✨ Features

- **QoS Profiles**: simulate network conditions per reservation with a profile, an ordered sequence of timed steps. Each step sets bandwidth limits, a 0–100 quality score (mapped to packet loss, delay, jitter and corruption via netem) or advanced netem overrides. Playback modes: `loop`, `bounce`, `once`, `once-hold-last`.
- **Built-in profile catalogue**: 10 ready-to-use profiles (4G urban/highway/rural/tunnel/stadium, 4G-to-3G fallback, WiFi interference, satellite link, progressive degradation). Add custom profiles as `*.json` files in `wilab/data/qos-profiles/`; they are validated against a JSON Schema at startup.
- **Inline static QoS**: sending speed/quality parameters directly creates a single-step `once-hold-last` profile, applied until stopped.
- **Profile source**: each profile has a `source_file` field (the JSON file it was loaded from, or `"generated"` for inline QoS), in the catalogue and in the active profile state.
- **Step count**: the `steps` field of the profile state gives the number of steps of the active profile.
- **New API endpoints:**
  - `GET /api/v1/qos/profiles`: the full catalogue (no auth)
  - `POST /api/v1/interface/{rid}/qos/profile`: start a profile or inline QoS
  - `GET /api/v1/interface/{rid}/qos/profile`: active profile state
  - `DELETE /api/v1/interface/{rid}/qos/profile`: stop and clear (`200` with confirmation, `404` if no active profile)

### 🔧 Maintenance

- New dependency `jsonschema>=4.19.0` (`requirements.txt`), and `types-jsonschema` for development.

### ✅ Tests

- New QoS test suite (113 tests): models, catalogue loading, profile playback in all 4 modes, inline profiles, API endpoints and the `tc` driver.

---

## [2.5.1] - 2026-04-18

### 🐛 Bug Fixes

- The frontend accepts `expires_at: null` and `expires_in: null` from `GET /api/v1/interface/{reservation_id}/network` for unlimited reservations.

### 🔧 Maintenance

- `update_version.sh` accepts `--bump-to X.Y.Z` for non-interactive version bumps; without it, it still prompts.

---

## [2.5.0] - 2026-04-16

### ✨ Features

- **API docs links in the toolbar**: two frontend toolbar buttons open Swagger UI and ReDoc in a new tab.
- **Reservation policy API**: `GET /api/v1/status` returns a `reservation_policy` object with `min_seconds`, `max_seconds` and `allow_unlimited`, replacing the flat `allow_unlimited_reservation` field.
- **Dynamic reservation dialog**: the frontend validates the duration against the server's min/max, shows it as a live `00h 00m 00s` badge and shows the valid range below the input.

### 🐛 Bug Fixes

- Unlimited reservations no longer cause a `TypeError` in the network status and Internet enable/disable.
- `start-service.sh` prints colored URL lines instead of raw escape codes.

### 🔧 Maintenance

- **Removed the `default_timeout` config parameter**: the reservation duration is always set with `duration_seconds` in the API.
- **Updated documentation**: README rewritten with the current config format, an API usage example and the Makefile workflow; outdated `net_id` references and obsolete curl examples removed.

---

## [2.4.0] - 2026-04-16

### ✨ Features

- **Token login dialog**: on first load, the frontend asks for the Bearer token and keeps it in `localStorage` for all API requests. A lock button in the toolbar changes the token at any time.

### 🐛 Bug Fixes

- **Security:** the hardcoded `authToken` is removed from the frontend environment files; the token is entered at runtime, so no secret is in the source code.
- **Security:** the hardcoded IP is removed from the development environment; both environments use the relative path `/api/v1`.
- **Security:** a `401` answer clears the invalid token and asks for a new one at once.

### 🔧 Maintenance

- The frontend keeps the auth token in one service, using `localStorage`.
- New frontend dialog to enter or update the auth token.

---

## [2.3.0] - 2026-04-01

### 🐛 Bug Fixes

- **Auto-stop network on reservation release**: releasing a reservation (single or bulk) stops the network on its device. Before, the network kept running until its expiry, leaving AP/DHCP/NAT resources behind.

---

## [2.2.0] - 2026-03-31

### ✨ Features

- **Unlimited reservations**: with `allow_unlimited_reservation: true` in the config, `duration_seconds: 0` creates a reservation with no expiry, active until released.
- **Duration validation**: `POST /device-reservation` validates `duration_seconds` against `min_timeout` and `max_timeout` from the config (before, only the frontend checked it).
- **`min_timeout` floor**: `min_timeout` cannot be set below 10 seconds.

### 🔧 Maintenance

- **Frontend unlimited UX**: the reservation dialog shows an "Unlimited" checkbox when allowed; owned cards show "∞ Unlimited" instead of a countdown, occupied cards "Occupied — No expiry".

### 🔌 API Changes

#### `POST /api/v1/device-reservation`

- `duration_seconds: 0` creates an unlimited reservation (requires `allow_unlimited_reservation: true` in config)
- `duration_seconds` is now validated server-side against `min_timeout` / `max_timeout`; returns 422 if out of bounds
- Response fields `expires_at` and `expires_in` are now **nullable** (`null` for unlimited reservations)

#### `GET /api/v1/device-reservation/{reservation_id}`

- Response fields `expires_at` and `expires_in` are now **nullable** (`null` for unlimited reservations)

#### `GET /api/v1/status`

- New field: `allow_unlimited_reservation` (boolean) — reflects the server config
- Each network entry now includes `reserved` (boolean) — distinguishes "available" from "occupied unlimited" when `reservation_remaining_seconds` is `null`
- `reservation_remaining_seconds` is `null` for unlimited reservations (previously only `null` when not reserved)

#### `GET /api/v1/interface/{reservation_id}/network`

- `expires_at` and `expires_in` are now **nullable** (`null` for unlimited reservations)

#### New config parameter

```yaml
# Set to true to allow unlimited reservations (duration_seconds: 0)
allow_unlimited_reservation: false
```

---

## [2.1.0] - 2026-03-28

### ✨ Features

- **Available WiFi Channels API**: new endpoint listing the WiFi channels supported by a reserved device, split by band.
- **Channel cache warm-up**: channel information is read at startup, so the first API call is answered from the cache.
- **Channel validation**: 5 GHz channels 169/173/177 are recognized, and network creation refuses unsupported or disabled channels with a clear `422`.
- **Configurable country code**: the WiFi regulatory domain is set with `country_code` in `config.yaml` (default `IT`).
- **Regulatory domain at startup**: `iw reg set` applies the configured country code before the channel warm-up, so channel flags are correct; channels marked `No IR` are treated as disabled.

### 🔧 Maintenance

- **Reorganized `scripts/`**: 10 obsolete API helper scripts removed; `restart-service.sh` split into `scripts/stop-service.sh` and `scripts/start-service.sh`.
- **Makefile service targets**: new `make stop`, `make start`, `make restart`; duplicate `build-release`/`run-release` targets removed.
- **Tests independent of the host config**: tests use their own `tests/test.config.yaml`, so they pass whatever the host `config.yaml`.

### 🔌 API Changes

#### New endpoint

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/interface/{reservation_id}/network/available-channels` | List supported WiFi channels for the reserved device |

Response body:
```json
{
  "interface": "wlxbc071dc527d6",
  "channels_24ghz": [
    { "channel": 1, "frequency_mhz": 2412, "max_power_dbm": 20.0, "disabled": false },
    { "channel": 14, "frequency_mhz": 2484, "max_power_dbm": 0.0, "disabled": true }
  ],
  "channels_5ghz": [
    { "channel": 36, "frequency_mhz": 5180, "max_power_dbm": 23.0, "disabled": false },
    { "channel": 169, "frequency_mhz": 5845, "max_power_dbm": 0.0, "disabled": true }
  ]
}
```

Each channel includes frequency in MHz, maximum TX power in dBm, and a disabled flag. Disabled channels (blocked by regulatory domain) are reported with `max_power_dbm = 0.0` by convention. Channel data is resolved from `iw phy` on first request and cached in memory for subsequent calls.

---

## [2.0.0] - 2026-03-27 - ⚠️ Unreleased version ⚠️

Major release introducing a reservation-based device lifecycle. Users must now acquire a time-limited reservation token before performing any network operation. The frontend has been redesigned around this workflow, showing all physical interfaces as cards with real-time status and allowing multiple simultaneous reservations.

### ⚠️ Breaking Changes

- **`net_id` removed from the configuration.** Each device is identified by its interface name; the new required field `display_name` replaces the `net_id` label.
  ```yaml
  # Before
  networks:
    - net_id: "ap-01"
      interface: "wlxbc071dc527d6"

  # After
  networks:
    - interface: "wlxbc071dc527d6"
      display_name: "bench-antenna-1"
  ```
- **Network, Internet and TX power routes take `{reservation_id}`** instead of `{net_id}`; every operation needs a valid reservation token.
- **The `timeout` parameter of network creation is removed.** The reservation `duration_seconds` is the only lifetime: WiFi stops when the reservation expires.

### ✨ Features

- **Device reservations**: get a time-limited token before any network operation. The API assigns the first free device and returns an 8-character hex token; at expiry the network stops, the device is released and the token is invalidated. When all devices are taken, the API returns the estimated wait until one is free.
- **Frontend reservation UX**: every physical interface is a card (refreshed every 10 seconds) that is owned (with WiFi controls), occupied by another user (with a countdown) or available. Users can hold several reservations, each with a countdown; "Release All" frees all owned devices after a confirmation. Reservations survive a page reload, and when capacity is full a countdown shows when the next device is free.
- **Installer state**: installer stages share a persistent state across precondition checks, install stages and post-install tests.

### 🔧 Maintenance

- Configuration example updated: `interface` + `display_name`, no `net_id`.
- Networking docs: "Secure Timeout Configuration" replaced with "Reservation-Driven Timeout".
- Developer guide updated with the new config format and Makefile workflow.

### 🔌 API Changes

#### New endpoints — Reservation

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/device-reservation` | Reserve the first available device. Body: `{ "duration_seconds": <int> }`. Returns `reservation_id`, `display_name`, `interface`, `expires_at`, `expires_in`. |
| `GET` | `/api/v1/device-reservation/{reservation_id}` | Query reservation status. Returns same fields as create. `404` if expired or unknown. |
| `DELETE` | `/api/v1/device-reservation/{reservation_id}` | Release a single reservation. `404` if not found. |
| `DELETE` | `/api/v1/device-reservation` | Release all active reservations at once. Returns `{ "released": <count> }`. |

When all devices are reserved, `POST` returns `409 Conflict`:
```json
{
  "detail": {
    "error": "No device available",
    "next_available_at": "2026-03-27 14:30:00",
    "next_available_in": 120
  }
}
```

#### Changed endpoints

- **`POST /api/v1/network/{reservation_id}`** — path parameter changed from `net_id` to `reservation_id`; `timeout` field removed from request body.
- **`GET /api/v1/network/{reservation_id}`** — always returns `expires_at` (ISO 8601 UTC) and `expires_in` (seconds), even when WiFi is off.
- **`DELETE /api/v1/network/{reservation_id}`** — stops the network but does not release the reservation.
- **`POST|DELETE /api/v1/internet/{reservation_id}`** — path parameter changed from `net_id` to `reservation_id`.
- **`GET|PUT /api/v1/txpower/{reservation_id}`** — path parameter changed from `net_id` to `reservation_id`.
- **`GET /api/v1/status`** — each device now includes `reservation_remaining_seconds` (integer or `null` when unreserved) and `display_name`.
- **`GET /api/v1/debug`** — each network entry includes `reservation_id` and `display_name`.

---

## [1.5.0] - 2026-03-24

### 🔧 Maintenance

- Troubleshooting is consolidated in `docs/troubleshooting.md`, with a note that the diagnostics scripts need the right interface names.
- `docs/installation-guide.md` is removed; its content is in README.md and `docs/troubleshooting.md`.
- The API reference is Swagger UI at `http://localhost:8080/docs`; hardcoded examples are removed from `docs/swagger.md`.
- `docs/readme-dev.md` uses Makefile targets (`make venv`, `make test-local*`, `make type-check`) instead of manual commands.
- New `make lint` and `make lint-fix` targets (Ruff `>=0.3.0`), part of the pre-commit checklist.
- New `make type-check` target (MyPy `>=1.8.0`); warnings are expected while type hints are added.
- Ruff fixes applied across the codebase (unused imports and variables, f-strings without placeholders).

---

## [1.4.0] - 2026-03-23

### ⚠️ Breaking Changes

- Network and Internet calls answer a short message instead of the network details: `POST` and `DELETE /api/v1/interface/{net_id}/network` return `{"detail": "Network {net_id} created successfully"}` / `{"detail": "Network {net_id} stopped successfully"}`, and `POST .../internet/enable` / `disable` return `{"detail": "Network {net_id} internet enabled successfully"}` / `{"detail": "Network {net_id} internet disabled successfully"}`. Read the network details with `GET /api/v1/interface/{net_id}/network`.
- Validation errors are a plain string: `{"detail": "..."}` instead of the Pydantic list.
- `DELETE /api/v1/interface/{net_id}/network` returns `404` for an unknown `net_id` and `409` when the network is already inactive.

### 🐛 Bug Fixes

- **Security:** `GET /api/v1/debug` requires a valid Bearer token like the other protected endpoints; before, it exposed system debug information (services, interfaces, diagnostics) without authentication.

---

## [1.3.0] - 2026-03-18

### ⚠️ Breaking Changes

- TX power responses use a nested `tx_power` object (`requested_level`, `reported_level`, `reported_dbm`); the flat fields `current_level`, `current_dbm` and top-level `reported_dbm` and the warning field are removed.

### ✨ Features

- **Connected clients table**: each active AP card lists its clients with `IP Address` and `MAC Address`, or a message when none is connected.
- **Network card details**: new `TX Power` row (same labels as the creation dialog) and `Expires in` row (`h m s`); the card border is green when Internet is enabled and yellow when disabled.
- **AP diagnostic utility**: restored as `diagnostics/diagnose-ap.py` (was `scripts/10-diagnose-ap.py`), with usage examples for running it from the repository root.
- **Requested vs reported TX power**: `GET /api/v1/interface/{net_id}/network` and `GET /api/v1/interface/{net_id}/txpower` return `tx_power` with `requested_level`, `reported_level` and `reported_dbm`.
- Network cards: a single right-aligned `Connected Clients:` count, tighter spacing, and the WiFi icon, network name and interface left-aligned in the header.
- Network cards: the Internet status is an icon badge in the top-right corner (green `cloud_done` "Internet available", yellow `cloud_off` "Internet disabled").
- Inactive cards show `Access point <net_id> disabled.` with the name in bold, and cards show `TX Power requested/reported`.

### 🐛 Bug Fixes

- `POST /api/v1/interface/{net_id}/txpower` returns `422 Unprocessable Entity` when the interface reports a different power than requested, instead of a success with a warning.
- `POST /api/v1/interface/{net_id}/txpower` returns `422` for out-of-range levels with `{"detail": "Requested power out of range. Valid values are 1, 2, 3, 4."}`.

### 🔧 Maintenance

- Swagger examples for `GET .../network`, `GET .../txpower` and `POST .../txpower` (success, out-of-range `422`, hardware mismatch `422`) match the nested `tx_power` shape.
- Client and traffic planning docs merged into `TODOs/clients-info-and-statistics.md`; `TODOs/traffic-statistics.md` removed.

---

## [1.2.1] - 2026-03-18

### ✨ Features

- **Dynamic WiFi network names**: each AP gets its own SSID (`test-network-ap-01`, `test-network-ap-02`, ...), generated by the frontend from the AP ID.

### 🐛 Bug Fixes

- **Hostapd startup timeout**: the command timeout is configurable with an 8 s default (was a fixed 1 s) and at least 5 s, fixing intermittent "Failed to start hostapd" errors.

### 🔧 Maintenance

- **Setup → Install renaming**: `install/02-setup-stages/` is now `install/02-install-stages/`, with matching variable names (`INSTALL_DIR`, `install_common_vars()`); no compatibility alias.
- **API documentation**: `401 Unauthorized` responses are documented in Swagger for every protected endpoint.
- **Development tooling**: new `restart-service.sh` script to stop and start the service quickly.
- Frontend build: bundle size and warnings reviewed; the Docker multi-stage frontend build is unchanged.

---

## [1.2.0] - 2026-01-29

### ⚠️ Breaking Changes

- **Unified network endpoint**: `/interface/{net_id}/status`, `/interface/{net_id}/summary` and `/interface/{net_id}/clients` are removed. `GET /interface/{net_id}/network` returns the whole network state, with new `dhcp`, `clients` and `clients_connected` fields.

### ✨ Features

- **Version display**: the frontend page title shows the software version (1.2.0).
- **Swagger examples**: `net_id` parameters are prefilled with `ap-01`.
- **System health**: `/api/v1/status` (renamed from `/health`) checks dnsmasq, iptables NAT and the upstream interface, and reports `ok`, `standby` (no network active) or `degraded`.
- **Debug endpoint**: new `/api/v1/debug` with system information (OS, kernel, Python, uptime), active networks, DHCP leases, iptables rules and hostapd/dnsmasq status (about 600 ms).
- The frontend reads the network state with one API call instead of two or three.

### 🐛 Bug Fixes

- **Security:** `/api/v1/status` requires the authentication token, like the other system status endpoints.

### 🔧 Maintenance

- `/status` fields are ordered `version`, `status`, `networks`, `active_networks`, `checks`.
- Internal cleanup: routes renamed and merged, redundant code removed (251 lines) from backend and frontend.
- Swagger and `TODOs/api-simplification.md` updated for the unified endpoint.

---

## [1.1.0] - 2026-01-29

### ✨ Features

- **CORS**: the frontend and backend can be served from different origins; allowed origins are configurable.

### 🐛 Bug Fixes

- The installer homepage test uses a GET request for reliable HTTP detection.
- iptables rules are no longer created twice.
- Gateway assignment is fixed.
- The number of connected clients is reported correctly.

### 🔧 Maintenance

- **Modular installer**: `install.sh` is a slim orchestrator that runs 15 stages (5 preconditions, 5 setup, 5 tests) discovered at runtime from `install/` in numeric order, with shared functions in `install/common.sh`; add a stage without editing `install.sh`. `install/99-final-test.sh` verifies the installation.
- **API routes**: split by domain (clients, health, internet, network, txpower).
- All `install.sh` and `uninstall.sh` scripts are executable.
- The uninstall script takes the Docker `IMAGE_NAME` from `deploy_frontend.sh`.
- Swagger/OpenAPI responses document their HTTP status codes.
- `config.yaml` comes with an example file.
- Development guidelines updated.
- The service is renamed from `wilab.service` to `wi-lab.service`.

### ✅ Tests

- Tests no longer need Wi-Fi hardware, so they run in CI.

---

## [1.0.0] - Initial Release

### ✨ Features

- **WiFi networks**: create and manage networks with custom SSID and WPA2 security, with a full lifecycle (create, activate, deactivate, delete).
- **Clients**: real-time monitoring and tracking of connected devices, with connection history and statistics.
- **DHCP server**: configurable subnets, automatic IP assignment and lease management.
- **NAT and Internet access**: Internet for clients through an automatically detected upstream connection.
- **Traffic control**: Linux `tc` integration and TX power management.
- **REST API**: network operations, a health check endpoint and Swagger/OpenAPI documentation.
- **Frontend**: Angular web application for network status and client management, with a production Docker build.
- **Systemd service**: starts automatically on boot.
- **Docker**: containerized deployment with Docker Compose; the frontend build runs in Docker.
- **Security**: HTTPS for the API, configuration validation at startup, network isolation checks and safe cleanup of system resources.
- **Installation**: automated multi-stage setup with verification, service registration and health checks.

### 🔧 Maintenance

- Requirements: Linux with WiFi support (hostapd, dnsmasq), Python 3.8+, Docker and Docker Compose.
- Documentation: setup and installation, API with examples, network configuration, troubleshooting and development guidelines.

---
