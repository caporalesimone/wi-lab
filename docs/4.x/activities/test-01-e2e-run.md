# TEST-01: The Full E2E Run of 4.1.0

**Release:** 4.1.0  
**Type:** test on the machine  
**Date:** 2026-12-01 (19:09 to 19:33 UTC)  

## What was tested

The full e2e suite on the service of 4.1.0, after the restart on the code of commit `1ebb85c`.
The corrections FS-25 and KEEPALIVE entered after this run. The run does not include them. The command:

```bash
WILAB_E2E_SLOW=1 WILAB_E2E_RESTART=1 make test-e2e
```

No e2e test ran on 4.0.1. Thus this run also covers the content of 4.0.1, for example
`test_the_same_idempotency_key_never_reserves_two_antennas`.

The USB tests (`WILAB_E2E_USB=1`) did not run: they need a person near the machine.

## Result

**76 passed, 6 skipped, 0 failed** in 23 min 43 s.

| Skipped test | Reason |
|---|---|
| 5 tests of `test_e2e_device_loss.py` | They disconnect a USB antenna (`WILAB_E2E_USB=1` not set). |
| `test_create_waits_for_a_held_xtables_lock` | The machine uses `iptables` with `nf_tables`, which has no xtables lock. |

The journal of the run has no `ERROR` of Wi-Lab. The `ERROR` lines of dnsmasq ("failed to bind
DHCP server socket") and the core dump of hostapd come from the faults that the tests make
(`hold_dhcp_port`, `SIGSEGV`).

The e2e suite and its flags are in [e2e-testing.md](../../e2e-testing.md).
