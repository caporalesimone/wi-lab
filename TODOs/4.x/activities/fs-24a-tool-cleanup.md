# Tools: Small Corrections of the Tools and the Tests (FS-24a)

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour  

**Confidence:** Confirmed (examined in the code on 2026-12-01)

This activity has the parts of [FS-24](fs-24-outdated-tools.md) that need no decision of the user.

| # | Problem | Correction |
|---|---|---|
| 1 | `make lint-fix` examines only `wilab/` and `tests/`. `make lint` also examines `main.py` and `scripts/`. | `make lint-fix` examines the same paths as `make lint`. |
| 2 | `scripts/update_version.sh` does not update `frontend/package-lock.json` (corrected by hand in 4.0.1 and 4.1.0). | The script updates the version of the root package in `frontend/package-lock.json`. |
| 3 | `scripts/update_version.sh` writes "Aligned versions" also when `sed` found nothing. | The script stops with an error if a file does not have the new version. |
| 4 | `pyproject.toml` declares the markers `unit`, `integration`, `api`. No test uses them. | Remove the three markers. Keep `slow`: tests use it. |
| 5 | `Server.iw_txpower_dbm` in `tests/e2e-tests/wilab_e2e.py` is not used. | Remove it. |
| 6 | The docstring of `tests/e2e-tests/conftest.py` does not mention `WILAB_E2E_RESTART`. | Add it to the list of the environment variables. |
