# TEST-05: The e2e Run of 4.2.0

**Release:** 4.2.0  
**Type:** test on the machine  

## What was done

`WILAB_E2E_EXCLUDE=wls16 make test-e2e` on the code of 4.2.0 (2026-12-16), after a restart of the
service. Two USB antennas (`wlx7419f8176286`, `wlx7419f817651c`, driver `mt7921u`). The internal
antenna `wls16` was excluded: it does not show the defects of the USB antennas.

| Result | Count |
|---|---|
| Passed | 71 |
| Skipped | 10 (USB disconnection, `SLOW`, `RESTART`, no xtables lock with nf_tables) |
| Failed | 1 |

The failed test was `test_lost_gateway_and_nat_rule_are_repaired_in_place`. The server repaired
the gateway address and the NAT rule (the journal shows "lost gateway address, NAT POSTROUTING
rule; repaired in place"). The test examined the rule as soon as the address was back, approximately
0.3 s before the server added the rule. The test now waits for the two. The three tests of
`test_e2e_network_check.py` then passed.

## Not done

- The tests with a USB disconnection (`WILAB_E2E_USB`), the long tests (`WILAB_E2E_SLOW`) and the
  tests that kill the service (`WILAB_E2E_RESTART`).
- The long run (`tests/long-run`).
- A test on the machine of the rare cases of RV-01, RV-07 and RV-08: they need a hostapd stuck in
  the kernel or a precise timing. The unit tests cover them.
