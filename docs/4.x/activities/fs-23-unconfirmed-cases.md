# FS-23: A Leftover Block Rule, and a Host Without IPv6

**Release:** 4.2.0  
**Type:** correction of two defects (probable cases of the review, confirmed in 4.2.0)  
**Files:** [wilab/network/nat.py](../../../wilab/network/nat.py), [wilab/network/host_guard.py](../../../wilab/network/host_guard.py)

The parts that needed no test on the machine are in
[fs-23a-precheck-and-tmp-cleanup.md](fs-23a-precheck-and-tmp-cleanup.md) (4.1.0).

## 1. A block rule of an earlier run (reproduced on the machine)

**Test of 2026-12-17 on antenna-1, with the code of 4.1.1.** A rule
`wilab-block-wlx7419f8176286` (as the cleanup at the start leaves it when `iptables` fails) was put
at the top of `FORWARD`. Then an access point with `internet.enabled: true` started on that
antenna. Result:

- The state was `active`, `internet.enabled: true`, `GET /status` showed `health: good`.
- The old rule stayed above the `wilab-forward-` rules: it refused each packet of the clients.
- The release of the access point kept the rule: `unblock_internet` stopped at once for a network
  without a tracked block.

**What changed.** `enable_nat` calls `unblock_internet(net_id, leftovers=True)`. It removes each
`FORWARD` rule with the block comment of its antenna, also when no block is tracked. The block
rules of the other antennas stay. The release of a network without a block still does not read
`FORWARD`.

## 2. A host without IPv6 (unit tests only)

With `ipv6.disable=1` the kernel has no IPv6, and `ip6tables` cannot work. The host guard
installed its IPv6 chain with each create, thus each create failed at the stage `host_guard`.

**What changed.** The host guard installs, checks and removes its IPv6 chain only when
`/proc/net/if_inet6` exists. Without IPv6 in the kernel, a client cannot reach the host over
IPv6. The journal tells it one time.

A test on the machine needs a restart of the host with `ipv6.disable=1`: not done.

## Where the facts are

- The effect on an API client: [changelog-api.md of 4.2.0, 3.7 and 3.8](../../api/4.2.0/changelog-api.md#37-fs-23-a-block-rule-of-an-earlier-run).
- The host guard: [networking.md, 5](../../networking.md#5-host-guard-rules-iptables-and-ip6tables).

## Tests

- `tests/unit-tests/test_nat.py`: a leftover block rule goes with the start of an access point with
  Internet; the block of another antenna stays.
- `tests/unit-tests/test_host_guard.py`: a kernel without IPv6 gets an IPv4 guard only.
