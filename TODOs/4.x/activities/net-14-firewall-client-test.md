# Testing: Firewall Guarantees With a Real Client (NET-14)

**Priority:** 4.7.0  
**Status:** Step 5 done on 2026-12-17 (`docs/4.x/activities/test-06-full-campaign-4-2-0.md`); steps 1 to 4 need a real client.  
**Estimated Effort:** ~2 hours on the machine  

**Severity:** Medium · **Confidence:** Confirmed (code and unit tests) · **Files:**
[wilab/network/nat.py](../../../wilab/network/nat.py), [wilab/network/captive.py](../../../wilab/network/captive.py),
[wilab/network/host_guard.py](../../../wilab/network/host_guard.py), [wilab/network/rules.py](../../../wilab/network/rules.py),
[wilab/api/context.py](../../../wilab/api/context.py) (`start`)

The code gives three guarantees since 4.0.0, and the unit tests examine the rules. No test saw them
work with a Wi-Fi client.

| Guarantee | How the code does it | Tests today | What is missing |
|---|---|---|---|
| **Cleanup at the start.** An unclean stop does not keep Wi-Lab rules that change the network of the host. | `AppContext.start`: `remove_stale_rules` (FORWARD and POSTROUTING, only rules with a `wilab-` comment), `remove_stale_captive_rules`, `remove_stale_guards` (also IPv6), then `cleanup_runtime`. Never a flush of a chain of the host. | `test_nat.py`, `test_captive.py`, `test_host_guard.py`; e2e `test_e2e_unclean_restart.py` (`kill -9` of the service: addresses, shaping, runtime files). | The e2e test does not examine the iptables rules after the unclean restart. |
| **NAT only from the subnet of the access point.** A client does not go out with the address of the host through a different interface, and a Docker rule does not hide the Wi-Lab rule. | `MASQUERADE` with `-s <subnet> -o <upstream>`; FORWARD out `-i <radio> -o <upstream>`, and in `RELATED,ESTABLISHED` to the radio. | `test_nat.py::test_nat_rules_use_only_the_selected_network_subnet`; e2e `test_e2e_firewall.py::test_success_means_the_firewall_is_in_place`. | Nothing. |
| **Internet off stops the open connections.** A download that runs stops, not only the new connections. | `block_internet` inserts at the top of FORWARD: `REJECT --reject-with tcp-reset` for TCP from the radio, `REJECT` for the rest, `DROP` to the radio. These rules are before the `ESTABLISHED` rules of Wi-Lab. | `test_nat.py` (sequence and content of the rules); e2e `test_e2e_network_check.py::test_disabled_internet_stays_disabled`. | **The test with a client:** no test opens a connection and sees it stop. |

**How to test it** (on the machine, with a phone or a laptop, after the confirmation of the user):

1. Start an access point with Internet on.
2. On the client, start a long download (`curl -o /dev/null https://.../large-file`) and an `ssh`
   session to an external host.
3. Send `PUT .../internet` with `{"enabled": false}`. In 1 s, the download must stop with
   "connection reset", and the `ssh` session must close. `curl https://example.com` must fail.
4. Send `PUT .../internet` with `{"enabled": true}`. New connections must work.
5. With the access point active, send `systemctl kill --signal=SIGKILL wi-lab`. After the restart,
   `iptables -S FORWARD`, `iptables -t nat -S POSTROUTING` and `ip6tables -S INPUT` must have no
   `wilab-` rules of access points that do not exist.

**How to correct it.** Nothing, if the test passes. If a client stays connected after Internet off,
look for a different `ACCEPT ... ESTABLISHED` rule at the top of FORWARD from a different program
(Docker, ufw). Document the case in `docs/troubleshooting.md`.
