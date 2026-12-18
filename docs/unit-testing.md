# Wi-Lab Unit Testing Guide

Wi-Lab uses `pytest` for its tests. This guide shows how to run the unit tests and how to write a
new one.

The tests are in three folders:

| Folder | What it runs | How |
|---|---|---|
| `tests/unit-tests/` | Unit and API tests with mocked hardware. Run them on every change. | `make test-local-quick` (also the default path of `pytest`) |
| `tests/e2e-tests/` | End-to-end tests against the service on the Wi-Lab machine. They change a live system. | `make test-e2e`, see [e2e-testing.md](e2e-testing.md) |
| `tests/long-run/` | Stress tests of two hours against the service on the Wi-Lab machine. They change a live system. | See [e2e-testing.md](e2e-testing.md#long-run-stress-tests) |

This guide is about the unit tests. The unit tests are safe on any machine: `conftest.py` mocks
every host command. Do not run them with `sudo`.

---

## Quick Start

### Setup

```bash
make venv                                        # .venv with the runtime dependencies
.venv/bin/pip install -r requirements-dev.txt    # pytest, pytest-cov, httpx, ruff, mypy
```

The full setup is in [readme-dev.md](readme-dev.md#development-environment-setup).

### Run All Tests

The Makefile is the only entry point for the checks:

```bash
# Short output, no coverage: use it after each change
make test-local-quick

# Verbose, with the coverage report in the terminal
make test-local

# With the HTML coverage report in htmlcov/index.html
make test-local-cov
```

No CI runs these tests ([readme-dev.md](readme-dev.md#make-targets)).

One run takes approximately 100 seconds. To get the number of tests, run
`make test-local-quick`.

### Run Specific Tests

```bash
# Run one test file
.venv/bin/pytest tests/unit-tests/test_config.py

# Run one test class
.venv/bin/pytest tests/unit-tests/test_wifi.py::TestNetworkLifecycle

# Run one test method
.venv/bin/pytest tests/unit-tests/test_api.py::TestAuthentication::test_request_without_auth

# Run the tests whose name matches a pattern
.venv/bin/pytest tests/unit-tests/ -k "reservation"
```

### Useful Options

`pyproject.toml` holds the `pytest` configuration. It sets `tests/unit-tests` as the default path
and these options: `-v --tb=short --strict-markers -ra`.

| Option | Effect |
|---|---|
| `-q` | Short output |
| `-s` | Show the output of `print()` and let `breakpoint()` use the terminal |
| `-x` | Stop after the first failure |
| `--maxfail=3` | Stop after three failures |
| `--tb=long`, `--tb=line`, `--tb=no` | Change the traceback format |
| `-m "not slow"` | Do not run the tests with the `slow` marker (only `test_soak.py` has it) |
| `--cov=wilab.wifi --cov-report=term` | Coverage for one package |

Each marker must be in `pyproject.toml`, because `--strict-markers` refuses an unknown marker.

---

## Test Structure

### Support Files

| File | Content |
|---|---|
| `conftest.py` | Shared fixtures and helpers. It mocks every host command. |
| `helpers.py` | `FakeClock` (replaces the time functions) and `CommandRecorder` |
| `test.config.yaml` | The configuration that the tests load |
| `data/` | Recorded command output (`iw_phy_info_mt7921u.txt`) |

### Test Files

Each row is one file in `tests/unit-tests/`. The identifiers (for example `WD-4`) are the IDs of
the work items.

**Configuration and startup**

| File | Subject |
|---|---|
| `test_config.py` | Load of `config.yaml`: necessary settings, limits, watchdog section, `log_level` |
| `test_access_point_start.py` | `access_point_start`: the time limits of a start, for each driver; their use in hostapd, the retries of a create and the watchdog |
| `test_config_validation.py` | `main.py --validate-config`: errors without values, no secrets in the output |
| `test_startup.py` | `main.py` uses one configuration and listens on the configured port |
| `test_precheck.py` | Startup prechecks: a fatal result stops the service with exit code 78 (NM-1) |
| `test_installer_network_manager.py` | The installer stages that disable NetworkManager and `wpa_supplicant`, and step 4 of `uninstall.sh`, with stubs of the host commands: each branch, the rollback when the default route or the gateway is lost (NM-1) |
| `test_runtime_cleanup.py` | Startup removes what an unclean shutdown left (STAB-4) |
| `test_updates.py` | Security updates that need a restart: found, shown in `/status`, not applied |
| `test_requirements_lock.py` | `requirements.lock` pins each dependency of `requirements.txt` (STAB-7) |

**API contract**

| File | Subject |
|---|---|
| `test_api.py` | Status, authentication, access point create/read/stop, Internet control, removed paths (also the TX power endpoints), every route below `/api/v2` |
| `test_api_contract.py` | The API contract of 4.1 (paths, methods, operation IDs, parameters, status codes, fields, types, enums) equals the snapshot `data/api-contract-4.1.json`; texts do not count. After a deliberate change: `WILAB_UPDATE_CONTRACT=1 .venv/bin/pytest tests/unit-tests/test_api_contract.py` and commit the snapshot |
| `test_docs_match_api.py` | Every operation that a document names exists, and no document names a removed operation |
| `test_docs_lists_match_code.py` | Each value of `error.stage` and of the antenna `state` in the code is in each document and Swagger text that lists them (RV-23) |
| `test_docs_version.py` | Each folder `docs/api/<version>/` has `api-<version>.md`, `api-client-guide-<version>.md` and `changelog-api.md` (not the first folder); the folder of `VERSION` exists and no folder is of a later version; each reference names the current version, except in `CHANGELOG.md` and `docs/<N>.x/` (an existing folder) and in the folders of the previous versions |
| `test_update_version.py` | `scripts/update_version.sh` on a small copy of the repository: each file gets the new version, the dependencies of `package-lock.json` do not change, the new folder of the API documents has the two documents and `changelog-api.md`, the previous folder does not change, and the script stops if a file does not have the new version or if the new folder exists. `make lint-fix` examines the same paths as `make lint` |
| `test_api_md.py` | `docs/api/<version>/api-<version>.md` has one section for each operation, one row for each input and one row for each field of a successful answer; the requirement, the default, the type, the values and `null` agree with the OpenAPI schema |
| `test_swagger_examples_complete.py` | Each Swagger request example has every field, also the optional ones; each response example has every field that the server sends |
| `test_shutdown_order.py` | At the service stop the watchdog stops before the discovery and the access points (FS-11) |
| `test_reservation.py` | Reservation module and reservation endpoints |
| `test_idempotency_key.py` | The header `Idempotency-Key` of `POST /reservations`: one key never reserves two antennas, `409 / 1014`, the wait of a repeat that arrives during the first request |
| `test_async_create.py` | Asynchronous create: `202`, polling of `GET /access-point/{reservation_id}`, cancel by release or stop |
| `test_cancellable_starts.py` | Starts that do not come from the create job can be cancelled (REV-6) |
| `test_network_sections.py` | Sectioned create body, sectioned `GET` response, Swagger groups (API-8) |
| `test_network_not_active.py` | An action without an access point answers `409 / 1007`; after an incomplete stop `409 / 1012` (API-2, REV-9) |
| `test_network_stop.py` | Partial failures of a stop, one phase at a time (REV-7) |
| `test_device_busy.py` | A request does not wait without limit for a busy antenna: `503 / 1006` (RACE-1) |
| `test_strict_types.py` | A request body accepts only the documented JSON types (API-6) |
| `test_error_codes.py` | Each error code that the API can answer is in `docs/error-codes.md` (API-3) |
| `test_antenna_selection.py` | `antenna_selection`: how a reservation without `interface` selects a free antenna |
| `test_antenna_state.py` | `state` of an antenna in `GET /antennas`: one value, the first that applies |
| `test_keep_alive.py` | The server keeps an idle HTTP connection longer than the polling interval of an API client |
| `test_qos_experimental.py` | Swagger shows that each QoS operation is experimental |
| `test_openapi_examples.py` | Each `200` example in the OpenAPI schema agrees with its response model (API-9) |
| `test_network_creation_recovery.py` | Retries of radio failures in a create, USB recovery, watchdog restore, and the API rules of [readme-dev.md](readme-dev.md#api-rules) |
| `test_docs_page.py` | `/docs` hides the token in the request that Swagger UI shows |
| `test_export_api_docs.py` | `scripts/export_api_docs.py`: schema bundle for the offline API documentation |
| `test_antenna_health.py` | `health` of `GET /antennas/{interface}`: repair budgets, quarantines, USB resets |
| `test_channels.py` | Channel manager and `GET /antennas/{interface}/capabilities` |

**Status and health**

| File | Subject |
|---|---|
| `test_status_checks.py` | The health checks of `/status` look only at the processes and rules of Wi-Lab (BUG-2) |
| `test_status_snapshot.py` | `/status` comes from one snapshot (RACE-2) |
| `test_status_cost.py` | The check that an access point runs does not send a command to the antenna (PERF-2) |
| `test_usage_stats.py` | The uptime in `GET /status` and the real reserved time of each antenna in `GET /antennas` |
| `test_heartbeat.py` | Pings to the systemd watchdog (STAB-1) |
| `test_loop_supervision.py` | A background loop continues after an exception and logs a repeated one once (WD-9) |

**Wi-Fi, hostapd and antennas**

| File | Subject |
|---|---|
| `test_wifi.py` | `NetworkManager`: life cycle of an access point, Internet control, client list, `hostapd` readiness and configuration |
| `test_wifi_modes.py` | Encryption, channel width, Wi-Fi generation (HAP-10, HAP-11) |
| `test_models.py` | Validation of the create request (BUG-1) |
| `test_clients.py` | Client list of an access point: station dump joined with the DHCP leases |
| `test_discovery.py` | Discovery of antennas at startup and later |
| `test_devices.py` | `DeviceRegistry`, the one list of managed antennas (ARCH-4) |
| `test_device_retirement.py` | An antenna whose interface is gone is retired when nothing holds it (WD-5) |
| `test_drivers.py` | `make reload-drivers` loads each kernel module again once (ARCH-11 D1) |
| `test_hostapd_ctrl.py` | Control connection to `hostapd`, against a fake `hostapd` socket (PERF-4) |
| `test_hostapd_output.py` | The last output lines of `hostapd` go to the journal without secrets (HAP-8) |
| `test_startup_classification.py` | A startup failure is classified by its exception (HAP-3) |
| `test_startup_firewall.py` | An access point does not report success without its NAT and isolation rules (NET-2, NET-4) |
| `test_failures.py` | One failure classification (ARCH-2) |
| `test_small_races.py` | Small races and edge cases in `wilab/wifi` and `wilab/network` (REV-12) |

**Watchdog, recovery and cleanup**

| File | Subject |
|---|---|
| `test_watchdog.py` | Restore budget, retries after a failed restore, DHCP repair (WD-1, WD-2, WD-3) |
| `test_network_verify.py` | The watchdog checks what an access point needs apart from its processes (WD-7) |
| `test_device_loss.py` | Antennas that disconnect, and quarantined antennas that come back (WD-4, WD-5) |
| `test_cleanup_backoff.py` | A cleanup that fails is tried again in the background with backoff (WD-6) |
| `test_lifecycle_hygiene.py` | A create/stop cycle logs no ERROR and leaves nothing (T-13, T-21) |
| `test_soak.py` | Approximately 14 simulated hours of random faults on four antennas (T-20, marker `slow`) |

**Network**

| File | Subject |
|---|---|
| `test_dhcp.py` | `dnsmasq` configuration, start and stop |
| `test_nat.py` | NAT and Internet forwarding |
| `test_isolation.py` | Isolation rules between access points |
| `test_host_guard.py` | Clients of an access point cannot connect to the Wi-Lab host (SEC-3) |
| `test_firewall_lock.py` | Each `iptables` call waits for the xtables lock (NET-1) |
| `test_captive.py` | Simulated captive portal |
| `test_subnet.py` | Networks of the host that a DHCP subnet must not use |
| `test_unmanaged.py` | `systemd-networkd` does not manage the Wi-Lab antennas |
| `test_qos.py` | QoS (`tc`) management |
| `test_qos_profile.py` | QoS profiles: models, catalogue, manager, API |

**Commands, logging and tools**

| File | Subject |
|---|---|
| `test_commands.py` | Wrappers of the host commands, stop of a process, stuck commands |
| `test_logging_rules.py` | The [logging rules](readme-dev.md#logging-rules) and `wilab/log.py` (ARCH-10) |
| `test_helpers.py` | The shared test tools of `helpers.py` |
| `test_ci_workflow.py` | There is no CI workflow until its refactoring in 5.0.0 |

**Frontend sources**

| File | Subject |
|---|---|
| `test_frontend_static.py` | The frontend route serves no file outside the frontend directory (T-01, SEC-1) |
| `test_frontend_api_codes.py` | The frontend handles the codes 1006 and 1007 |
| `test_frontend_captive_portal.py` | The frontend lets the user select the captive portal and shows its state |
| `test_frontend_tx_warning.py` | The TX power warnings of the frontend |
| `test_frontend_wifi_modes.py` | The frontend offers what the antenna supports (HAP-10, HAP-11) |
| `test_frontend_watched_card.py` | Each card shows the state of its antenna. A card that another user reserved shows its access point: grey, without the password, without buttons |

`test_soak.py` reads two environment variables: `WILAB_SOAK_STEPS` (default `10000`, 5 seconds
each) for a longer simulation, and `WILAB_SOAK_SEED` for a different one.

### Frontend Specs

The frontend has its own specs (`frontend/src/**/*.spec.ts`; today
`wilab-api.service.spec.ts`, for the create of `WilabApiService`; `duration.spec.ts`, for
the format of the durations; `antenna-state.spec.ts`, for the labels of the antenna states). Run them with
`make frontend-test`. The target compiles the specs with the `tsc` of the project. Then the test
runner of Node runs them in the frontend build image. The RxJS `TestScheduler` controls the
polling times. A browser is not necessary. Docker is necessary.

---

## Writing Tests

### Rules

- Add tests for each change.
- Make each test independent. Do not use the result of a different test. Do not change global
  state.
- Mock every host command. `conftest.py` does this for you and refuses to start a real `hostapd`
  ("hostapd must be mocked in tests").
- Test the success path and the failure paths.
- Give each test a name that tells what it tests: `test_network_expires_after_timeout`, not
  `test_network`.
- Prefer one subject for each test. Then a failure shows which behavior is wrong.
- Put a new marker in `pyproject.toml` before you use it.

### Test File Structure

```python
import pytest
from wilab.models import NetworkCreateRequest
from wilab.wifi.hostapd import HostapdError
from wilab.wifi.manager import StartupFailure

REQUEST = NetworkCreateRequest(
    ssid="TestAP", channel=6, band="2.4ghz", encryption="wpa2",
    password="test1234", tx_power_level=4,
)


class TestNetworkCreation:
    """Test suite for network creation functionality."""

    def test_start_network_success(self, clean_manager, monkeypatch):
        """Test successful network creation (clean_manager comes from conftest.py)."""
        # conftest.py refuses to launch a real hostapd: mock its start.
        monkeypatch.setattr(clean_manager.hostapd_manager, "start", lambda **kwargs: None)
        device = clean_manager.config.antennas[0].device_id
        result = clean_manager.start_network(device, REQUEST)

        assert result.active is True
        assert result.ssid == "TestAP"

    def test_start_network_hostapd_failure(self, clean_manager, monkeypatch):
        """Test network creation when hostapd fails."""
        def fail(*args, **kwargs):
            raise HostapdError("hostapd failed")
        monkeypatch.setattr(clean_manager.hostapd_manager, "start", fail)

        device = clean_manager.config.antennas[0].device_id
        with pytest.raises(StartupFailure):
            clean_manager.start_network(device, REQUEST)
```

### Common Fixtures

`conftest.py` supplies these fixtures:

| Fixture | Content |
|---|---|
| `config` | The configuration loaded from `test.config.yaml` (one time for each session) |
| `app` | The application built from the test configuration |
| `context` | The `AppContext` of `app`: its configuration, managers and discovery |
| `clean_manager` | A new `NetworkManager` with no access point and a mocked DHCP server |
| `mock_network_operations` (automatic) | Mocks `ip`, `iw`, `hostapd`, `dnsmasq` and the other host commands in each test |

Other automatic fixtures keep the tests away from the host: they set `CONFIG_PATH` to the test
configuration, stop the discovery of real antennas, and stop the background threads.

### Helpers of `conftest.py`

Each manager takes the `DeviceRegistry` of the managed antennas (ARCH-4):

- `configured_devices(config)` returns a registry with the enabled antennas of the test
  configuration. An application that the tests build starts with these antennas.
- `registry_of("dev0", "dev1")` returns a registry with the given interfaces.

Examples: `NetworkManager(config, configured_devices(config))`,
`ReservationManager(registry_of("dev0"))`.

`network_body(**flat)` builds the sectioned create body (`radio`, `wifi`, `internet`,
`captive_portal`) from flat fields.

Each create runs as in production: the `POST` answers `202` and the start runs in a background
job. `create_network(client, headers, url, body)` sends the `POST` and polls
`GET /access-point/{reservation_id}` until the start ends. It returns the `POST` answer and the
result: the access point, `state: start_failed` with `error`, or `404` with the `reason`.
If the server refuses the `POST` immediately (`422`, `409`, `404`), the function returns that
answer two times. `test_async_create.py` tests the contract itself (`202`, polling, cancel).

```python
body = network_body(ssid="TestAP", channel=6, band="2.4ghz", encryption="open", tx_power_level=4)
created, outcome = create_network(client, headers, f"/api/v2/access-point/{rid}", body)
assert created.status_code == 202 and outcome.json()["active"] is True
```

---

## Test Debugging

### Read the Output

Each line of the verbose output has the format
`path/to/test.py::TestClass::test_method STATUS [percentage]`.

| Status | Meaning |
|---|---|
| `PASSED` | The test passed |
| `FAILED` | An assertion failed or the test raised an exception |
| `SKIPPED` | A marker or a condition skipped the test |
| `XFAIL` | The test has the `xfail` marker and it failed, as expected |
| `XPASS` | The test has the `xfail` marker but it passed |

In the coverage report, `Stmts` is the number of statements, `Miss` is the number of statements
that no test ran, and `Cover` is the percentage of covered statements. The HTML report
(`make test-local-cov`, then `htmlcov/index.html`) shows the missed lines in red.

### Use the Python Debugger

```python
def test_something():
    result = my_function()
    breakpoint()  # The test stops here and the debugger opens
    assert result == expected
```

Then run the test with `-s`:

```bash
.venv/bin/pytest tests/unit-tests/test_api.py -s
```

---

## Common Issues

### "Module Not Found"

**Cause:** The dependencies are not installed, or the command does not use `.venv`.

**Solution:**
```bash
make venv
.venv/bin/pip install -r requirements-dev.txt
make test-local-quick
```

### "hostapd must be mocked in tests" or "Permission Denied"

**Cause:** A test used a real host command. Unit tests never need root: `conftest.py` mocks every
host command and refuses to start a real `hostapd`.

**Solution:** Do not run the unit tests with `sudo`. Mock the command that the test used (see the
next issue), or use the fixtures of `conftest.py`.

### A Mock Has No Effect

**Cause:** The patch path is incorrect.

**Solution:** Patch the name in the module that uses it, not in the module that defines it.

```python
# wilab/wifi/hostapd.py does `from ..network.commands import execute_command`.
# WRONG: @patch('wilab.network.commands.execute_command')
# RIGHT: @patch('wilab.wifi.hostapd.execute_command')
```

---

## Before a Commit

Do the checks of [readme-dev.md](readme-dev.md#before-a-commit): `make test-local-quick`,
`make lint` and `make type-check` must be clean.

---

## More Information

- **pytest documentation:** https://docs.pytest.org/
- **Mocking guide:** https://docs.python.org/3/library/unittest.mock.html
