# RV-15: The NAT Check of `GET /status` Compares the Full Comment of Each Rule

**Release:** 4.2.0  
**Type:** correction of a defect (found by the review of 2026-12-01)  

## What changed

Option A of the review. `_nat_check` (`wilab/health.py`) splits each line of `iptables -t nat -S`
with `shlex`, reads the `--comment` values (`wilab/network/rules.py`, `comments`) and looks for the
exact comment `wilab-nat-<interface>`. A line that `shlex` cannot split gives an error in
`checks.iptables_nat.errors`.

The API contract does not change.

## Why

The check was `f"wilab-nat-{device}" not in nat`, where `nat` is the text of the rules. The name
`wilab-nat-wlan1` is a part of `wilab-nat-wlan10`. If the rule of `wlan1` was missing and `wlan10`
had one, the check found nothing, and `GET /status` could show `good`. The USB antennas (`wlx<mac>`)
have names of the same length, thus only an internal antenna with a short name was affected.

## Tests

`test_the_nat_rule_of_a_longer_name_does_not_count` in `tests/unit-tests/test_status_checks.py`. It
fails on the code of 4.1.1.

## Where the details are

- The effect on an API client: [changelog-api.md of 4.2.0, 3.4](../../api/4.2.0/changelog-api.md#34-rv-15-the-nat-check-of-get-status).
- The fields of the check: [API reference, `get_status`](../../api/4.2.0/api-4.2.0.md#get_status).
