# Feature: Frame Capture with a Free Antenna (MONITOR)

**Priority:** 5.3.0 (planned for the series 4 on 2026-12-15; moved to the series 5 by decision of the user, 2026-12-19)  
**Status:** PROPOSED. New operations only: accepted (user, 2026-12-16). The open decisions of the design stay.  
**Estimated Effort:** ~1 day (management frames), ~1 day (Block Ack frames)  

## Description

Put a free antenna in monitor mode on the channel of an active access point and capture its
802.11 frames:

- the management frames (beacons, probes, authentication, association requests and responses),
  to see what a client asks for and why the access point refuses it;
- the Block Ack frames (added on 2026-12-15), to see why the downlink of a client stops.

## Context

- On 2026-11-27 a manual scan with the spare antenna showed what the access point announced
  (Wi-Fi 6 capabilities, `BSS Color Disabled`, the HE membership selector). A capture of the
  association request of the phone would have shown directly whether it offered Wi-Fi 6.
- On 2026-12-15 the cause of the download stall of the Mercury Gen3 client was visible only in the
  air: the SSN of each ADDBA Request compared with the sequence number of the next data frame, and
  the DELBA frames of the client with their reason (cause and evidence:
  [driver-known-issues.md](../../4.x/activities/driver-known-issues.md)). These are action frames (category Block Ack)
  and control frames (BlockAck). The analysis used two manual scripts
  (`/home/asimov/reports/tools/baparse.py` and `snparse.py`, on the test host, not in the
  repository) on a manual capture.

## Proposal

1. Use an antenna that is not reserved. If no antenna is free, refuse the request.
2. Monitor interface on the channel and width of the access point.
3. Values of `frames`:
   - `probe`, `auth`, `assoc`: the management frames;
   - `block_ack`: for the access point and for the `client`:
     - the action frames of category 3 (ADDBA Request, ADDBA Response, DELBA);
     - the BlockAck control frames;
     - the QoS data frames, with the 802.11 header only (snap length 256 bytes), for the sequence
       numbers. The data is encrypted and stays encrypted.
4. Decoded summary in `GET /access-point/{reservation_id}/monitor`:
   - `association_requests`: the capabilities that each client offers (HT, VHT, HE, streams) and
     the status of the answer;
   - `block_ack`, for each client:
     - `addba_requests`: the number of ADDBA Requests of the access point;
     - `addba_ssn_mismatch`: the ADDBA Requests where `(real SN - SSN) mod 4096` is 2048 or more,
       with time, TID, SSN and real SN. These are the frames that start a stall.
     - `delba`: the DELBA frames, grouped by sender, initiator and reason code, with the median
       interval;
     - `blockack_from_client`: the number of BlockAck frames of the client.
5. Limits: `duration_seconds` and `max_megabytes` (a capture of 10 minutes with a 1 GB download
   was 170 MB at 256 bytes for each frame). The capture stops at the first limit and the summary
   says which limit (`stopped_by`).
6. Download of the capture as a pcap file.
7. Restore at the end: monitor interface down, type `managed`, antenna back to the pool.

## Implementation Tasks

- [ ] Use an antenna that is not reserved; refuse if none is free.
- [ ] Monitor interface on the channel and width of the access point; `tcpdump` with a filter for
      each value of `frames`.
- [ ] Filter of `block_ack`: `wlan addr1 <ap> or wlan addr2 <ap> or wlan addr1 <client> or
      wlan addr2 <client>`, snap length 256.
- [ ] Decoder in Python, without external modules: association requests (HT, VHT, HE, streams);
      Block Ack frames from the two scripts of 2026-12-15 (radiotap length, frame control,
      sequence control, action body). Pairing rule: each ADDBA Request gets the sequence number of
      the next QoS data frame on the same TID, also when another ADDBA comes first.
- [ ] Driver quirk of `rtw88_8822bu` (TP-Link): after a change monitor → managed → monitor, the
      antenna received no frame. A scan in managed mode on the channel restored the reception.
      Before each capture: a scan in managed mode on the channel, then monitor mode, then a check
      that frames arrive within 5 s. If no frame arrives, stop with an error; do not give an
      empty capture as a result.
- [ ] Download as pcap.
- [ ] Restore at the end: monitor interface down, type `managed`, antenna back to the pool.
- [ ] `docs/api-<version>.md` and Swagger for the new operations, the values of `frames` and the
      summary.

## API Proposal

### `POST /api/v2/access-point/{reservation_id}/monitor`

Capture the frames of the channel of the access point with a free antenna.

Request:

```json
{
  "duration_seconds": 600,
  "max_megabytes": 300,
  "frames": ["probe", "auth", "assoc", "block_ack"],
  "client": "e8:cb:f5:60:45:86"
}
```

Response `201`:

```json
{
  "monitor_id": "m-1",
  "antenna": "wlx7419f817651c",
  "channel": 36,
  "state": "running"
}
```

Errors: `409 / 1007 access_point_not_active` without an active access point; `503 / 1003
device_unavailable` when no antenna is free for the capture.

### `GET /api/v2/access-point/{reservation_id}/monitor`

State and decoded summary.

Request: no body.

Response `200`:

```json
{
  "monitor_id": "m-1",
  "state": "done",
  "stopped_by": "duration",
  "download_url": "/api/v2/access-point/{reservation_id}/monitor/m-1.pcap",
  "association_requests": [
    {
      "time": "2026-12-15T20:44:12Z",
      "mac": "e8:cb:f5:60:45:86",
      "offered": {
        "ht": true,
        "vht": false,
        "he": false,
        "max_nss": 1
      },
      "response_status": 0
    }
  ],
  "block_ack": [
    {
      "mac": "e8:cb:f5:60:45:86",
      "addba_requests": 369,
      "addba_ssn_mismatch": [
        {"time": "2026-12-15T20:54:00.657Z", "tid": 0, "ssn": 0, "real_sn": 2073}
      ],
      "delba": [
        {"from": "client", "initiator": "recipient", "reason": 1, "count": 236, "median_interval_ms": 347}
      ],
      "blockack_from_client": 1856
    }
  ]
}
```

## Testing

- [ ] Unit tests for the setup and the restore.
- [ ] Decoder: the two monitor captures of 2026-12-15 (or a reduced extract of them) as test
      data. Expected: 369 and 662 ADDBA Requests, all with SSN 0; 3 and 4 mismatches at the times
      of the `README.md` of the test material.
- [ ] Quirk: a capture that receives no frame gives an error, not an empty result.
- [ ] Real radio (ask first, E2E rule): the association request of a phone shows its
      capabilities; a capture with a client shows the ADDBA exchange of the association.

## Open Decisions

- Time format of the summary: the API uses whole seconds (RV-09). The decoder needs milliseconds
  for the `addba_ssn_mismatch` frames. Decide the format before the implementation.

## Benefits

- **Diagnosis:** the capabilities of a client and the reasons of a refusal, from the air.
- **Diagnosis:** the analysis of 2026-12-15 (SSN against real SN, DELBA of the client) comes from
  one API request, without root access on the host.

## Breaking Changes

- None (new operations).

## Success Criteria

- The association requests of a client are captured and decoded.
- The Block Ack summary of a capture like the one of 2026-12-15 shows the SSN mismatches and the
  DELBA frames of the client.
- The antenna is back in the pool after the capture.
