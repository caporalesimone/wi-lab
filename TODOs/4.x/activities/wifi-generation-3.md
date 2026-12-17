# Feature: 802.11a/g Access Point without 802.11n (GEN-3)

**Priority:** 4.4.0  
**Status:** PROPOSED (2026-12-15). It changes the API contract (a new value): agree it with the
owner before the implementation.  
**Estimated Effort:** ~4 hours  

## Context

Source: the investigation of 2026-12-15 of a download stall of the Mercury Gen3 client on the
`mt7921u` antenna. The cause is in [driver-known-issues.md](driver-known-issues.md)
(KNOWN-ISSUES, same release). The test material is on the test host in `/home/asimov/reports/`
(not in the repository).

This activity has the part "802.11a/g without 802.11n" of the TODO
[legacy-rates.md](../../access-point/radio/legacy-rates.md). The custom rate sets stay in that
TODO.

## Problem

The access point without 802.11n was the workaround of 2026-12-15 (test "variant A": 802.11g with
WMM, 1 GB without a stall). Wi-Lab cannot make it with a modern encryption:

- `wifi_generation` accepts only 4, 5, 6 (`wilab/models.py`).
- `mode_lines()` in `wilab/wifi/hostapd.py` writes `ieee80211n=0` only with `wpa1` (TKIP). A
  client that does not accept TKIP (most modern clients) cannot connect.

The test team had to use a manual `hostapd` outside Wi-Lab, with the risks of a manual
configuration (firewall rules, DHCP, cleanup).

## Proposal

- `radio.wifi_generation: 3` = 802.11a (5 GHz) or 802.11g (2.4 GHz), without 802.11n.
- hostapd lines for 3: `ieee80211n=0`, no `ht_capab`, no `ieee80211ac`, no `ieee80211ax`.
  `wmm_enabled=1` stays (as today for each access point): variant A shows that WMM without
  802.11n works.
- Rules:
  - `channel_width` must be 20, else `422` with the field path `radio.channel_width`.
  - Each encryption of `encryptions` is permitted (`open`, `wpa2`, `wpa3`, `wpa2-wpa3`, `wpa1`).
  - `enable_generation_fallback`: no effect with 3 (there is no older generation to refuse).
  - `enable_ht_vht_capab`: no effect with 3.
- `GET /antennas/{interface}/capabilities`: `3` in `bands.*.wifi_generations[]`, with
  `channel_widths: [20]`, for each antenna (each antenna can do 802.11a/g).
- `wpa1` keeps its own rule (`wifi_generation` 4 at 20 MHz, as today).

## Implementation Tasks

- [ ] `wilab/models.py`: `Literal[3, 4, 5, 6]` in the three places of `wifi_generation`; the
      validation of `channel_width`; the description of the values.
- [ ] `wilab/wifi/hostapd.py`, `mode_lines()`: the case 3 (`["ieee80211n=0"]`), with its
      docstring.
- [ ] `wilab/wifi/channels.py`, `wifi_generations()`: add 3 for each band.
- [ ] `docs/api-<version>.md`: values and rules of `radio.wifi_generation`, and the capabilities.
- [ ] `docs/api-client-guide-<version>.md`: when to use 3 (a client that fails with
      aggregation; a link to `docs/known-issues.md`).
- [ ] Swagger: description and example of `wifi_generation`.

## API Proposal

`POST /api/v2/access-point/{reservation_id}`, the `radio` object (the other sections do not
change):

```json
{
  "radio": {
    "band": "2.4ghz",
    "channel": 6,
    "channel_width": 20,
    "wifi_generation": 3,
    "enable_generation_fallback": true,
    "enable_ht_vht_capab": true,
    "tx_power_level": 4
  }
}
```

`GET /api/v2/access-point/{reservation_id}`: `radio.wifi_generation` is `3`.

## Testing

- [ ] Unit: `mode_lines()` with 3 gives `ieee80211n=0` and no HT, VHT or HE line, on both bands
      and with each encryption.
- [ ] Validation: `wifi_generation` 3 with `channel_width` 40 gives `422` with the field path.
- [ ] Capabilities: 3 is in each band, with width 20 only.
- [ ] Real radio (ask first, E2E rule): the beacon has no HT information element; a client
      connects with WPA2; `iw station dump` shows a legacy rate (54 Mbit/s maximum).

## Open Decisions

- `enable_generation_fallback` with 3: accept both values, or accept only `true`.
- `wpa1` with 3: accept it too, because it is the same radio mode.

## Success Criteria

- The test of variant A (802.11g, WMM, WPA2) can be done with the API only.
