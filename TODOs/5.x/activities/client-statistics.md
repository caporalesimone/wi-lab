# Feature: Client Details and Statistics (CLIENT-STATS)

**Priority:** 5.3.0 (in the series 4 from 2026-12-15 to 2026-12-19; back in the series 5 by decision of the user, 2026-12-19). Part 3 (web UI): 5.0.0  
**Status:** PROPOSED. The new operation `GET /access-point/{reservation_id}/clients/{mac}` is accepted (user, 2026-12-16). The new fields of `clients[]` in `GET /access-point/{reservation_id}` change an operation that exists: the series 5 permits it, but agree it with the user first.  
**Estimated Effort:** ~1 day (Parts 1–3), ~1 day (Part 4, Block Ack)  

## Description

Show for every client of a network how it is connected and how it is doing:
negotiated generation (HT/VHT/HE), PHY rate in both directions, signal, retries,
traffic, connected time, hostname and vendor. Today the client list has MAC, IP
and the captive portal state.

## Context

On 2026-11-27 finding out why a phone connected as Wi-Fi 5 instead of Wi-Fi 6 took
`hostapd_cli all_sta`, `iw station dump` and a manual beacon scan. All of it is the
data this feature puts in the API.

## Part 1: Data

### Implementation Tasks
- [ ] Per station from `hostapd_cli all_sta` (flags `[HT][VHT][HE]`, capabilities) and `iw dev <if> station dump` (signal, rates, retries, bytes, connected time)
- [ ] Hostname from the DHCP leases; vendor from the MAC prefix (OUI), with a note for randomized MACs
- [ ] Derived: generation, signal quality (excellent/good/fair/poor), throughput from byte deltas
- [ ] One sampling loop per network (e.g. every 5 s), reused by every reader, no command per request

## Part 2: API

### Implementation Tasks
- [ ] Extend `clients` of `GET /access-point/{reservation_id}` with the cheap fields
- [ ] Detailed counters in `GET /access-point/{reservation_id}/clients/{mac}`
- [ ] Fields missing for a driver are null, never invented (e.g. the MT7921U TX power is not a measurement)
- [ ] With the known issue `tx_failures_not_reported` ([driver-known-issues.md](../../4.x/activities/driver-known-issues.md)),
      `tx.retries` and `tx.failed` are `null` for the `mt7921u` antenna, not 0

## Part 3: Frontend

Moved to 5.0.0 on 2026-12-16, with the refactor of the web UI
([../../5.x/activities/web-ui-refactor.md](web-ui-refactor.md)). If the new
web UI needs a view for display only, it uses the UI API of the series 5
([../../5.x/activities/ui-api.md](ui-api.md)). Parts 1, 2 and 4 do not change the web UI.

### Implementation Tasks (5.0.0)
- [ ] Client table with generation, rates, signal badge, traffic and connected time
- [ ] Details on expansion for the rest

## Part 4: Block Ack Statistics

Added on 2026-12-15, from the investigation of the download stall of the Mercury Gen3 client on
the `mt7921u` antenna (cause and evidence: [driver-known-issues.md](../../4.x/activities/driver-known-issues.md)). This
part adds fields and rules to the sampling loop of Part 1. It does not make a second sampling loop.

### Problem

The stall of 2026-12-15 had a clear signal from the start: in
`/sys/kernel/debug/ieee80211/<phy>/netdev:<iface>/stations/<mac>/agg_status` the
`next dialog_token` value rose by 20–30 each 10 s. This means that the access point set up the
Block Ack session of TID 0 again 2–3 times each second. In a normal link the session is set up
once for each TID and stays. Before each stall, the value stopped while the TX session of TID 0
stayed open. Nothing in Wi-Lab shows these values. The analysis needed root access, `debugfs`
and a manual script.

### Proposal

1. The sampling loop of Part 1 (one loop for each access point, every 5 s) also reads
   `agg_status` of each client. It is a file read in `debugfs`, not a command. The format is the
   same for each driver, because it comes from mac80211.
2. For each client, a `block_ack` object in `GET /access-point/{reservation_id}/clients/{mac}`:
   - `tx_tids`: the TIDs with an open TX session (access point to client);
   - `rx_tids`: the TIDs with an open RX session (client to access point);
   - `tx_setups_total`: the TX sessions that the access point started since the association.
     The source is the change of `next dialog_token`. The token is 8 bits: the server adds the
     difference modulo 256 at each sample. At 5 s this is correct up to 51 setups each second.
   - `tx_setups_per_minute`: the setups in the last 60 s;
   - `unstable`: `true` when `tx_setups_per_minute` is more than a limit (proposed: 30, that is one
     setup each 2 s). Normal value: 0 after the first seconds of the association.
3. The cheap list of `GET /access-point/{reservation_id}` (field `clients[]`) gets only
   `block_ack_unstable` (boolean or `null`), so that a test report sees the problem without a
   second request.
4. A `null` value, never 0, when the value is not known: `debugfs` is not mounted, the kernel has
   no `CONFIG_MAC80211_DEBUGFS`, or the station directory is not there.

### Implementation Tasks

- [ ] Parser of `agg_status` (header line `next dialog_token: 0x..`, then one line for each TID:
      `TID RX DTKN SSN TX DTKN pending`), in `wilab/wifi/`, with the real output of 2026-12-15
      as test data.
- [ ] The counter of setups with the modulo 256 rule; reset at each new association (the
      `connected_seconds` value goes down, or the station directory is new).
- [ ] The `block_ack` object and `clients[].block_ack_unstable`.
- [ ] `null` rule for a missing `debugfs`.
- [ ] `docs/api-<version>.md` and Swagger: the new fields, with the meaning of `unstable` and a
      link to `docs/known-issues.md#addba_ssn_zero`.

### API Proposal

`GET /api/v2/access-point/{reservation_id}/clients/{mac}`, the new object (the other fields of
this activity do not change):

```json
{
  "block_ack": {
    "tx_tids": [0],
    "rx_tids": [0, 6, 7],
    "tx_setups_total": 412,
    "tx_setups_per_minute": 150,
    "unstable": true
  }
}
```

`GET /api/v2/access-point/{reservation_id}`, one element of `clients[]` (the other fields of this
activity do not change):

```json
{
  "mac": "e8:cb:f5:60:45:86",
  "block_ack_unstable": true
}
```

### Testing

- [ ] Parser: the real `agg_status` outputs (normal link, churn, frozen session).
- [ ] Counter: the token wraps from `0xff` to `0x02` (3 setups); a new association resets it.
- [ ] `null` when the file is missing.

### Open Decisions

- The limit of `unstable` (proposed 30 each minute). The observed values: 0 on a stable link,
  120–180 on the Mercury.

### Success Criteria

- On a link like the one of 2026-12-15, `unstable` is `true` within 60 s of the first download,
  before the first stall.

### Not Proposed

- An API operation to stop the Block Ack sessions of a client (`tx stop` in `agg_status`): it
  reproduced the stall, but it is a tool for one investigation, with a risk on a shared service.

## API Proposal (Parts 1 and 2)

### `GET /api/v2/access-point/{reservation_id}`

The client list grows with the cheap fields (shortened answer).

Request: no body.

Response `200`:

```json
{
  "clients": [
    {
      "mac": "12:ee:e6:97:b8:28",
      "ip": "192.168.120.23",
      "hostname": "redmi-note-14",
      "vendor": null,
      "randomized_mac": true,
      "generation": 5,
      "band": "5ghz",
      "signal_dbm": -52,
      "signal_quality": "good",
      "tx_rate_mbps": 156.0,
      "rx_rate_mbps": 130.0,
      "connected_seconds": 39,
      "captive_authorized": null
    }
  ]
}
```

### `GET /api/v2/access-point/{reservation_id}/clients/{mac}`

Everything known about one client.

Request: no body.

Response `200`:

```json
{
  "mac": "12:ee:e6:97:b8:28",
  "ip": "192.168.120.23",
  "ipv6": [],
  "hostname": "redmi-note-14",
  "generation": 5,
  "flags": [
    "HT",
    "VHT",
    "WMM",
    "MFP"
  ],
  "band": "5ghz",
  "channel_width": 40,
  "signal_dbm": -52,
  "signal_avg_dbm": -50,
  "signal_quality": "good",
  "tx": {
    "rate_mbps": 156.0,
    "mcs": 8,
    "nss": 2,
    "short_gi": true,
    "bytes": 164626,
    "packets": 397,
    "retries": 0,
    "failed": 0,
    "throughput_kbit": 820
  },
  "rx": {
    "rate_mbps": 130.0,
    "mcs": 7,
    "nss": 2,
    "bytes": 155144,
    "packets": 463,
    "throughput_kbit": 410
  },
  "connected_seconds": 39,
  "inactive_ms": 3781,
  "sampled_at": "2026-11-28T10:00:05Z"
}
```

Errors: `404` with `detail.reason` when the reservation is gone; `404 not_found` for a MAC not connected.

Null when the driver does not provide a value; never estimated.

## Testing (Parts 1 to 3)

- [ ] Parser tests with real `hostapd_cli` and `iw` output captured on the MT7921U
- [ ] API schema tests
- [ ] Real radio: a phone shows `[HE]` or `[VHT]` as hostapd sees it

## Benefits

- **Diagnosis:** Answer "is it on Wi-Fi 6?" or "why is it slow?" without root on the host
- **Testing:** Signal and rate data for every test report

## Breaking Changes

- None (additive fields)

## Success Criteria

- ✅ Generation, rates, signal and traffic visible per client
- ✅ No host command runs per API request
