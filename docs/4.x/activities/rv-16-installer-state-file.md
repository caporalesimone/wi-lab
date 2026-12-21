# RV-16: The Installer Has No State File

**Release:** 4.2.0  
**Type:** cleanup (found by the review of 2026-12-01; option B, decision of the user 2026-12-17)  
**Files:** [install/common.sh](../../../install/common.sh), [install.sh](../../../install.sh), the stages in [install/](../../../install/)

## What changed

The installer wrote `/tmp/wilab-setup-state.env` as root, with a fixed name in `/tmp` (the pattern
that `wilab/paths.py` refuses for the runtime files). Nothing read the file, and `state_get` and
`state_has` had no caller.

Option B: the state mechanism is removed. `state_init`, `state_set`, `state_get`, `state_has`,
`state_validate_key`, the variable `WILAB_SETUP_STATE_FILE`, each `state_set` of the stages, and
the chapter "Setup State Contract" of `docs/readme-dev.md`.

## Why

Wi-Lab installs on a clean machine without other tools: no program read the file. A root write to
a fixed name in `/tmp` for a file that nobody uses is only a risk.

## Tests

- `tests/unit-tests/test_installer_config_check.py`: no installer file names the state helpers or the
  file.
- `bash -n` on each installer file. The installer tests that run single stages
  (`test_installer_*.py`) pass without the state file.
