# Feature: Known Issues of Each Driver (KNOWN-ISSUES)

**Priority:** 4.3.0  
**Status:** PROPOSED (2026-12-15). It changes the API contract (a new field): agree it with the
owner before the implementation.  
**Estimated Effort:** ~1 day  

## Context

Source: the investigation of 2026-12-15 of a download stall of the Mercury Gen3 client, on the
BrosTrend antenna (MediaTek MT7921U, driver `mt7921u`). The test material is on the test host in
`/home/asimov/reports/` (not in the repository). Its `README.md` gives the evidence and the times.

Short result of the investigation:

- In 802.11n (`wifi_generation` 4), each ADDBA Request of the `mt7921u` antenna announces the
  Starting Sequence Number (SSN) 0, not the real next sequence number (1031 of 1031 frames).
- The Mercury client tears down the Block Ack session of the access point every 0.25–0.35 s
  (DELBA, reason 1). The access point opens it again each time.
- The first new session that starts when the real sequence number is 2048 or more puts all the
  next frames in the "old" half of the sequence space. The client discards them, but it still
  acknowledges them. The downlink of the client stops until it disconnects (about 80–100 s).
- 802.11g (no 802.11n) works: 1 GB without a stall. The workaround is
  [wifi-generation-3.md](wifi-generation-3.md) (GEN-3, same release).
- The detection took half a day. The signal was visible in mac80211 `debugfs` from the start, but
  Wi-Lab does not show it. The statistics part is in
  [client-statistics.md](../../5.x/activities/client-statistics.md) (CLIENT-STATS, 5.3.0). The capture part is in
  [monitor-capture.md](../../5.x/activities/monitor-capture.md) (MONITOR, 5.3.0).
- [traffic-1-antenna-mac-and-traffic.md](traffic-1-antenna-mac-and-traffic.md) (TRAFFIC-1, same release)
  has the same symptom as its cause: a repeated download of 1 GB fails after some time. This
  investigation gives the probable cause on the `mt7921u` antenna.

## Problem

Wi-Lab knows the kernel driver of each antenna (`device.driver` of `GET /antennas/{interface}`),
but it does not know the defects of the drivers. An API client can make an 802.11n access point
on the `mt7921u` antenna and test a client with it. If the client stalls, the test team opens a
defect against the client, but the access point is one of the two causes. On 2026-12-15 this cost
half a day of analysis.

A second defect of the same driver makes the client statistics wrong: `iw station dump` on
`mt7921u` always shows `tx retries: 0` and `tx failed: 0`, also when the transmission fails.
A value of 0 is then false information, not "no retries".

## Proposal

1. A table of known issues in the code, keyed by the kernel driver name. Each entry has:
   - `id`: a stable name, for example `addba_ssn_zero`;
   - `summary`: one sentence, for display;
   - `applies_to`: the settings where the issue occurs (for `addba_ssn_zero`: `wifi_generation`
     4, 5 or 6, because Block Ack sessions exist only with 802.11n or newer);
   - `workaround`: what the API client can do (for `addba_ssn_zero`: use `wifi_generation` 3
     (GEN-3), or another antenna);
   - `verified_with`: the kernel and firmware versions of the observation, because a new
     firmware can correct the defect.
2. The first two entries:

   | Driver | `id` | Summary | Applies to | Workaround |
   |---|---|---|---|---|
   | `mt7921u` | `addba_ssn_zero` | Each ADDBA Request announces SSN 0. A client that sends DELBA frames often can stop receiving data after about 2048 frames. | `wifi_generation` 4, 5, 6 | `wifi_generation` 3, or an antenna with another driver |
   | `mt7921u` | `tx_failures_not_reported` | The driver reports 0 for `tx retries` and `tx failed`. | always | none; CLIENT-STATS shows `null` for these values |

   `verified_with` for both: kernel `7.0.0-48-generic`, firmware WM `20260224110949`.
3. `GET /antennas/{interface}` shows the list in `device.known_issues`, next to
   `device.driver`.
4. The server writes one log line at the start of an access point when a known issue applies to
   its settings (level `WARNING`, with the `id`).
5. `docs/known-issues.md` is the home document of each issue: symptom, cause, evidence, workaround,
   versions. The Swagger description of `device.known_issues` links it.

## Implementation Tasks

- [ ] Table of known issues in `wilab/wifi/known_issues.py` (data class, keyed by driver name),
      with a function that returns the issues that apply to a driver and to the settings of an
      access point.
- [ ] `device.known_issues` in the answer of `get_antenna` (array of objects; empty array when
      there is no known issue; `null` when `device.driver` is `null`).
- [ ] `WARNING` log line at the start of an access point when an issue applies.
- [ ] `docs/known-issues.md`, with the evidence of 2026-12-15 written as facts.
- [ ] `docs/api-<version>.md`: the new fields of `get_antenna` (type, values, meaning).
- [ ] Swagger example of `get_antenna` with every field, including `device.known_issues`.

## API Proposal

`GET /api/v2/antennas/wlx7419f817642e`, answer `200` (only the `device` object is shown; the other
fields do not change):

```json
{
  "device": {
    "bus": "usb",
    "address": "3-4",
    "driver": "mt7921u",
    "known_issues": [
      {
        "id": "addba_ssn_zero",
        "summary": "Each ADDBA Request announces SSN 0. A client that sends DELBA frames often can stop receiving data after about 2048 frames.",
        "applies_to": {"wifi_generations": [4, 5, 6]},
        "workaround": "Use wifi_generation 3, or an antenna with another driver.",
        "verified_with": "kernel 7.0.0-48-generic, firmware WM 20260224110949",
        "doc": "docs/known-issues.md#addba_ssn_zero"
      },
      {
        "id": "tx_failures_not_reported",
        "summary": "The driver reports 0 for tx retries and tx failed.",
        "applies_to": {"wifi_generations": [3, 4, 5, 6]},
        "workaround": null,
        "verified_with": "kernel 7.0.0-48-generic, firmware WM 20260224110949",
        "doc": "docs/known-issues.md#tx_failures_not_reported"
      }
    ]
  }
}
```

## Testing

- [ ] Unit: the function returns `addba_ssn_zero` for `mt7921u` with `wifi_generation` 4 and not
      with `wifi_generation` 3; an unknown driver gives an empty list.
- [ ] API: `device.known_issues` is in the schema; `test_api_md.py` and
      `test_swagger_examples_complete.py` stay clean.

## Open Decisions

- Show the issues that apply to the current settings also in `GET /access-point/{reservation_id}`
  (for test reports)? This is data that `get_antenna` already gives in part: it needs an explicit
  confirmation (rule "data that is already in another API").
- Table in the code (proposed: the issues are facts about drivers, the same for each installation)
  or in `config.yaml` (an installation can add its own)?

## Success Criteria

- An API client sees, before it makes the access point, that the `mt7921u` antenna has
  `addba_ssn_zero` in 802.11n.
- The log of each access point start on `mt7921u` in 802.11n has the warning.

## Not Proposed

- A flag to stop A-MPDU or Block Ack: `hostapd` and mac80211 have no option for it, and the
  `mt7921u` driver needs a change in the kernel. GEN-3 is the practical workaround.
