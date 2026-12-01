# Testing: The Long Run of 4.1.0

**Priority:** 4.1.0  
**Status:** RUNNING (2026-12-01)  
**Estimated Effort:** 2 hours  

## Description

The full e2e run of 4.1.0 is done: see `docs/4.x/activities/test-01-e2e-run.md`. The long run must
run before the release.

## Procedure

1. Get the confirmation of the user. Make sure that the system is idle.
2. Run the long run (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`).
3. Examine the journal: no `ERROR` of Wi-Lab.
