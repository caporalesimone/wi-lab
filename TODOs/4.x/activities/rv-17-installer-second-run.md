# Installer: A Second Run Is Not an Upgrade (RV-17)

**Priority:** 4.6.0  
**Status:** DECIDED by the user on 2026-12-17 (option A). Do it without other questions.  
**Estimated Effort:** ~2 hours  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `install/02-install-stages/01-venv.sh` (lines 7 to 40), `install/03-tests/01-service-start.sh` (line 18)

## What the review found

- `01-venv.sh`: if the venv exists and the user answers "n", a changed `requirements.lock` is not
  installed. A venv that a failed `pip` left broken also stays.
- `01-service-start.sh` uses `systemctl start`. If the service already runs, it keeps the old
  code, and the tests of the installer pass against the old code.

## Why it is important

A user who runs `install.sh` after a `git pull` thinks that the new version runs.

## Options

| Option | Change | Effect |
|---|---|---|
| A | In an existing venv, always run `pip install -r requirements.lock`. Use `systemctl restart` in the test stage (with a question if reservations exist). | The second run is an upgrade. |
| B | Write in the README that an upgrade needs "recreate the venv" and a manual restart. | No change of the code. |

## Recommendation

Option A.

## Decision of the user (2026-12-17)

Option A: a second run of the installer is an upgrade. In an existing venv always run
`pip install -r requirements.lock`; use `systemctl restart` in the test stage (with a question if
reservations exist).
