# Tools: Tools and Tests That Are Not Up to Date (FS-24)

**Priority:** 4.3.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 day  

**Confidence:** Confirmed

- `diagnostics/diagnose-ap.py` reads `networks[].net_id` from `config.yaml`, which now has
  `antennas:`. It fails. Write it again, or remove it.
- `diagnostics/troubleshooting/issue_txpower_diagnosis.sh` has a fixed interface
  (`wlx782051245264`). On the MT7921U it shows a wrong `iw` value (always 3 dBm).
- `tests/e2e-tests/wilab_e2e.py`: `WATCHDOG_BUDGET = 3` is fixed, but the limit comes from
  `watchdog:` in `config.yaml` (5 on this machine). The logic that skips the tests when the budget
  is used is wrong. `Server.iw_txpower_dbm` and `pending()` are not used. The docstring of
  `conftest.py` does not mention `WILAB_E2E_RESTART`.
- `pyproject.toml` declares the markers `unit`, `integration`, `api`. No test uses them.
- `make lint-fix` examines only `wilab/` and `tests/`. `make lint` also examines `main.py` and
  `scripts/`.
- `scripts/update_version.sh` does not update `frontend/package-lock.json` (corrected by hand in
  4.0.1 and 4.1.0). It writes "Aligned versions" also when `sed` found nothing.
- `precheck.py` says that `wilab-protect-existing` stays "while the service runs", but
  `remove_stale_rules` removes it at each start.
