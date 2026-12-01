# Testing: E2E Runs of 4.0.1 and 4.1.0

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour (full e2e run), plus 2 hours (long run)  

## Description

No e2e test ran on 4.0.1 and 4.1.0. The new test
`test_the_same_idempotency_key_never_reserves_two_antennas` never ran.

## Procedure

1. Get the confirmation of the user. The e2e tests reserve antennas and can disconnect USB devices.
2. Make sure that the system is idle: no API activity in the journal of the service.
3. Restart the service on the code to test.
4. Run the full e2e tests with `WILAB_E2E_SLOW=1` and `WILAB_E2E_RESTART=1`. Do not run the USB tests
   without a person near the machine.
5. Run the long run (`WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s`) before the release.
6. Examine the journal: no `ERROR` of Wi-Lab.

The watchdog budget (`watchdog:` in `config.yaml`) goes back to zero at each restart of the service.
The tests that use it skip when the budget is used.
