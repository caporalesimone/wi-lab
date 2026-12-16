# Wi-Lab Development Guide

This guide is for a developer who changes Wi-Lab. It shows how to set up a development environment,
which rules the code must obey, and which checks to do before a commit.

An API client developer does not need this guide. The API client procedure is in
[api-client-guide-4.1.2.md](api/4.1.2/api-client-guide-4.1.2.md). The API reference is Swagger UI at `/docs`.

---

## Prerequisites

### System Requirements

- **OS:** Ubuntu 25 or newer for the installer and the service (`install.sh` checks it). The unit
  tests run on any Linux.
- **Python:** 3.11 or newer. The service and the checks of the project use Python 3.14.
- **RAM:** 2 GB minimum (4 GB recommended).
- **Disk:** 2 GB of free space.

### Required System Packages

The unit tests do not need the Wi-Fi tools. The service needs them.

```bash
# Wi-Fi tools and host tools (the list is in install/01-preconditions/04-tools.sh)
sudo apt-get install -y hostapd dnsmasq iptables iw iproute2 udev usbutils kmod procps make

# Development tools
sudo apt-get install -y git build-essential python3-dev python3-pip python3-venv
```

---

## Development Environment Setup

### 1. Clone the Repository

```bash
git clone https://github.com/caporalesimone/wi-lab
cd wi-lab
```

### 2. Create the Local Environment

```bash
# Create the virtual environment .venv with the runtime dependencies (requirements.lock)
make venv

# Install the development and test dependencies (necessary one time)
.venv/bin/pip install -r requirements-dev.txt

# Activate the environment (optional; the make targets do not need it)
source .venv/bin/activate
```

`requirements-dev.txt` adds these tools to the runtime dependencies of `requirements.lock`:

| Package | Use |
|---|---|
| `pytest` | Test framework |
| `pytest-cov` | Coverage report |
| `httpx` | HTTP client for the API tests and the e2e tests |
| `ruff` | Linter and code formatter |
| `mypy` | Static type checker |
| `types-PyYAML`, `types-jsonschema` | Type stubs for `mypy` |
| `packaging` | Read of the requirement files in `test_requirements_lock.py` |

`requirements.lock` pins each runtime dependency of `requirements.txt` to one version. Use
`make lock` to make it again. Then run the tests before you commit the file.

### 3. Make Sure That the Tools Work

```bash
# Show all development targets
make help

# Run the unit tests
make test-local-quick
```

### 4. Create the Local Configuration

```bash
# The service reads ./config.yaml, or the file that $CONFIG_PATH gives
cp config.example.yaml config.yaml
nano config.yaml
```

Every setting of `config.example.yaml` is necessary, except `customize_antennas` and `hostapd_debug_dir`.
Do a check of the file without a start of the service:

```bash
.venv/bin/python main.py --validate-config --config config.yaml
```

Never commit `config.yaml`, a token or a password.

---

## Running Wi-Lab Locally

The service changes the host: it starts `hostapd` and `dnsmasq` and writes `iptables` rules. It
must run as root on a host with Wi-Fi antennas. On the Wi-Lab machine the service runs under
systemd from the repository directory. A code change is active only after a restart.

```bash
make restart          # stop, wait 5 seconds, start (uses sudo)
```

Restart the service only when no API client uses it.

To run the application in a terminal, stop the systemd service first:

```bash
sudo .venv/bin/python main.py

# With automatic reload (create_app is the application factory).
# This command does not do the prechecks and the logging setup of main.py.
sudo .venv/bin/uvicorn wilab.api:create_app --factory --reload --host 0.0.0.0 --port 8080
```

When the service runs, these pages are available (the port is `api_port` of `config.yaml`):

- **Swagger UI:** `http://localhost:8080/docs`
- **ReDoc:** `http://localhost:8080/redoc`

The sequence of calls for an API client is in
[api-client-guide-4.1.2.md](api/4.1.2/api-client-guide-4.1.2.md).

---

## Make Targets

`make help` shows the full list. The [Makefile](../Makefile) is the only entry point for the
checks. The repository has no CI until 5.0.0. The CI needs a refactoring first.

| Target | Function |
|---|---|
| `make venv` | Create `.venv` from `requirements.lock` |
| `make clean-venv` | Remove `.venv` |
| `make lock` | Make `requirements.lock` again from `requirements.txt` |
| `make test-local` | Unit tests, verbose, with the coverage report |
| `make test-local-quick` | Unit tests, short output, no coverage |
| `make test-local-cov` | Unit tests with the HTML coverage report in `htmlcov/` |
| `make test-e2e` | E2E tests without a USB disconnection (changes a live system) |
| `make test-e2e-usb` | E2E tests with simulated USB disconnections (changes a live system) |
| `make lint` | `ruff check` on `wilab/`, `tests/`, `main.py`, `scripts/` |
| `make lint-fix` | `ruff check --fix` and `ruff format` on the same paths as `make lint` |
| `make type-check` | `mypy` on `wilab/`, `tests/unit-tests` and `tests/e2e-tests` |
| `make frontend-check` | Compile the frontend in Docker; publish nothing |
| `make frontend-test` | Run the frontend specs in Docker |
| `make build-frontend` | Build and publish the production frontend (Docker) |
| `make stop`, `make start`, `make restart` | Control the systemd service (uses sudo) |
| `make reload-drivers` | Load the kernel driver of the antennas again (service stopped) |

The configuration of `pytest`, `ruff` and `mypy` is in `pyproject.toml`:

- `ruff` uses a fixed list of rules, so that each version of ruff gives the same result. The list
  and the rules that are not used on purpose are in the comment of `[tool.ruff.lint]`.
- `mypy` does a check of the code in functions without annotations too (`check_untyped_defs`) for
  `wilab/`. It does not do this for the tests, where fake objects replace the real ones.

---

## Testing

| Folder | Content | Document |
|---|---|---|
| `tests/unit-tests/` | Unit and API tests. All host commands are mocked. Safe on any machine. | [unit-testing.md](unit-testing.md) |
| `tests/e2e-tests/` | Tests against the service on real antennas. | [e2e-testing.md](e2e-testing.md) |
| `tests/long-run/` | Stress tests of two hours against the service on real antennas. | [e2e-testing.md](e2e-testing.md#long-run-stress-tests) |

**WARNING:** The e2e tests and the long-run tests change a live system. They reserve antennas,
create access points and can disconnect USB devices. Run them only on an idle system.

Run one file or one test:

```bash
.venv/bin/pytest tests/unit-tests/test_api.py -v
.venv/bin/pytest tests/unit-tests/test_api.py::TestNetworkCreateEndpoint::test_start_network_invalid_reservation -v
```

---

## Code Structure

| Layer | Path | Function |
|---|---|---|
| Entry point | `main.py` | Logging setup, prechecks, configuration, `uvicorn` |
| Configuration | `wilab/config.py`, `wilab/config_validation.py` | Load and validate `config.yaml` |
| Models | `wilab/models.py` | Request and response schemas |
| API | `wilab/api/` | HTTP routes (`routes/`), token check (`auth.py`), errors (`errors.py`) |
| Managers | `wilab/wifi/`, `wilab/network/`, `wilab/reservation.py` | Access points, watchdog, DHCP, NAT, isolation, QoS, reservations |
| Host commands | `wilab/network/commands.py` | The only module that starts host commands |

The modules, threads and locks are in [architecture.md](architecture.md).

### Code Rules

- The layers are: API routes → managers → host commands. Do not use `subprocess` outside
  `wilab/network/commands.py`.
- Put type hints on each function. `make type-check` must be clean.
- Do not use `print`. Use `logging` and obey the [logging rules](#logging-rules).
- Make a clean change. Do not keep a compatibility alias for an old name.
- Give a clear error message and the correct HTTP status code.
- Add tests for each change.

### API Rules

The unit test
`tests/unit-tests/test_network_creation_recovery.py::test_api_viewers_share_recovery_guidance_and_examples`
reads the OpenAPI schema and makes sure that each operation obeys these rules:

1. Each operation needs the Bearer token (`Depends(require_token)` from `wilab/api/auth.py`).
2. Each operation has an explicit `operation_id`. The value is unique and does not contain
   `_api_v2_`.
3. Each operation has a `summary` that you write. The default title of FastAPI is not permitted.
4. Each status that the operation can answer is in `responses`, with a response schema.
5. Each error answer (status `400` or higher) uses the shared `ErrorResponse` schema. The body is
   `{"detail": {"code", "reason", "message"}}` (`wilab/api/errors.py`).
6. The status `422` is documented only on an operation that has a request body.
7. Each `ApiErrorCode` is in [error-codes.md](error-codes.md) and in the error table of the Swagger
   introduction (`API_DESCRIPTION` in `wilab/api/__init__.py`). `test_error_codes.py` does the
   check of `error-codes.md`.

`test_openapi_examples.py` makes sure that each `200` example agrees with its response model.

### How to Add an API Operation

1. Add the route to the module of its area in `wilab/api/routes/`. If you add a module, include
   its router in `wilab/api/routes/__init__.py`. Then the path is below `/api/v2`.
2. Add `Depends(require_token)` to the function.
3. Set `operation_id`, `summary`, `response_model` and `responses` in the route decorator.
4. Put the request and response models in `wilab/models.py` or in the route module.
5. For a domain error, use `domain_error()` from `wilab/api/errors.py`. For a new error code, add it
   to `ApiErrorCode`, to [error-codes.md](error-codes.md) and to the error table of
   `API_DESCRIPTION`.
6. Write the texts that Swagger shows (descriptions, summaries, examples, error messages) in
   ASD-STE100.
7. Add a section for the operation to [api-4.1.2.md](api/4.1.2/api-4.1.2.md): one row for each input and
   one row for each field of the successful answer. `test_api_md.py` checks it.
8. Add unit tests for each status that the operation can answer.
9. Tell the change in `changelog-api.md`, in the [folder of the current version](api/4.1.2/): what
   changes, the effect on an API client, and what to do. If the change touches the API client
   procedure, update [api-client-guide-4.1.2.md](api/4.1.2/api-client-guide-4.1.2.md). If the
   change corrects a defect of the released version, add one short line to the open version in
   `CHANGELOG.md`, without the API details.
10. Do the [checks before a commit](#before-a-commit).

---

## Setup State Contract (Phase 1)

The installer initializes a shared state file for all setup stages. A program can read the file.

### File Path

- Default: `/tmp/wilab-setup-state.env`
- Override: set `WILAB_SETUP_STATE_FILE` before you run `install.sh`

### Format

- Bash `KEY=VALUE` lines (a script can `source` the file)
- Each key must match `^[A-Z][A-Z0-9_]*$`
- The helpers escape each value for the shell before they write it

### Namespace Convention

- `SYSTEM_*`
- `DOCKER_*`
- `CONFIG_*`
- `TOOLS_*`
- `NETWORK_*`
- `INSTALL_*`
- `TEST_*`

### Available Helpers

[install/common.sh](../install/common.sh) defines these helpers:

- `state_init`
- `state_set KEY VALUE`
- `state_get KEY`
- `state_has KEY`

### Current Bootstrap Behavior

When the installer starts, [install.sh](../install.sh) initializes the state file and sets:

- `INSTALL_RUN_STARTED=1`
- `INSTALL_RUN_STARTED_AT=<UTC ISO timestamp>`

The setup stages below `install/` then write their own keys (for example `SYSTEM_ROOT_OK`,
`DOCKER_PRESENT`, `DOCKER_DAEMON_OK`).

---

## Debugging

### Logging rules

Only [wilab/log.py](../wilab/log.py) configures logging (`log.setup()`, which `main.py` calls). A
module only does `logger = logging.getLogger(__name__)`. An operator reads the health of the
service in the journal. Thus the levels obey three rules. `tests/unit-tests/test_logging_rules.py`
does a check of these rules:

1. **ERROR means that a person must act.** Use ERROR only for a final result that the service
   cannot repair: a bug (a `500`), a cleanup that failed after all its background retries, a
   start that the service cannot cancel. These are not an ERROR:
   - a failed attempt that the service tries again (a start attempt of an access point, a
     rollback or a cleanup that the background repeats): **WARNING**;
   - a check that answers "no", a `503` that tells the API client to repeat the request:
     **WARNING**;
   - an event that a user caused (a cancel, a release, `device_busy`): **INFO**.
2. **A message that repeats for the same cause is written one time each minute at most.** Use
   `log.every(logger, level, key, message, *args, interval=...)`. This function adds the number
   of messages that it did not write.
3. **Do not format the message yourself.** Write `logger.info("... %s", value)`, not an f-string
   (ruff rule `G004`; `make lint` does a check of it).

Each record has the antenna and the reservation of the current operation, when there is one
(`[ant=wlx... res=1a2b3c4d]`). The API middleware sets them for requests on
`/reservations/{id}`. The create thread and the watchdog bind their own values. To follow one
reservation, use `journalctl -u wi-lab | grep res=1a2b3c4d`. In a new background thread, call
`log.bind(antenna=...)` first, or put the work in
`with log.context(antenna=..., reservation=...)`.

At the level `INFO`, the journal does not show a `GET` request that has a successful answer. The
level `DEBUG` shows each request.

Below systemd, each line starts with its syslog priority. Thus `journalctl -p` works:

```bash
sudo journalctl -u wi-lab -p err --since today      # events that need a person
sudo journalctl -u wi-lab -p warning --since today  # also the failures that the service repaired
```

### Change the Log Level

Set `log_level` in `config.yaml` to `DEBUG`, `INFO`, `WARNING` or `ERROR`. Then restart the
service. The lines that the service writes before it loads the configuration always use `INFO`.

### Use the Python Debugger

The procedure is in [unit-testing.md](unit-testing.md#use-the-python-debugger).

### Read the Service Logs

```bash
# Follow the journal of the service
sudo journalctl -u wi-lab.service -f
```

The commands that filter by priority are in [Logging rules](#logging-rules).

More procedures are in [troubleshooting.md](troubleshooting.md).

---

## Documentation

- Write each document in ASD-STE100 Simplified Technical English. The rules and the fixed terms
  ("antenna", "access point", "reservation", "client", "API client") are in
  [CLAUDE.md](../CLAUDE.md). This applies to `docs/`, `README.md`, `CHANGELOG.md`, `TODOs/` and the
  texts that Swagger shows.
- A document must agree with the code. Change the document in the same commit as the code.
- Do not repeat content. Each fact has one home document, and the other documents link to it:

  | Content | Home |
  |---|---|
  | API client procedure and retry rules | [api-client-guide-4.1.2.md](api/4.1.2/api-client-guide-4.1.2.md) |
  | Error codes | [error-codes.md](error-codes.md) |
  | API reference | Swagger UI at `/docs`, generated from the code in `wilab/api/` |
  | Inputs and answer fields of each operation | [api-4.1.2.md](api/4.1.2/api-4.1.2.md) |
  | Changes of the API since the previous version | `changelog-api.md` in the folder of the version ([api/](api/)) |
  | What entered each release | [4.x/4.x-implemented.md](4.x/4.x-implemented.md) |

- `scripts/export_api_docs.py --out <directory>` builds the offline API documentation.

---

## Contributing Guidelines

### Before a Commit

Do these checks. All must be clean. No CI does them for you ([Make Targets](#make-targets)).

1. `make test-local-quick` (`make test-local` adds the coverage report).
2. `make lint` (`make lint-fix` corrects the style problems that it can).
3. `make type-check`.
4. Make sure that the change has tests.
5. Make sure that the documents agree with the change.
6. Add one short line to the open version of `CHANGELOG.md` for each fix of a defect that the
   last released version has. A defect made during development gets no line.

To change the version, use `scripts/update_version.sh`. The file `VERSION` is the only source of
the version. The script updates `VERSION`, `frontend/package.json` and the root package of
`frontend/package-lock.json`. It makes the folder of the API documents of the new version,
`docs/api/<new version>/`: a copy of the API reference and of the API client guide with the new
version in their names, and a `changelog-api.md` to fill during the development. The folder of
the previous version does not change. Then each reference names the new folder, except in
`CHANGELOG.md` and in `docs/<N>.x/`. Before it writes, the script examines that the two frontend
files have the current version and that the new folder does not exist. If not, it stops with an
error and changes nothing.

### Commit Messages

Use a type, an optional scope and a short description, as the history of the repository does:

```
fix(qos): realistic built-in profiles
docs(todo): one feature per file
test(api): add tests for the expiry of a reservation
```

### Pull Request Description

Include these items:

- The problem that the change solves.
- How the change solves it.
- The tests that you added.
- Each change that an API client can see.

---

## Additional Resources

- **FastAPI:** https://fastapi.tiangolo.com/
- **pytest:** https://docs.pytest.org/
- **Pydantic:** https://docs.pydantic.dev/
- **hostapd:** https://w1.fi/hostapd/
- **iw:** https://wireless.wiki.kernel.org/en/users/Documentation/iw
