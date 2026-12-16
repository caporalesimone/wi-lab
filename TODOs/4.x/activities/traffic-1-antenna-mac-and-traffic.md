# API: The MAC Address of the Antenna and a Live Counter of the TX and RX Traffic (TRAFFIC-1)

**Priority:** 4.2.0 (roadmap of 2026-12-16: decision 6, option B; the user can change it)  
**Status:** DECISION OF THE USER (request of the user, 2026-12-14). The API contract changes: get an explicit agreement before you change the code.  
**Estimated Effort:** ~1 day (MAC and counters), plus ~0.5 day for the rates (the web UI part moved to 5.0.0)  

**Severity:** — · **Confidence:** Confirmed · **Files:** `wilab/api/routes/antennas.py`, `wilab/api/routes/network.py`, the answer models of these routes, `wilab/wifi/` (the read of the counters), `docs/api-<version>.md`, `tests/unit-tests/test_api_contract.py`, `frontend/` (if the web UI shows the values)

## Request

1. Show the MAC address of each antenna.
2. Show a live counter of the traffic of the antenna: TX and RX.

The cause: a team reports that a repeated download of a file of 1 GB fails after some time on a
client of a Wi-Lab access point. A test with two antennas on the same host (an access point and a
client in a network namespace) needs these values to see where the traffic stops.

## What the API gives now

| Data | In the API now | Where |
|---|---|---|
| The MAC address of the antenna | **No** | — |
| The MAC address of the uplink of the host | Yes | `checks.upstream_interface.mac` of `GET /status` |
| The MAC address of each client | Yes | `clients[].mac` of `GET /access-point/{reservation_id}` |
| TX and RX counters of the antenna | **No** | — |

No operation gives the MAC address of the antenna or its traffic. Thus the rule "data that is
already in another API" does not apply.

A TODO with a larger traffic section (packets, errors, drops, averages for 1, 5 and 15 minutes)
is in [../../observability/interface-traffic.md](../../observability/interface-traffic.md). No release
plans it. This activity is the minimum part of it. Decision 5 tells what to do with that file.

## Sources on the host

| Value | Source | Notes |
|---|---|---|
| MAC address | `/sys/class/net/<interface>/address` | On the antennas of today, hostapd uses this address as the BSSID. A future configuration with more than one BSSID on an antenna can make the BSSID different. |
| TX and RX bytes | `/sys/class/net/<interface>/statistics/tx_bytes`, `rx_bytes` | The kernel counters. They start from `0` when the interface comes again: a USB reset, a reload of the driver, a new enumeration. |
| TX and RX packets, errors, drops | The same folder: `tx_packets`, `rx_packets`, `tx_errors`, `rx_errors`, `tx_dropped`, `rx_dropped` | Optional (decision 3). |

On the access point, `tx` is the data that the access point sends to its clients (the download of
the clients). `rx` is the data that it receives from them (the upload of the clients).

The read of these files needs no `subprocess` and no antenna lock.

## Change of the API contract

All the changes are **additions** to the answers. No input changes, no field changes or goes
away. But each addition is a change of the contract:

- The answer models change, and the contract snapshot (`test_api_contract.py`) changes.
- `docs/api-<version>.md` gets the new fields, with type, values and meaning (`test_api_md.py`).
- Each Swagger example shows each new field (`test_swagger_examples_complete.py`).
- An API client that refuses unknown fields fails. The API client guide must tell that the
  answers can get new fields, if it does not tell it now.
- 4.1.2 is a patch release. New fields in a patch release do not obey semantic versioning: an
  addition usually goes in a minor release (4.2.0). Decision 6.

### Proposal

**1. The MAC address**, in `GET /antennas/{interface}` and in `antennas[]` of `GET /antennas`.

| Field | Type and values | Meaning |
|---|---|---|
| `mac` | string or `null` | The MAC address of the antenna, in lowercase, for example `74:19:f8:17:62:86`. `null`: the kernel does not show the interface now (`state: unavailable`). |

**2. The traffic**, in `GET /access-point/{reservation_id}` (the operation to poll), a new
section `traffic`.

| Field | Type and values | Meaning |
|---|---|---|
| `traffic` | object or `null` | The traffic of the antenna since the start of the access point. `null` when `active` is `false`, as the other sections. |
| `traffic.sampled_at` | string | The time of the read of the counters. |
| `traffic.tx_bytes` | integer | The bytes that the access point sent to its clients since the start. |
| `traffic.rx_bytes` | integer | The bytes that the access point received from its clients since the start. |
| `traffic.tx_bit_s` | integer or `null` | The TX rate in bit/s over the last sample interval. `null`: only one sample. Only with decision 2, option B. |
| `traffic.rx_bit_s` | integer or `null` | The RX rate in bit/s over the last sample interval. Same as `tx_bit_s`. |

Example (shortened):

```json
{
  "traffic": {
    "sampled_at": "2026-12-14T18:30:05Z",
    "tx_bytes": 5368627120,
    "rx_bytes": 97245310,
    "tx_bit_s": 91840000,
    "rx_bit_s": 1650000
  }
}
```

"Since the start" means: the server keeps the kernel counters at the end of the start, and the
answer gives the difference. A restart of the watchdog or a USB reset makes the kernel counters
start again from `0`: the server must detect a counter that goes down and keep the sum.

## Decisions of the user

| # | Question | Options | Recommendation |
|---|---|---|---|
| 1 | Where is the traffic? | **A.** In `GET /access-point/{reservation_id}`, since the start of the access point. **B.** In `GET /antennas/{interface}`, the raw kernel counters, also without an access point. **C.** Both. | A. The API client polls this operation already, and a test needs the traffic of its access point, not the history of the antenna. |
| 2 | Bytes only, or also a rate? | **A.** Bytes only: the API client calculates the rate from two reads. **B.** Bytes and a rate: the server reads the counters each second in the background. | A. The live counter of the web UI moved to 5.0.0 (decision 4). A test can calculate the rate from two reads. |
| 3 | Packets, errors and drops too? | **A.** No. **B.** Yes, in the same section. | A now. The larger proposal (decision 5) can add them later, only with additions. |
| 4 | Must the web UI show the values? | **A.** API only. **B.** API and web UI. | **Decided (2026-12-16): A in 4.2.0.** The web UI part (the MAC in the antenna card, the live counter in the access point card) goes in 5.0.0, with the refactor of the web UI: [../../5.x/activities/web-ui-refactor.md](../../5.x/activities/web-ui-refactor.md). |
| 5 | What to do with [interface-traffic.md](../../observability/interface-traffic.md)? | **A.** Keep it as the next step (averages, packets, errors). **B.** Remove it: this activity replaces it. | A. Update it so that it starts from the fields of this activity. |
| 6 | Which release? | **A.** 4.1.2. **B.** 4.2.0 (a minor release for the new fields). | **Decided (2026-12-16): B.** 4.2.0 is the only release of the series 4 that changes operations that exist. |

## After the decision

1. Read the counters in `wilab/wifi/` (a new module or near the client list), with type hints and tests.
2. Add the fields to the answer models, to the Swagger examples and to the `responses` of the operations.
3. Update `docs/api-<version>.md`: the new fields, with type, values and meaning.
4. Update the contract snapshot of `test_api_contract.py`.
5. If the API client guide does not tell that the answers can get new fields, add it.
6. Run `make test-local-quick`, `make lint`, `make type-check`.

## Tests

- [ ] The MAC address: a present interface, a missing interface (`null`).
- [ ] The traffic: the difference since the start; a kernel counter that goes down (a USB reset) keeps the sum.
- [ ] The rate (if decision 2 is B): the first sample gives `null`; two samples give the correct bit/s.
- [ ] `traffic` is `null` when `active` is `false`.
- [ ] The contract tests: `test_api_md.py`, `test_swagger_examples_complete.py`, `test_api_contract.py`.
