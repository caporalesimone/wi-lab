# RV-17: A Second Run of the Installer Is an Upgrade

**Release:** 4.2.0  
**Type:** correction of a defect (found by the review of 2026-12-01; option A, decision of the user
2026-12-17)  
**Files:** [install/02-install-stages/01-venv.sh](../../../install/02-install-stages/01-venv.sh), [install/03-tests/01-service-start.sh](../../../install/03-tests/01-service-start.sh)

## What changed

Before, a user who ran `install.sh` after a `git pull` kept the old code:

- With an existing venv and the answer "n", a changed `requirements.lock` was not installed. A venv
  that a failed `pip` left broken also stayed.
- The test stage used `systemctl start`. A service that ran kept the old code, and the tests of the
  installer passed against it.

Now:

| Stage | Behavior |
|---|---|
| `01-venv.sh` | A venv without a working `pip` is made again. An existing venv always gets `pip install -r requirements.lock`, also after the answer "n". A failed install stops the installer. |
| `01-service-start.sh` | A service that runs is restarted. If access points run (a directory in `/run/wilab/hostapd`), the stage asks first. After "n", it tells that the service runs the old code and the next tests examine it. |

The upgrade procedure is in `README.md` ("Quick Start").

## Tests

`tests/unit-tests/test_installer_upgrade.py`, with fake `pip`, `python3` and `systemctl`: an existing
venv gets the packages; a broken venv is made again; a service that runs is restarted, with a
question only when access points run; a stopped service is started. Five of the six tests fail on
the code of 4.1.1. Not tested on a VM: the installer is not run on this host.
