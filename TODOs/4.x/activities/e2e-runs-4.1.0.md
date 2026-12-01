# Testing: The Long Run of 4.1.0

**Priority:** 4.1.0  
**Status:** FAILED ONE TIME (2026-12-01); FS-25 is corrected (`docs/4.x/activities/fs-25-route-check-timeout.md`); run it again  
**Estimated Effort:** 2 hours  

## Description

The full e2e run of 4.1.0 is done: see `docs/4.x/activities/test-01-e2e-run.md`. The long run must
pass before the release.

## Run of 2026-12-01 (19:35 to 21:37 UTC)

**5 passed, 1 failed** in 2 h 1 min (`seed=1`). Results in `tests/long-run/results/20261201T*`.

| Test | Duration | Result |
|---|---|---|
| `test_sequential_churn` | 18.1 min | Passed: 79 access points, 0 failures. |
| `test_parallel_churn` | 24.4 min | Passed: 317 access points, 0 failures. |
| `test_chaos` | 18.1 min | **Failed:** 796 access points, 1597 faults, 2 failures. See FS-25 in `docs/4.x/activities/`. |
| `test_hold_while_the_other_antenna_churns` | 18.2 min | Passed: 66 checks of the held access point, 0 failures. |
| `test_burst_on_every_antenna_with_fault_injection` | 42.6 min | Passed: 949 access points, 12 kills of the chaos monkey, all recovered. |
| `test_no_growth_of_memory_descriptors_or_threads` | — | Passed: RSS 69 536 kB to 99 932 kB (limit +40 000 kB), threads 14 to 14, descriptors 14 to 14. |

The journal of the run has no `ERROR` of Wi-Lab.

## Also run the e2e suite again

The e2e run of 2026-12-01 used the commit `1ebb85c`. After it, FS-25, KEEPALIVE and the
corrections of the review of 2026-12-01 changed the backend (the start job, the watchdog, the
hostapd stop log, the installer). Run `WILAB_E2E_SLOW=1 WILAB_E2E_RESTART=1 make test-e2e` again
on the final code, before the long run.

## Procedure

1. Get the confirmation of the user. Make sure that the system is idle.
2. Run the long run (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`).
3. Examine the journal: no `ERROR` of Wi-Lab.
