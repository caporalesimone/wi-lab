# Reliability: Probable Cases, Not Confirmed (FS-23)

**Priority:** 4.5.0  
**Status:** HYPOTHESIS (reproduce each case first)  
**Estimated Effort:** ~half a day  

**Confidence:** Hypothesis. Reproduce each case before you change the code.

The parts that need no test on the machine are in [FS-23a](../../../docs/4.x/activities/fs-23a-precheck-and-tmp-cleanup.md)
(4.1.0).

- **Block rules after a failed cleanup at the start** (`nat.py`: `remove_stale_rules` only writes a
  warning). A `wilab-block-<if>` rule that stays blocks a new access point with Internet on, because
  `unblock_internet` stops immediately for an access point that it does not track.
  **Reproduced and corrected in 4.2.0 (2026-12-17):** `enable_nat` removes the leftover block rules
  of its antenna (`unblock_internet(leftovers=True)`).
- **Host with IPv6 disabled** (`host_guard.py`, `precheck.py`). The guard uses `ip6tables`, and the
  precheck only examines that the command exists. With `ipv6.disable=1`, each create can fail at the
  stage `host_guard`.
