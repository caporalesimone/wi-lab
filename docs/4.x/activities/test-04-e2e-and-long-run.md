# TEST-04: The E2E Run and the Long Run on the Final Code of 4.1.0

**Release:** 4.1.0  
**Type:** test on the machine  
**Date:** 2026-12-02 (18:29 to 20:54 UTC)  

## What was tested

The full e2e suite and the long run, on the final code of 4.1.0 (commit `13f2c90`). The first
e2e run ([TEST-01](test-01-e2e-run.md)) used an older commit. After it, these changes entered:
FS-25, KEEPALIVE, the corrections of the review of 2026-12-01 and DFS-1.

The long run of 2026-12-01 failed one time in `test_chaos`. FS-25 corrects the cause.

The commands, in sequence:

```bash
WILAB_E2E_SLOW=1 WILAB_E2E_RESTART=1 make test-e2e
WILAB_LONG_RUN=1 .venv/bin/pytest tests/long-run -s
```

The USB tests (`WILAB_E2E_USB=1`) did not run: they need a person near the machine.

## Result of the e2e run

**76 passed, 6 skipped, 0 failed** in 23 min 25 s (18:29 to 18:53 UTC).

| Skipped test | Reason |
|---|---|
| 5 tests of `test_e2e_device_loss.py` | They disconnect a USB antenna (`WILAB_E2E_USB=1` not set). |
| `test_create_waits_for_a_held_xtables_lock` | The machine uses `iptables` with `nf_tables`, which has no xtables lock. |

## Result of the long run

**6 passed, 0 failed** in 2 h 1 min (18:53 to 20:54 UTC, `seed=1`). The results are in
`tests/long-run/results/20261202T*`.

| Test | Duration | Result |
|---|---|---|
| `test_sequential_churn` | 18.2 min | 81 access points, 0 failures. |
| `test_parallel_churn` | 24.1 min | 312 access points, 0 failures. |
| `test_chaos` | 18.1 min | 822 access points, 1669 faults, 0 failures. |
| `test_hold_while_the_other_antenna_churns` | 18.3 min | 67 checks of the held access point, 0 failures. |
| `test_burst_on_every_antenna_with_fault_injection` | 42.4 min | 967 access points, 12 kills of the chaos monkey, all recovered. |
| `test_no_growth_of_memory_descriptors_or_threads` | — | RSS 69 536 kB to 100 752 kB (limit +40 000 kB), threads 14 to 14, descriptors 14 to 15. |

## Journal

The journal of the two runs has no `ERROR` line and no `CRITICAL` line of Wi-Lab. The `WARNING`
lines with a traceback ("Startup rollback failed", "DHCP restart failed") come from the faults
that the tests make. Each case recovered, and the tests found no failure.

The e2e suite, the long run and their flags are in [e2e-testing.md](../../e2e-testing.md).
