# Feature: Usage Statistics of the Access Points (USAGE-1)

**Priority:** 5.0.0, with the refactor of the web UI (moved from the series 4 on 2026-12-16: only the web UI uses these statistics)  
**Status:** PROPOSED (2026-11-29). The combinations to measure are TBD.  
**Estimated Effort:** ~2 days (in memory), ~3 days (kept across restarts)  

## Description

Measure how long each antenna really transmits an access point, and with which settings.

`reserved_seconds` of `GET /antennas` (4.0.0) counts the time of the reservations. A user can
reserve an antenna and create no access point: the antenna is reserved, but not in use. This
feature counts the time of use: the time an access point runs on the antenna.

The goal is a clear view of the use of each antenna: how long on 2.4 GHz and on 5 GHz, how long in
Wi-Fi 4, 5 and 6, how long with WPA3, and the other combinations that the table below selects.

## What to Measure

| Value | Definition |
|---|---|
| Time of use | Seconds from the end of a start (`state: active`) to the stop of the access point. |
| Number of access points | Starts that completed. |
| Failed starts | Starts that ended in `start_failed` or quarantine, for each dimension that the request names. |

Open points (TBD):

- A repair of the watchdog (`restoring_ap`, `restoring_dhcp`): count it as time of use or not.
- The radar check on a DFS channel (`starting`, about 60 s): count it or not.

## Dimensions

Each value is counted for each antenna and for each dimension below. The selection is TBD.

| Dimension | Values | Source |
|---|---|---|
| Band | `2.4ghz`, `5ghz` | `radio.band` |
| Channel | 1 … 165 | `radio.channel` (after a radar event: the channel that the access point uses) |
| Channel width | 20, 40, 80 MHz | `radio.channel_width.reported` |
| Wi-Fi generation | 4, 5, 6 | `radio.wifi_generation` |
| Generation fallback | `true`, `false` | `radio.enable_generation_fallback` |
| 802.11n/ac features | `true`, `false` | `radio.enable_ht_vht_capab` |
| Encryption | `open`, `wpa1`, `wpa2`, `wpa3`, `wpa2-wpa3` | `wifi.security.encryption` |
| Hidden SSID | `true`, `false` | `wifi.hidden` |
| Internet | `true`, `false` (time with Internet on) | `internet.enabled` and `PUT .../internet` |
| Captive portal | `true`, `false` | `captive_portal.enabled` |
| QoS profile | profile `id`, or none | Only after "QoS ready for release" ([qos-release.md](qos-release.md)) |

Proposal for the combinations: store the time for each full settings key (band, width, generation,
encryption, and the other dimensions). Compute the total of one dimension, or of a pair of
dimensions, when the API is called. Thus the selection of the combinations to show can change
without a change of the data.

## Open Decisions

1. **Kept across restarts or not.** In memory, a restart of the service sets the values to zero,
   as for `reserved_seconds`. A usage statistic over the life of an antenna needs a file (for
   example `/var/lib/wilab/usage.json`), written at each stop and every few minutes. The antenna
   is identified by its USB serial number or MAC address, not by the interface name.
2. **The combinations to show** in the API and in the web UI.
3. **A reset** of the statistics (Maintenance operation, with `X-Confirm-Password`), or none.

## Implementation Tasks

- [ ] Count the time of use in the network manager: start at the end of the start, stop at the stop.
- [ ] Count for each full settings key, for each antenna.
- [ ] Use the monotonic clock, as `reserved_seconds` does.
- [ ] Keep the values across restarts, if decision 1 says so.
- [ ] An operation of the UI API (see below). No Swagger text, no change of the public API.
- [ ] Web UI: the time of use on each card; the detail in a dialog.
- [ ] Unit tests with a fake clock for each dimension; one e2e test.

## API Proposal

Only the web UI uses these statistics. Thus they are in the UI API of the series 5
([ui-api.md](ui-api.md)): a separate URL, no Swagger, no guarantee of stability. The public API
(`/api/v2`) does not change. The URL below is an example; `ui-api.md` gives the prefix.

- `GET <UI prefix>/antennas/{interface}/usage`: the detail of one antenna.
- The total of each antenna for the cards of the web UI: in the same answer, or in a list
  operation of the UI API. Decide it with the design of the web UI.

```json
{
  "interface": "wlx7419f8176286",
  "since": "2026-11-29T00:01:47Z",
  "reserved_seconds": 7200,
  "used_seconds": 5400,
  "access_points": 12,
  "failed_starts": 1,
  "by_band": {"2.4ghz": 1800, "5ghz": 3600},
  "by_wifi_generation": {"4": 600, "5": 1200, "6": 3600},
  "by_channel_width": {"20": 1800, "80": 3600},
  "by_encryption": {"wpa2": 3000, "wpa3": 2400},
  "by_band_and_wifi_generation": {"5ghz/6": 3600, "2.4ghz/4": 600, "5ghz/5": 1200}
}
```

## Related

- [metrics.md](../../observability/metrics.md): Prometheus metrics. The same counters can feed it.
- [reservation-report.md](../../observability/reservation-report.md): the report of one reservation.
  This feature is the total for each antenna.
