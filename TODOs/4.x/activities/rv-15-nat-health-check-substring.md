# Status: The NAT Health Check Compares a Part of the Name (RV-15)

**Priority:** 4.1.2 (moved from 4.4.0 on 2026-12-16: no change of the API contract)  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `wilab/health.py` (line 85)

## What the review found

The check is `f"wilab-nat-{device}" not in nat`, where `nat` is the text of the rules. The name
`wilab-nat-wlan1` is a part of `wilab-nat-wlan10`. If the rule of `wlan1` is missing and `wlan10`
has one, the check finds nothing.

The USB antennas have the names `wlx<mac>` (the same length), thus they are not affected. An
internal antenna with a short name can be.

## Why it is important

`GET /status` can show `good` while one access point has no NAT rule.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Compare the full comment of each rule (the rules of `iptables -t nat -S POSTROUTING`). | The check is exact. `/status` changes only where it was wrong. |
| B | Keep the code. | No change. |

## Recommendation

Option A. It is a small correction; it is here because it changes what `/status` can show.
