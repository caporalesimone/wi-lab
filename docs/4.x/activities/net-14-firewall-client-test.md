# NET-14: The Firewall Guarantees With a Real Client

**Release:** 4.2.0  
**Type:** test on the machine, and a check of the code  
**Date:** 2026-12-18 (the record); the tests are of 4.0.0 and of 2026-12-17  

## What was verified

Wi-Lab gives three firewall guarantees since 4.0.0. The unit tests examine the rules. NET-14
verifies that the guarantees operate on the machine.

| Guarantee | Verification | Result |
|---|---|---|
| **Cleanup at the start.** After an unclean stop, the start removes only the `wilab-` rules. It never flushes a chain of the host. | TEST-06, 2026-12-17: `kill -9` of the service with two active access points, then a start. See [test-06-full-campaign-4-2-0.md](test-06-full-campaign-4-2-0.md). | Passed. |
| **NAT only from the subnet of the access point.** | The unit tests and the e2e test `test_e2e_firewall.py`. | Passed. |
| **Internet off stops the open connections.** | The user, with 4.0.0 and with a later version: a phone connected to an access point, with a speed test that runs. Internet off stopped the speed test immediately. | Passed. |

## The code after 4.0.0

The test with the phone used 4.0.0. A comparison of the code from 4.0.0 to 4.2.0 shows that the
part under the test did not change:

- The rules that `block_internet` adds (`REJECT --reject-with tcp-reset` at the top of `FORWARD`)
  are the same.
- Internet on removes the block with the same procedure.
- The only change is FS-23: an access point with Internet removes a leftover block rule at the
  start. It adds a cleanup, and it has a unit test. See
  [fs-23-unconfirmed-cases.md](fs-23-unconfirmed-cases.md).

## What was not verified

- An `ssh` session that stays open during Internet off. The speed test uses open TCP connections:
  the same rule stops them.
- A host with Docker or `ufw`. The deployment uses a clean machine without these programs.
