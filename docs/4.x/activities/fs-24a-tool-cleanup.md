# FS-24a: Small Corrections of the Tools and the Tests

**Release:** 4.1.0  
**Type:** maintenance (tools and tests)  

## What changed

| # | Before | Now |
|---|---|---|
| 1 | `make lint-fix` examined only `wilab/` and `tests/`. | `make lint-fix` examines the same paths as `make lint`: also `main.py` and `scripts/`. |
| 2 | `scripts/update_version.sh` did not update `frontend/package-lock.json`. | The script updates the root package of `frontend/package-lock.json`. The versions of the dependencies do not change. |
| 3 | The script wrote "Aligned versions" also when `sed` found nothing. | Before it writes, the script examines that `frontend/package.json` and `frontend/package-lock.json` have the current version. If not, it stops with an error and changes nothing. After the update it examines the new version. |
| 4 | `pyproject.toml` declared the markers `unit`, `integration` and `api`. No test used them. | The three markers are removed. |
| 5 | `Server.iw_txpower_dbm` in `tests/e2e-tests/wilab_e2e.py` was not used. | It is removed. |
| 6 | The docstring of `tests/e2e-tests/conftest.py` did not show `WILAB_E2E_RESTART`. | The docstring shows it. |

`test_update_version.py` checks the items 1, 2 and 3. The procedure to change the version is in
[readme-dev.md](../../readme-dev.md).

## Why

The version of `frontend/package-lock.json` was corrected by hand in 4.0.1 and 4.1.0. A script
that writes "Aligned versions" when a file is not aligned hides the error.
