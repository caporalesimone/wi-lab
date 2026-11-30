# Access point creation procedure

This guide is for developers of Wi-Lab API clients. It tells you how to reserve an antenna, how
to create an access point on it, which answers to expect, and when you can repeat a request.

| If you look for | Read |
|---|---|
| The steps, from the reservation to the release | Sections [1](#1-reservation) and [2](#2-create-the-access-point) |
| The idempotency key of the reservation: why, the rules, an example | [1.1](#11-the-idempotency-key) |
| The full flow in one diagram | [3. Sequence diagram](#3-sequence-diagram) |
| **The retry rules**: each answer, each lost answer, the intervals and the timeouts | [3.1](#31-what-to-do-with-each-answer) to [3.4](#34-polling-intervals-and-timeouts) |
| The meaning of each error code | [Error codes](error-codes.md) |
| The schema and the examples of each operation | Swagger UI, see [section 6](#6-swagger-ui-and-the-openapi-schema) |
| The server internals behind each step | [Architecture](architecture.md) |

In this guide, "client" is a Wi-Fi station that connects to the access point. "API client" is
the program that calls the API.

## Conventions

- **Base path:** all operations are below `/api/v2`.
- **Authentication:** every operation needs the header `Authorization: Bearer <auth_token>`.
  `auth_token` is in the server configuration. Without a correct token, the answer is `401`.
- **Identifiers:** `interface` (for example `wlx7419f8176286`) identifies an antenna.
  `reservation_id` identifies a reservation. `GET /api/v2/antennas` shows it to every API client
  with the token. Use only the `reservation_id` of your reservations.
- **JSON types are strict.** A number sent as a string (`"6"`), `true` for a number, or a number
  for a boolean gives `422`. A field that the schema does not have gives `422` too.
- **Time:** timestamps are RFC 3339 strings in UTC with a `Z` suffix (`2026-11-19T23:00:00Z`).
  `expires_in`, `next_available_in` and the `Retry-After` header are in seconds. An unlimited
  reservation has `expires_at: null` and `expires_in: null`.
- **Answers without data** are `{"detail": "a sentence"}`. Do not parse the sentence.
- **Errors** have one envelope:

  ```json
  {"detail": {"code": 1006, "reason": "device_busy", "message": "text for display"}}
  ```

  Use the HTTP status, `detail.code` and `detail.reason` for control flow. `detail.message` is
  for display only and can change between versions. All codes are in
  [Error codes](error-codes.md).
- **Maintenance operations** (`DELETE /api/v2/reservations/all`) are for operators. An API client
  must not use them.

**Not stable in 4.0.** These two items can change in any release. Do not build client logic on
them.

- **TX power.** `radio.tx_power_level` is required in the create body, but the MT7921U in AP mode
  ignores the level. It always transmits at its calibrated maximum (about 18 dBm, measured on
  2026-11-28). `radio.tx_power.reported_dbm` comes from a driver value that is always 3 dBm on
  that chipset: it is not a measurement. Send `4`. No operation changes the power of an access
  point that runs.
- **QoS profiles** ([QoS](qos.md)) are experimental and not tested. All of QoS will change in a
  future version. Do not use it in a stable test setup.

## 1. Reservation

An access point always runs on a reserved antenna. The reservation gives you one antenna for a
limited time.

```http
POST /api/v2/reservations
Content-Type: application/json
Idempotency-Key: 3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c

{"duration_seconds": 600, "interface": null}
```

- The header `Idempotency-Key` is **required**: a new random UUID for each new reservation (8 to
  64 characters: letters, digits, `-`, `_`). Each repeat of the same reservation uses the same
  key. The server then never reserves a second antenna. The rules are in
  [1.1](#11-the-idempotency-key).
- `GET /api/v2/antennas` gives the limits of `duration_seconds` in `reservation_policy`
  (`min_seconds`, `max_seconds`, `allow_unlimited`).
- `duration_seconds: 0` asks for an unlimited reservation. The server accepts it only when
  `reservation_policy.allow_unlimited` is `true`. If not, the answer is `422`.
- Without `interface` (or with `null`), the server gives a free antenna. The server setting
  `antenna_selection` chooses it (`sequential`, `round_robin`, `least_reserved` or `random`; see
  `config.example.yaml`). Do not expect a given antenna: to get one, send its `interface`.
- To reserve one given antenna, add its `interface` (from `antennas[]` of `GET /api/v2/antennas`):

  ```json
  {"duration_seconds": 600, "interface": "wlx7419f8176286"}
  ```

  The server then reserves that antenna or answers an error. It never gives a different antenna,
  and the error answers are about that antenna only. Leave `interface` out unless you need that
  antenna: you wait less.

The answer `200` has `reservation_id`, `interface`, `display_name`, `expires_at` and
`expires_in`. Keep `reservation_id`: all the subsequent calls use it. `GET /antennas`
also shows it, but it does not tell you which reservation is yours: after a lost answer, use the
key. The other answers (`409 / 1005`, `409 / 1014`, `503 / 1002`, `503 / 1003`, `503 / 1006`,
`422`) are in [3.1](#31-what-to-do-with-each-answer).

Rules of a reservation:

- The access point lives only as long as the reservation. A create or a restart of the access
  point **never extends** `expires_at`. When the reservation expires, Wi-Lab stops the access
  point and frees the antenna.
- `GET /api/v2/reservations/{reservation_id}` returns the antenna and the remaining time. It
  never waits for the antenna and never answers `503 / 1006`.
- When you are done, release the reservation: `DELETE /api/v2/reservations/{reservation_id}`.
  The release also stops the access point, thus a separate stop is not necessary.
- **The release never fails.** `200` means that the ID is no longer valid. If the server cannot
  clean the antenna (for example, hostapd is stuck in the kernel), it keeps the antenna out of
  the pool and repeats the cleanup. The API client does nothing.
- When a reservation ends, every call with its ID answers `404`. `detail.reason` gives the cause:
  `reservation_released`, `reservation_expired`, `reservation_invalidated` or
  `reservation_not_found`. See [3.1](#31-what-to-do-with-each-answer).

### 1.1 The idempotency key

**Why.** A lost answer (a timeout or a closed connection) does not tell you if the server
reserved an antenna. Without a key, a repeat can reserve a second antenna, and the first antenna
stays reserved with an ID that you do not know. With the key, the server knows that the repeat is
the same request.

**Rules for the API client:**

1. Make a new key for each new reservation. Use a random UUID (version 4). Do not use a counter,
   a time stamp, a host name or a fixed value. The server does not connect a key to an API
   client: if two API clients send the same key, they interfere.
2. Use the same key for each repeat of that reservation: after a lost answer, after
   `409 / 1005`, after `503 / 1002` and after `503 / 1006`. A repeat after a long wait (for
   example, 10 minutes on `409 / 1005`) also uses the same key.
3. Send the same body with the same key. The server compares `duration_seconds` and `interface`.
   A different value in one of them is a different request: the answer is `409 / 1014`.
4. Keep the key until the end of the repeats: until a `200`, or until you decide to stop.
5. If the API client can stop and start again during a reservation (a crash, a restart of the
   test runner), write the key to a file before you send the request. After the start, repeat
   the request with that key. If the key is lost, you cannot get the reservation back: it stays
   until it expires.
6. After the `200`, do not use the key again. For the next reservation, make a new key.

**What the server does:**

| The server receives | Answer |
|---|---|
| A key that it does not know | A usual reservation. The server keeps the key only if the answer is `200`. |
| The same key and the same body, and the reservation is valid | `200` with the same reservation. The server does not reserve a second antenna. |
| The same key and a different body | `409 / 1014` with `detail.ended_reason: null`. Nothing changes. |
| The same key, and the reservation ended | `409 / 1014`. `detail.ended_reason` is `reservation_released`, `reservation_expired` or `reservation_invalidated`. |
| The same key while the first request with that key runs | The server waits for the first request (a maximum of 10 s), then answers as in the rows above. After 10 s: `503 / 1006` with `Retry-After: 2`. |
| No header, or a key that is not valid | `422`. Nothing changes. |

- The server keeps a key while its reservation is valid, and for one hour after the reservation
  ends. After that hour, the server does not know the key: the same key then makes a new
  reservation.
- The server keeps the keys in memory only. After a restart of the Wi-Lab service, it does not
  know the keys. This is not a problem: the restart also removes all the reservations.
- A request that failed (`409 / 1005`, `503`, `422`) does not keep its key. A repeat with that
  key is a new request.

**Example: a lost answer.**

| Step | API client | Server |
|---|---|---|
| 1 | Makes the key `3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c` and sends the reservation. | Reserves `wlx7419f8176286` with the ID `a1b2c3d4`. The answer is lost on the network. |
| 2 | Gets a timeout. Waits 2 s, then sends the same body with the same key. | Knows the key: answers `200` with `a1b2c3d4`. |
| 3 | Keeps `a1b2c3d4` and continues. | One antenna is reserved, not two. |

If the first request did not arrive at the server, step 2 is a usual reservation. Its answer is
one of the answers in [3.1](#31-what-to-do-with-each-answer).

<a id="2-creating-the-ap"></a>

## 2. Create the access point

### 2.1 Read what the antenna can use

The answer of the reservation gives the antenna (`interface`). These operations tell you what an
access point on it can use. They do not need a reservation, thus a GUI can also show the free
antennas.

```http
GET /api/v2/antennas                              → antennas[]: interface, display_name, reservation
GET /api/v2/antennas/{interface}                  → one antenna now: device, reservation, health
GET /api/v2/antennas/{interface}/capabilities     → encryptions, and for each band the
                                                    Wi-Fi generations, widths and channels
```

The capabilities do not change while the Wi-Fi adapter stays the same. Read them one time for
each antenna.

```json
{
  "interface": "wlx7419f8176286",
  "encryptions": ["open", "wpa1", "wpa2", "wpa3", "wpa2-wpa3"],
  "bands": {
    "2.4ghz": {
      "wifi_generations": [
        {"wifi_generation": 4, "channel_widths": [20, 40]},
        {"wifi_generation": 6, "channel_widths": [20, 40]}
      ],
      "channels": [
        {"channel": 1, "frequency_mhz": 2412, "max_power_dbm": 20.0, "dfs": false, "channel_widths": [20, 40]}
      ]
    },
    "5ghz": {
      "wifi_generations": [
        {"wifi_generation": 4, "channel_widths": [20, 40]},
        {"wifi_generation": 5, "channel_widths": [20, 40, 80]},
        {"wifi_generation": 6, "channel_widths": [20, 40, 80]}
      ],
      "channels": [
        {"channel": 36, "frequency_mhz": 5180, "max_power_dbm": 23.0, "dfs": false, "channel_widths": [20, 40, 80]},
        {"channel": 165, "frequency_mhz": 5825, "max_power_dbm": 13.0, "dfs": false, "channel_widths": [20]}
      ]
    }
  }
}
```

Fill a form in this sequence:

1. Select a band.
2. Select a Wi-Fi generation of that band.
3. Select one of the `channel_widths` of that generation.
4. Select a channel whose `channel_widths` contains that width.

The create accepts each combination that you make in this way. The only other rule is for `wpa1`:
it accepts only `wifi_generation` 4 at 20 MHz.

- **Only the channels that a create can use are in the list.** The list does not have the
  channels that the regulatory domain disables, the No-IR channels and the 6 GHz channels. Some
  Wi-Fi 6E antennas report 6 GHz channels, but Wi-Lab cannot create a 6 GHz access point.
- **DFS channels** (5 GHz, 52 to 144, shared with radar) are in the list, with `dfs: true`, only
  when the antenna has `show_dfs_channels: true` in `config.yaml` (`antennas[].show_dfs_channels`).
  An antenna that is not in the configuration behaves as `true`. With `false`, a create that asks
  for a DFS channel answers `422`. Before the radio transmits on a DFS channel, it listens for
  radar (CAC), usually for about 60 seconds. The startup timeout of Wi-Lab for these channels is
  75 seconds.
- **Weather-radar channels 120, 124 and 128** are never in the list, also with
  `show_dfs_channels: true`. In Europe they need a radar check of 10 minutes. A create that asks
  for one of them, or for a 40 MHz or 80 MHz block that contains one, answers `422`.
- **Answers of the capabilities.** `404`: no managed antenna has this interface. `503`: the radio
  cannot be read now (unplugged or in a reset). See [3.1](#31-what-to-do-with-each-answer).
- **`GET /api/v2/antennas/{interface}`** adds `device` and `health` to the entry of the antenna
  in `antennas[]`. `device` tells where the antenna is attached: `bus` is `usb`, `pci` (also the
  cards built into the motherboard) or `sdio`. `address` is the USB port (`2-1.3`) or the PCI
  address (`0000:02:00.0`). `driver` is the kernel driver. `device` is `null` when sysfs does not
  show the device. `health` shows how much of each repair budget of the watchdog is used.

### 2.2 Build the request

```http
POST /api/v2/access-point/{reservation_id}
Content-Type: application/json

{
  "radio": {
    "band": "2.4ghz",
    "channel": 6,
    "channel_width": 20,
    "wifi_generation": 4,
    "tx_power_level": 4
  },
  "wifi": {
    "ssid": "lab-test-01",
    "hidden": false,
    "security": {"encryption": "wpa2", "password": "testpass123"}
  },
  "internet": {"enabled": true},
  "captive_portal": {"enabled": false}
}
```

The body has the same sections as the answer of `GET /access-point/{reservation_id}`. Only
`radio` and `wifi` are required. You can omit `internet` and `captive_portal`.

| Field | Required | Rules |
|---|---|---|
| `radio.band` | yes | `2.4ghz` or `5ghz`. An access point uses one band. |
| `radio.channel` | yes | Must be valid for `band`, and supported and enabled on the antenna. |
| `radio.channel_width` | no | `20`, `40` or `80` MHz. Default `20`. See [2.2.1](#221-encryption-channel-width-and-wi-fi-generation). |
| `radio.wifi_generation` | no | `4` (802.11n), `5` (802.11ac, 5 GHz only) or `6` (802.11ax). Default `4`. |
| `radio.enable_generation_fallback` | no | Default `true`: clients of an older generation can connect, in their own generation. `false`: the access point refuses, at association, the clients older than `wifi_generation`. Not permitted with `wpa1` (`422`). |
| `radio.enable_ht_vht_capab` | no | Default `true`: the access point announces the optional 802.11n/ac features that its antenna supports (short guard interval, LDPC, STBC, larger frames, beamformee). Wi-Lab reads them from `iw phy` and writes them as hostapd `ht_capab` and `vht_capab`. `false`: the access point announces none of them (the behavior before 4.1.0). |
| `radio.tx_power_level` | yes | `1` (low) to `4` (maximum). Not stable, see [Conventions](#conventions). Send `4`. |
| `wifi.ssid` | yes | 1 to 32 bytes in UTF-8 (a non-ASCII character is more than one byte). No control characters, such as line breaks or tabs. |
| `wifi.hidden` | no | Default `false`. |
| `wifi.security.encryption` | yes | `open`, `wpa1`, `wpa2`, `wpa3` or `wpa2-wpa3`. See [2.2.1](#221-encryption-channel-width-and-wi-fi-generation). |
| `wifi.security.password` | unless `open` | 8 to 63 bytes in UTF-8 for each WPA mode. No control characters. |
| `internet.enabled` | no | Default from the server configuration. Enables NAT to the upstream network. |
| `captive_portal.enabled` | no | Default `false`. Puts the clients behind a simulated captive portal. See [2.7](#27-captive-portal). |

If possible, validate the body in the API client. An invalid body gives `422` and the server does
not touch the antenna. The message starts with the path of the refused field, written with dots:

- `radio.channel_width: Input should be 20, 40 or 80`
- `wifi.security.password: wpa2 requires a password of 8 to 63 bytes (got 5)`

A rule between two fields names the field that it refuses: the password for a short password,
`radio.channel` for a channel outside the band, `radio.channel_width` for a width that the
channel or the antenna cannot use. The antenna checks before the start do the same.

#### 2.2.1 Encryption, channel width and Wi-Fi generation

Each antenna reports what it supports in `GET /api/v2/antennas/{interface}/capabilities`
(see [2.1](#21-read-what-the-antenna-can-use)). Wi-Lab reads the data from the radio (`iw phy`).
A create that asks for a different setting answers `422`, and the server does not touch the
antenna.

| `wifi.security.encryption` | What hostapd runs | Notes |
|---|---|---|
| `open` | No encryption. | |
| `wpa2` | WPA2-Personal: PSK, CCMP. | |
| `wpa3` | WPA3-Personal: SAE, PMF required. | SAE accepts hunting-and-pecking and H2E. |
| `wpa2-wpa3` | Mixed mode: PSK and SAE, CCMP. | WPA3 clients must use PMF. WPA2 clients do not. |
| `wpa1` | Legacy WPA: PSK, TKIP. | Only to test legacy clients. Not secure. TKIP forbids 802.11n, thus the access point is 802.11a/g at 20 MHz, with a maximum of 54 Mbit/s. Some recent clients show a warning or do not connect. Accepted only on the antennas that list it (the driver must support TKIP). |

The value `wpa` is not accepted (`422`): earlier versions created WPA2 for it, not legacy WPA. The
message of the `422` points to `wpa2` (the same access point as before) or to `wpa1` (legacy WPA).

**Channel width and Wi-Fi generation** are optional. The defaults (20 MHz, 802.11n) are the
behavior before 4.0.0.

- `radio.wifi_generation: 5` (802.11ac) is available only on 5 GHz.
- `radio.channel_width: 80` is available only on 5 GHz, and only with `wifi_generation` 5 or 6.
- With `wpa1`, only 20 MHz and `wifi_generation` 4 are accepted.
- A client connects with the highest generation that it and the access point share. For example,
  a Wi-Fi 5 telephone on a Wi-Fi 6 access point gets a Wi-Fi 5 link. To make sure that a client
  uses the generation, set `radio.enable_generation_fallback: false`: the access point then
  refuses a client that cannot.
- On 5 GHz, a wide channel is a fixed block of 20 MHz channels. At 40 MHz the blocks are 36+40,
  44+48, 52+56, and so on. At 80 MHz they are 36–48, 52–64, 100–112, 116–128, 132–144, 149–161
  and 165–177. `channel` is the primary channel in the block.
- **Each channel of the block** must be enabled on the antenna. For example, 165 at 80 MHz
  usually answers `422`, because 169–177 are not permitted. A block with DFS channels obeys the
  `show_dfs_channels` setting of the antenna.
- On 2.4 GHz, `channel_width: 40` is accepted. The second channel is 4 above the primary channel,
  or 4 below when the channel above is not available. This width uses most of the band. hostapd
  falls back to 20 MHz when it sees adjacent Wi-Fi networks (20/40 coexistence), which is usual
  with many access points on. `radio.channel_width.reported` of
  `GET /access-point/{reservation_id}` is the width that the radio uses.
- `wifi_generation: 6` (802.11ax) is accepted where the antenna supports 802.11ax in AP mode. On
  5 GHz, the access point announces it together with 802.11ac.

### 2.3 Send it, then poll

The create is **asynchronous**. `POST /access-point/{reservation_id}` checks the request and
answers immediately. The access point starts in the background. Read the result with
`GET /access-point/{reservation_id}`.

1. Send `POST /access-point/{reservation_id}`. The answer is `202`, with
   `"state": "starting"` and `"active": false`. The body has the same schema as the answer
   of `GET /access-point/{reservation_id}`.
2. While `state` is `starting`, read `GET /access-point/{reservation_id}` every 1 s to
   2 s. During a start, this call answers immediately.
3. Stop at the first result (see [2.4](#24-handle-the-answer-and-the-outcome)).

A start usually takes about 0.5 s, thus the first read frequently shows the access point. If the
radio fails (for example, hostapd crashes), Wi-Lab rolls back the start and starts again, and
`state` stays `starting`. The server makes a maximum of 5 starts: 3 starts with 1 s
between them, then one start after a pause of 5 s, then the last start after a pause of 10 s.
**The API client does nothing during these starts.**

Time from the `202` to the result:

| Channel | Usual | Worst case |
|---|---|---|
| 2.4 GHz, and 5 GHz that is not DFS | 0.5 s to 6 s | about 80 s |
| 5 GHz DFS (52 to 144) | about 60 s (radar check) | about 7 minutes |

For one start, the server waits a maximum of 10 s for the access point (75 s on a DFS channel).

It is possible that you do not see each intermediate state: a state is what the server does at
the moment of the read. There is no percentage of progress, because the duration cannot be
calculated.

**Send only one create at a time for each reservation.** The same body again is safe
(see [2.5](#25-when-and-how-to-repeat)). A different body during a start answers `409 / 1008`.

### 2.4 Handle the answer and the outcome

**Answers of the `POST`:**

| Answer | Meaning |
|---|---|
| `202` | The server accepted the start. Also the answer to the same body while that start runs. Poll. |
| `200` | The same body on an access point that already runs with these settings. The body is the access point. The server restarted nothing. |
| `409 / 1008`, `409 / 1009`, `409 / 1012`, `422`, `404`, `401`, `503 / 1006` | The server started nothing. See [3.1](#31-what-to-do-with-each-answer). |

**Results of the polling (`GET /access-point/{reservation_id}`):**

| Answer | Meaning |
|---|---|
| `200`, `state: active` | The access point is up and DHCP runs. |
| `200`, `state: start_failed`, `error` | A startup error that is not a radio failure. `error.code` is `1013`, `error.stage` tells what failed, `error.message` is for display. The server rolled back the start. The reservation is **still valid**. `start_failed` stays until a new create, a `DELETE /access-point/{reservation_id}` or the end of the reservation. |
| `404`, `detail.reason: reservation_invalidated` | **All the starts failed.** The server quarantined the antenna and invalidated the reservation. |
| `404`, `detail.reason: reservation_expired` | The reservation expired. Also the answer when the reservation had too little time for the next start. |

**The `error` field.** The create answers `202` before the start runs. Thus the `POST` cannot
give a failure of the start: `error` in `GET /access-point/{reservation_id}` gives it. `error` is
always present. It is an object only with `state: start_failed`, and `null` in every other state.
It has the fields of the error envelope: `code`, `reason`, `message`, and also `stage`.

The values of `error.stage` are `hostapd` (for example, exit code 1), `interface`, `gateway`,
`dhcp`, `captive_portal`, `nat`, `internet_block`, `isolation` and `host_guard`. It is `null`
when the start ended with an unexpected error.

A `restoring_*` state never shows between `starting` and the result. The watchdog takes an access
point only after its start is complete.

The client action for each answer is in [3.1](#31-what-to-do-with-each-answer).

### 2.5 When and how to repeat

**No result of a create permits an automatic retry.** The server retries the radio failures
during the start ([2.3](#23-send-it-then-poll)). The API client never repeats a create because a
start failed. The full retry rules are in [3.1](#31-what-to-do-with-each-answer) to
[3.4](#34-polling-intervals-and-timeouts). These rules are specific to the create:

- **Use the same reservation ID again.** If you make a new reservation while you hold this one,
  this antenna stays reserved until the reservation expires.
- **After a lost answer, send the same create again, or poll.** The same body never starts a
  second access point: the answer is `202` while that start runs, and `200` when the access point
  runs.
- **A stop or a release during a start cancels the start.** `DELETE /access-point/{reservation_id}`
  cancels the start and keeps the reservation. `DELETE /reservations/{reservation_id}` cancels it
  and releases the reservation. Usually the two calls answer in some seconds, also during a long
  DFS start. If the rollback of the start takes more than 30 s, the stop answers `503 / 1006`:
  repeat it.
- **Other calls during a start** (Internet, QoS profile) answer `503 / 1006`. Wait for the result
  of the start first.

<a id="26-after-the-ap-is-running"></a>

### 2.6 After the access point runs

**Calls on the access point.** `PUT /access-point/{reservation_id}/internet` with
`{"enabled": true}` or `{"enabled": false}` sets the Internet access. The answer is the new state,
`{"enabled": ...}`, the same object as `internet` of `GET /access-point/{reservation_id}`. The
operation is idempotent. With `enabled: false` the open connections are cut too. The QoS profile
operations are in [QoS](qos.md). The answers `409 / 1007` (no access point runs), `409 / 1012`
(the last stop did not complete) and `503 / 1006` (the antenna is busy) are in
[3.1](#31-what-to-do-with-each-answer).

**`503 / 1006` (`device_busy`).** Each call on a reservation that needs the antenna waits a
maximum of **5 s** for a different operation on the same antenna. Such an operation is, for
example, a start (for its duration, see [2.3](#23-send-it-then-poll)) or a stop that the server
repeats. Then the call answers `503` with `detail.code: 1006` and `Retry-After: 2`. The server
changed nothing: send the same request again after `Retry-After`.

```json
HTTP/1.1 503 Service Unavailable
Retry-After: 2

{"detail": {"code": 1006, "reason": "device_busy",
            "message": "Another operation on this antenna still runs; repeat after Retry-After"}}
```

| Operation | Can it answer `503 / 1006`? |
|---|---|
| `GET /access-point/{reservation_id}` | Yes, but never during a start, `restoring_ap` or `restoring_dhcp`: then it answers immediately. |
| `DELETE /access-point/{reservation_id}`, Internet, QoS profile | Yes. |
| `POST /access-point/{reservation_id}` (create) | Only for the same body on an access point that already runs (its `200` case). A create that starts an access point answers `202` immediately. |
| `GET` and `DELETE /reservations/{reservation_id}`, `POST /reservations`, `GET /status`, `GET /antennas...` | Never. |

**Read the access point.** `GET /api/v2/access-point/{reservation_id}` returns the access point
in sections:

```json
{
  "interface": "wlx7419f8176286", "active": true, "state": "active",
  "reservation": {"expires_at": "2026-11-19T23:00:00Z", "expires_in": 3471},
  "restarts": {"ap": 0, "dhcp": 0, "last_at": null, "last_reason": null},
  "error": null,
  "radio": {
    "band": "5ghz", "channel": 36,
    "channel_width": {"requested": 80, "reported": 80},
    "wifi_generation": 5, "enable_generation_fallback": true, "enable_ht_vht_capab": true,
    "tx_power": {"requested_level": 4, "reported_level": 4, "reported_dbm": 20.0}
  },
  "wifi": {"ssid": "lab-test-01", "hidden": false,
           "security": {"encryption": "wpa2", "password": "testpass123"}},
  "ip": {"subnet": "192.168.120.0/24", "gateway": "192.168.120.1",
         "dhcp_range": {"start": "192.168.120.10", "end": "192.168.120.250"},
         "dns_server": "192.168.10.21"},
  "internet": {"enabled": true},
  "captive_portal": {"enabled": false, "url": null},
  "clients": [{"mac": "aa:bb:cc:dd:ee:01", "ip": "192.168.120.10"}]
}
```

| Section | Content |
|---|---|
| `reservation` | `expires_at` (UTC) and `expires_in` (seconds). Always present. |
| `restarts` | The repairs of the watchdog during the reservation (see below). Always present. |
| `error` | Set only with `state: start_failed` ([2.4](#24-handle-the-answer-and-the-outcome)). If not, `null`. |
| `radio` | Band, channel, channel width (`requested`, and `reported` by the radio), Wi-Fi generation, the two `enable_*` settings, TX power. `reported` is lower than `requested` when hostapd fell back to 20 MHz on 2.4 GHz. |
| `wifi` | SSID, hidden flag, `security` (encryption and password). The password is returned so that test devices can connect. |
| `ip` | Subnet, gateway, DHCP range and the DNS server that the access point announces to the clients. |
| `internet`, `captive_portal` | If NAT is enabled. If the portal is on, and its URL. |
| `clients` | The connected clients (`mac`, `ip`, and `captive_authorized` with a portal). The number of clients is the length of the list. |

While the access point is not up, or while the watchdog restores it, only `interface`, `active`,
`state`, `reservation`, `restarts` and `error` are set. The other sections are `null`.

**The watchdog and `state`.** The watchdog of Wi-Lab examines each access point about
every 5 seconds. If the access point failed, the watchdog restarts it with the same settings and
the same reservation. Each antenna has a repair budget (`watchdog:` in `config.yaml`; in the
example configuration, 3 restarts in 60 minutes). The next failure in that time quarantines the
antenna. `state` of `GET /access-point/{reservation_id}` is always present. It tells the state
of the access point now:

| `state` | `active` | Meaning | Client action |
|---|---|---|---|
| `active` | `true` | The access point is up. | Use it. |
| `reserved` | `false` | No access point on this reservation. | Send a create. |
| `starting` | `false` | A create runs ([2.3](#23-send-it-then-poll)). | Poll every 1 s to 2 s until the result. |
| `start_failed` | `false` | The last create failed, and the cause is not the radio. See `error` ([2.4](#24-handle-the-answer-and-the-outcome)). | Show the error. Send a new create, or `DELETE /access-point/{reservation_id}` to clear the state. |
| `restoring_ap` | `false` | The watchdog restarts the access point. The clients must connect again. | Poll. Do not send a create. |
| `restoring_dhcp` | `true` | The watchdog restarts only DHCP. The access point stays up. | Poll. Do not send a create. |
| `dhcp_failed` | `true` | The watchdog could not repair DHCP alone: a restart failed, or the DHCP repair budget is used. In 5 s the watchdog restarts the full access point (`restoring_ap`). | Poll. Do not send a create. |
| `restore_failed` | `false` | The restart of the access point failed, and the cause is not the radio (also a cleanup that failed one time). The access point is down. The watchdog tries again after 15 s, 30 s, 60 s, 120 s, then every 5 minutes while the reservation is valid. | Poll until `state` is `active`. Or send `DELETE /access-point/{reservation_id}` to stop the retries (the reservation stays valid). Or send a new create. |
| `stop_failed` | any | A `DELETE /access-point/{reservation_id}` answered `503 / 1012`. The access point is half stopped and the watchdog does not touch it. The usual cause: hostapd stays stuck in the kernel for some seconds after a driver firmware timeout. | Repeat `DELETE /access-point/{reservation_id}` after `Retry-After` (5 s). |

Only the stop that the owner sends sets `stop_failed`. The server retries a failed cleanup after
an expiry, a rollback or a release by itself, and `GET /status` shows it as `cleanup_failed`.

- A restart of the access point removes the traffic shaping, the QoS profile and the sign-ins of
  the captive portal. Apply the QoS profile again after a `restoring_ap` phase.
- **It is not necessary to poll `state` continuously.** A repair that starts and ends
  between two reads leaves `state` at `active`. But the `restarts` section counts the
  repairs of the full reservation. It never decreases, also when you create the access point
  again:

  ```json
  "restarts": {"ap": 1, "dhcp": 0, "last_at": "2026-11-25T22:40:12Z", "last_reason": "hostapd_not_running"}
  ```

  Read it before and after a test. If `restarts.ap` increased, the access point was down for a
  moment: the clients disconnected, and the QoS profile and the captive portal sign-ins were
  lost. It is possible that you must do the test again. `restarts.dhcp` counts the repairs of
  DHCP only, during which the access point stayed up. `last_reason` is `hostapd_not_running`,
  `hostapd_not_enabled`, `dnsmasq_not_running`, `dhcp_failed` or `network_check_failed`.
- If a restart fails because of the radio, or the repair budget is used, the server quarantines
  the antenna and invalidates the reservation **immediately**. There is no notification: the
  next call with the ID answers `404` with `reason: reservation_invalidated`. Reserve again
  (see [3.2](#32-radio-failures-such-as-a-hostapd-crash)).
- To stop the access point and keep the antenna, send `DELETE /access-point/{reservation_id}`.
  To finish, release the reservation.

### 2.7 Captive portal

With `"captive_portal": {"enabled": true}`, the access point holds each client that connects
behind a simple portal until the client signs in. Use it to examine how a device detects a
captive network. Without the flag, nothing changes.

Until the client signs in:

- The access point answers the DNS queries with the gateway address. Thus the connectivity
  checks of the client reach the portal, also when `internet.enabled` is `false`.
- HTTP requests on port 80, to any host, are redirected (`302`) to the portal page,
  `http://<gateway>:8081/`. The port is `captive_portal_port` in the server configuration.
  `captive_portal.url` gives the address.
- All other forwarded traffic, HTTPS included, is rejected.

The page has the title **WiLab Captive Portal**. It shows the SSID, the band and the channel, the
subnet, the gateway, the DHCP range, the IP and MAC address of the client, the Internet setting
of the access point, and the expiry. Its **Sign in** button releases only the client that pushed
it. Wi-Lab identifies the client by its MAC and IP address. The other clients stay on the
portal. There is no API to sign a client in.

After the sign-in, the client uses the DNS server from the configuration and the Internet
setting of the access point: with `internet.enabled: false` it stays offline.
`GET /access-point/{reservation_id}` reports `captive_portal.enabled`, `captive_portal.url` and,
for each client, `captive_authorized`.

Notes:

- The clients find the portal through their HTTP connectivity checks. Wi-Lab does not announce
  the portal with DHCP option 114 (RFC 8910) and does not intercept HTTPS.
- A client that gets a new IP address, or changes its MAC address, must sign in again. The
  sign-ins are removed when the access point stops, when the reservation ends, or when the
  watchdog restarts the access point.
- The portal listens on `captive_portal_port` (8081 in the example configuration). dnsmasq
  answers DNS on port 53. The two listen only on the gateway address of the access point. Each
  access point has its own gateway address, thus many captive access points can run at the same
  time.

### 2.8 Service health: `degraded` and quarantined antennas

To know if each antenna is usable, the API client must read `GET /api/v2/status`. Poll it every
10 s to 30 s and show the result to the user.

`service` is the state of Wi-Lab:

| Field | Value | Meaning |
|---|---|---|
| `health` | `good` | All health checks are satisfactory. |
| `health` | `degraded` | `degraded_reasons` has a minimum of one entry. |
| `degraded_reasons` | list | Why `health` is `degraded`. Empty when `good`. |
| `free_antennas` | `N` | The antennas that a reservation can get now: not reserved, not quarantined, not held by a failed cleanup. With `0`, a reserve answers `409 / 1005`, `503 / 1002` or `503 / 1003`. |
| `restart_required` | `null` or object | Security updates on the host that need a restart of Wi-Lab or a reboot. Wi-Lab never does the restart by itself. It does not make `health` `degraded`. Always present. |

`free_antennas` is a hint for a dashboard or a queue. To get an antenna, reserve it
(`POST /api/v2/reservations`): a different API client can take the last free antenna before you.

Each entry of `degraded_reasons` has a stable `code`, the `interface` that it is about (`null`
for the full service) and a `message` for display. `GET /api/v2/antennas` gives the state of each
antenna, the same `free_antennas`, and `reservation_policy`:

```json
GET /api/v2/status
{
  "version": "4.0.0",
  "started_at": "2026-11-19T08:00:00Z",
  "uptime_seconds": 50400,
  "service": {
    "health": "degraded",
    "free_antennas": 0,
    "degraded_reasons": [
      {"code": "antenna_quarantined", "interface": "wlx7419f8176286",
       "message": "Antenna quarantined (unavailable)"}
    ],
    "restart_required": null
  },
  "checked_at": "2026-11-19T22:51:00Z",
  "check_interval_seconds": 10,
  "checks": {"...": "the detail of every check"}
}

GET /api/v2/antennas
{
  "free_antennas": 0,
  "reservation_policy": {"min_seconds": 60, "max_seconds": 86400, "allow_unlimited": false},
  "antennas": [
    {"interface": "wlx7419f8176286", "display_name": "antenna-1", "state": "unavailable",
     "reservation": null, "reserved_seconds": 0},
    {"interface": "wlx7419f817651c", "display_name": "antenna-2", "state": "active",
     "reservation": {"reservation_id": "a1b2c3d4", "expires_at": "2026-11-19T23:00:00Z",
                     "expires_in": 540, "api_client_ip": "192.168.10.100"},
     "reserved_seconds": 5400}
  ]
}
```

The codes of `degraded_reasons`, with their meaning and the client action, are in
[Error codes](error-codes.md#servicedegraded_reasons-codes-get-status).

The server refreshes the checks that run host commands every 10 s in the background. Thus a
problem can take 10 s to show. `checks` of `GET /api/v2/status` has the detail of each check
(processes, NAT rules, upstream link, OS updates, stuck commands, stalled loops, time of the last
check). It is for operators and monitoring views. An API client needs only `service`.

- Each antenna has `state`: one value that tells what occurs on the antenna. The values are in
  the table below. The first value that applies is the state.
- Each antenna has `reservation`. It is `null` when no reservation holds the antenna. If not, it
  is `{reservation_id, expires_at, expires_in, api_client_ip}`. `expires_at` and `expires_in`
  are `null` for an unlimited reservation. `api_client_ip` is the IP address of the API client
  that made the reservation, as the server saw it. Behind a proxy, it is the address of the proxy.
- **Warning:** every API client with the token can read the `reservation_id` of each antenna. With
  it, an API client can read, change or stop the access point of a different API client. Do not
  use the `reservation_id` of a reservation that you did not make.
- Each antenna has `reserved_seconds`: the real time that reservations held it since the service
  started. The current reservation counts until now, the others until they ended. The requested
  duration does not count: a reservation of one hour released after 10 minutes adds 600 s.
- `GET /api/v2/status` has `started_at` and `uptime_seconds`: when the service started, and the
  seconds since then. A restart of the service sets both, and `reserved_seconds`, to zero.
- Every field of an antenna is always present.
- Only `state: free` means that a reservation can get the antenna. `free_antennas` is the number
  of antennas with `state: free`. A quarantined antenna has `reservation: null` but it is not
  free.

| `state` | Meaning | Action |
|---|---|---|
| `unavailable` | Quarantined. No USB reset runs. Wi-Lab examines the antenna again after 30 s, then at longer intervals, to a maximum of 15 minutes. | Tell an operator if it stays. |
| `recovering` | Quarantined. Wi-Lab resets the antenna and examines it. | Wait. The antenna can come back without help. |
| `cleaning_up` | The cleanup after a release or an expiry failed. Wi-Lab holds the antenna and repeats the cleanup (5 s, 15 s, 60 s, then every 5 minutes). | Wait. |
| `stop_failed` | The stop of the owner did not complete. | Owner: repeat `DELETE /api/v2/access-point/{reservation_id}`. |
| `starting` | A create runs. | Owner: poll `GET /api/v2/access-point/{reservation_id}`. |
| `start_failed` | The create failed for a reason that is not the radio. The reservation is valid. | Owner: read `error` in `GET /api/v2/access-point/{reservation_id}`. |
| `restoring_ap`, `restoring_dhcp` | The watchdog repairs the access point. | Owner: wait. Do not send a create. |
| `dhcp_failed` | The repair of DHCP failed. In 5 s the watchdog restarts the full access point. | Owner: wait. |
| `restore_failed` | The restart failed. The watchdog tries again with a backoff. | Owner: wait, or stop the access point. |
| `active` | The access point runs. | Use it. |
| `reserved` | A reservation holds the antenna. No access point runs. | Owner: send a create. |
| `free` | No reservation holds the antenna and it is not quarantined. | Reserve it. |

The values from `stop_failed` to `reserved` are also the values of `state` in
`GET /api/v2/access-point/{reservation_id}`. They have the same meaning.

- An API client learns that *its* antenna is quarantined in one way only. Each call with the
  reservation ID, the polling of a create included, answers `404` with
  `detail.reason: reservation_invalidated`. Discard the ID and reserve again.
- A new reservation skips the quarantined antennas while a different antenna is free. When no
  antenna can be given because of a quarantine, the reserve answers `503 / 1002` (a recovery
  runs) or `503 / 1003` (no recovery runs).

## 3. Sequence diagram

The diagram shows the full flow of an API client, from the reservation to the release, with each
answer that the API client must handle. The same answers, with one action each, are in
[3.1](#31-what-to-do-with-each-answer). `id` is the `reservation_id`. Each call has the header
`Authorization: Bearer <token>`. A `401` means a wrong token: correct it, never retry. Phases 4
and 5 are optional. The release (phase 6) also stops the access point.

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant W as Wi-Lab API

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 0 - before the reservation (optional, no reservation necessary)
    C->>W: GET /antennas
    W-->>C: free_antennas, reservation_policy, antennas[] (state, reservation)
    Note over C: allow_unlimited tells if duration_seconds 0 is accepted.<br/>The server gives only an antenna with state free.
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 1 - reserve an antenna
    loop Until 200, or until the API client stops
        Note over C: Make a new Idempotency-Key one time, before the loop.<br/>Each repeat in the loop uses the same key
        C->>W: POST /reservations, header Idempotency-Key {duration_seconds, interface (or null)}
        alt 200
            W-->>C: reservation_id, interface, display_name, expires_at, expires_in
            Note over C: Keep id and interface. Go out of the loop
        else lost answer (timeout, connection closed)
            Note over C: Send the same body with the same key.<br/>The server never reserves a second antenna for one key
        else 409 / 1005 all antennas reserved (with interface: that antenna)
            W-->>C: next_available_at, next_available_in (null if no release is scheduled)
            Note over C: Automatic retry permitted: wait next_available_in<br/>(or a backoff of 10 s to 60 s when null), then repeat
        else 503 / 1002 + Retry-After 10
            W-->>C: an antenna is in recovery, no antenna can be given now
            Note over C: Automatic retry permitted: wait Retry-After, then repeat
        else 503 / 1006 + Retry-After 2
            W-->>C: a request with the same key still runs
            Note over C: Automatic retry permitted: wait Retry-After, then repeat with the same key
        else 409 / 1014
            W-->>C: the key has a different body, or its reservation ended (ended_reason)
            Note over C: No retry with this key. A new reservation needs a new key
        else 503 / 1003
            W-->>C: no antenna found or usable, no recovery runs
            Note over C: Immediately after a service start: wait for the discovery (30 s maximum),<br/>read GET /status, then retry. With interface: that antenna is quarantined,<br/>reserve without interface. In other cases, stop and tell an operator
        else 422
            W-->>C: duration out of the limits, 0 while unlimited is off, or unknown interface
            Note over C: Correct the body. Never repeat the same body
        end
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 2 - read what the antenna can use (no reservation necessary)
    C->>W: GET /antennas/{interface}/capabilities
    alt 200
        W-->>C: encryptions, bands: wifi_generations (widths) and channels (widths)
        Note over C: Build the body: band, then generation, then width,<br/>then a channel whose channel_widths contains that width.<br/>wpa1 only with wifi_generation 4 at 20 MHz
    else 503
        W-->>C: the radio cannot be read now (unplugged, in a reset)
        Note over C: Repeat after 5 s, or create with the defaults (20 MHz, 802.11n)
    else 404
        W-->>C: no managed antenna has this interface
        Note over C: Not expected with the interface of a reservation: reserve again
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 3 - create the access point (asynchronous: POST, then poll GET)
    C->>W: POST /access-point/{id} {radio, wifi, internet, captive_portal}
    alt 202 state starting
        W-->>C: accepted, same schema as GET /access-point/{id}
        Note over W: In the background: prepares the radio, starts hostapd, waits for the access point<br/>(10 s, 75 s on DFS), gateway, DHCP, NAT, isolation. Radio failure: a maximum of<br/>3 starts 1 s apart, then one after 5 s, then one after 10 s
        loop every 1 s to 2 s while state is starting
            C->>W: GET /access-point/{id}
            alt state starting
                W-->>C: the start runs (immediate answer)
            else state active
                W-->>C: the access point
                Note over C: Done. Go out of the loop
            else state start_failed + error
                W-->>C: error.code 1013, error.stage, error.message, reservation still valid
                Note over C: No automatic retry. Show the message.<br/>Send a new create, or release the id
            else 404 reason reservation_invalidated
                W-->>C: all starts failed, antenna quarantined
                Note over C: Do NOT release the id. Reserve again (phase 1)
            else 404 reason reservation_expired
                W-->>C: expired, or too little time for the next start
                Note over C: Reserve again if necessary
            end
        end
    else 200
        W-->>C: the same body on an access point that already runs with it: the access point
        Note over C: Done
    else 422
        W-->>C: the message starts with the field path (radio.channel: ..., wifi.security.password: ...)
        Note over C: Correct that field. Never repeat the same body
    else 409 / 1008 access_point_already_active
        W-->>C: an access point with other settings runs or starts
        Note over C: Read it with GET /access-point/{id}, or DELETE /access-point/{id} first
    else 409 / 1012 stop_incomplete
        W-->>C: the last DELETE /access-point/{id} did not complete
        Note over C: Repeat DELETE /access-point/{id} until 200, then the create
    else 409 / 1009 restoration_in_progress
        W-->>C: the watchdog repairs this access point
        Note over C: Do not create. Poll GET /access-point/{id} until state is active or reserved
    else 404
        W-->>C: the reservation id is no longer valid, detail.reason gives the cause
        Note over C: invalidated or expired: reserve again. released or not_found: stop
    else lost answer (timeout, connection closed)
        Note over C: Send the SAME create again, or poll GET /access-point/{id}:<br/>the same body never starts a second access point
    end
    Note over C,W: DELETE /access-point/{id} or DELETE /reservations/{id} during starting cancels the start
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 4 - while the access point is in use
    par Owner polls its access point (every 5 s to 30 s)
        C->>W: GET /access-point/{id}
        alt 200, state active
            W-->>C: active, radio, wifi, ip, internet, captive_portal, clients, reservation, restarts
        else 200, state restoring_ap
            W-->>C: active false, sections null: the watchdog restarts the access point
            Note over C: Poll. The clients must connect again. Then apply the QoS profile again
        else 200, state restoring_dhcp or dhcp_failed
            W-->>C: the watchdog repairs DHCP, or restarts the access point in 5 s
            Note over C: Poll
        else 200, state restore_failed
            W-->>C: access point down, the watchdog retries (15 s, 30 s, 60 s, 120 s, then every 5 min)
            Note over C: Poll, or DELETE /access-point/{id} to stop the retries, or create again
        else 200, state stop_failed
            W-->>C: the last stop did not complete
            Note over C: Repeat DELETE /access-point/{id} (phase 5)
        else 503 / 1006 + Retry-After 2
            W-->>C: a different operation holds the antenna, nothing changed
            Note over C: Automatic retry permitted after Retry-After
        else 404
            W-->>C: expired, released or invalidated (quarantine)
            Note over C: The access point is gone. Reserve again if necessary
        end
    and Any API client polls the service (every 10 s to 30 s)
        C->>W: GET /status
        W-->>C: service {health, free_antennas, degraded_reasons, restart_required}, checks
        Note over C: Show degraded with the antenna of each reason
    end
    opt Change the access point
        C->>W: PUT /access-point/{id}/internet, POST or DELETE /reservations/{id}/qos/profile
        alt 200
            W-->>C: applied
        else 409 / 1007
            W-->>C: no access point runs on this reservation
            Note over C: Create the access point first
        else 409 / 1012
            W-->>C: the last stop did not complete
            Note over C: Repeat DELETE /access-point/{id} until 200
        else 503 / 1006 + Retry-After 2
            W-->>C: antenna busy, nothing changed
            Note over C: Automatic retry permitted after Retry-After
        else 404
            W-->>C: the reservation id is no longer valid
        end
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 5 - stop the access point and keep the reservation (optional)
    loop Until 200, 409 / 1007 or 404
        C->>W: DELETE /access-point/{id}
        alt 200
            W-->>C: stopped (also stops the retries of restore_failed, clears start_failed)
        else 409 / 1007
            W-->>C: no access point runs: nothing to do
        else 503 / 1006 + Retry-After 2
            W-->>C: antenna busy, nothing changed
            Note over C: Automatic retry permitted after Retry-After
        else 503 / 1012 + Retry-After 5
            W-->>C: the stop did not complete after 15 s of server retries, state stop_failed
            Note over C: Automatic retry permitted: repeat the DELETE after Retry-After.<br/>The watchdog does not touch the half-stopped access point
        else 404
            W-->>C: the reservation ended (the server stopped the access point with it)
        end
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 6 - release (also stops the access point), or let the reservation expire
    C->>W: DELETE /reservations/{id}
    alt 200
        W-->>C: released (always, also if the cleanup failed: then the server<br/>keeps the antenna out of the pool and repeats the cleanup)
    else 404
        W-->>C: already expired, released or invalidated
        Note over C: Nothing to do
    end
    Note over W: At expires_at Wi-Lab stops the access point and frees the antenna without a call.<br/>A create or a restart of the access point never extends the reservation
    end
```

### 3.1 What to do with each answer

Sections 3.1 to 3.4 are **the retry rules** of the API. The six rules:

1. **Retry automatically only an answer that has a `Retry-After` header.** These are `503` with
   code `1002`, `1006` or `1012`. Send the same request again after that number of seconds.
2. **`409 / 1005` is ordinary contention.** Wait `detail.next_available_in`, or use a backoff.
3. **Do not retry** a `401`, `403`, `422`, `500`, `503 / 1003` or a different `409`. Correct the
   request or the state first.
4. **The server retries the radio failures itself** during a create. The API client never repeats
   a create because a start failed ([3.2](#32-radio-failures-such-as-a-hostapd-crash)).
5. **A lost answer is not an answer of the server.** What to do depends on the operation
   ([3.3](#33-what-to-do-after-a-lost-answer)).
6. **Poll at the recommended intervals** ([3.4](#34-polling-intervals-and-timeouts)).

Each answer leads to one of these six actions:

| Action | Meaning |
|---|---|
| **DONE** | Success. Continue. |
| **WAIT** | The server works on it. Send nothing that changes the access point. Read `GET /access-point/{reservation_id}` again at the polling interval. |
| **REPEAT** | Send the **same** request again (same ID, same body) after the given time. Automatic retries are permitted only here. |
| **FIX** | The request or the state is wrong. Change it. Never send the same request again. |
| **RESERVE AGAIN** | The reservation ID is no longer valid. Stop its use, **do not release it**, and reserve again (`POST /reservations`) if you still need an access point. It is possible that you get a different antenna. |
| **STOP** | A problem that the API client cannot solve. Show `detail.message`, read `GET /status`, and tell an operator. No automatic retry. |

The server sets no limit on the number of repeats. The column **Maximum** is a recommendation
for the API client: after it, change to **STOP**. The meaning of each code is in
[Error codes](error-codes.md).

**Answers of all operations:**

| Operation | Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|---|
| All | `401` | FIX | — | — | The token is missing or wrong. |
| All | `500` | STOP | — | — | Unexpected server error. On `PUT .../internet`: the firewall rules were not applied and the state did not change. |
| All with a `reservation_id` | `404`, `reason: reservation_invalidated` or `reservation_expired` | RESERVE AGAIN | — | — | The antenna was quarantined, or the reservation expired. On a release: DONE. |
| All with a `reservation_id` | `404`, `reason: reservation_released` or `reservation_not_found` | DONE | — | — | The reservation was released (by you or by an operator), or the ID was never valid, or it ended more than one hour ago. There is nothing to release. |
| `GET` and `DELETE /access-point/{reservation_id}`, Internet, QoS profile | `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | A different operation holds the antenna. Nothing changed. If `GET /access-point/{reservation_id}` shows `starting` or `restoring_ap`, wait until `state` is `active` or `reserved` first, then repeat. |
| Operations with a body | `422` | FIX | — | — | The message starts with the path of the refused field, for example `radio.channel_width: ...`. |

**`POST /reservations` (reserve):**

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `200` | DONE | — | — | Keep `reservation_id` and `interface`. After a lost answer, the same key gives the same reservation again. |
| `409 / 1005` | REPEAT | `next_available_in` seconds. If it is `null`: a backoff of 10 s to 60 s. | The time that your test can wait | All antennas are reserved (with `interface`: that antenna). An antenna whose cleanup failed counts as reserved until the next cleanup of the server. `next_available_in` is an estimate. It is `null` when no release is scheduled (unlimited reservations). Repeat with the same key. |
| `409 / 1014` | FIX | — | — | The `Idempotency-Key` was used with a different body (`detail.ended_reason: null`), or its reservation ended (`detail.ended_reason` is `reservation_released`, `reservation_expired` or `reservation_invalidated`). A new reservation needs a new key. |
| `503 / 1002` + `Retry-After: 10` | REPEAT | `Retry-After` (10 s) | 60 times (10 minutes) | An antenna is in recovery (USB reset). `Retry-After` is a polling interval, not a promise. Repeat with the same key. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | A request with the same key still runs after 10 s. Repeat with the same key. |
| `503 / 1003` | STOP | — | — | No antenna is usable and no recovery runs. Exception 1: immediately after a service start, wait a maximum of 30 s for the discovery, read `GET /status`, then reserve one time more. Exception 2: with `interface`, that antenna is quarantined: reserve without `interface`. |
| `422` | FIX | — | — | `duration_seconds` is out of the limits, or `0` while unlimited reservations are off, or `interface` is not a managed antenna. |

**`GET /antennas/{interface}/capabilities`:**

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `503` (no `Retry-After`) | REPEAT | 5 s | 3 times | The radio cannot be read now (unplugged or in a reset). Alternative: create with the defaults (20 MHz, 802.11n). |
| `404` | FIX | — | — | No managed antenna has this interface. If the interface came from your reservation, reserve again. |

**`POST /access-point/{reservation_id}` (create):**

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `202` | WAIT | — | — | Poll `GET /access-point/{reservation_id}` every 1 s to 2 s (table below). |
| `200` | DONE | — | — | The same body on an access point that already runs with it. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | Only for the same body on an access point that runs. Nothing changed. |
| `409 / 1008` | FIX | — | — | An access point with **different** settings runs or starts. Read it with `GET /access-point/{reservation_id}`. To replace it, send `DELETE /access-point/{reservation_id}` first. |
| `409 / 1012` | FIX | — | — | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`, then send the create again. |
| `409 / 1009` | WAIT | — | — | The watchdog repairs the access point. Poll until `state` is `active` or `reserved`. Then create only if `state` is `reserved`. |

**`GET /access-point/{reservation_id}` (read, poll):**

| Answer | Action | Notes |
|---|---|---|
| `200`, `state: active` | DONE | The access point is up. |
| `200`, `state: reserved` | DONE | No access point on this reservation. Send a create if you need one. |
| `200`, `state: starting` | WAIT | Read again in 1 s to 2 s. For the maximum time, see [2.3](#23-send-it-then-poll). |
| `200`, `state: start_failed` | STOP | The failure is not a radio failure (`error.code` `1013`, `error.stage`, `error.message`). The reservation is still valid. Do not retry automatically. A new create starts again. Release the ID if you stop. |
| `200`, `restoring_ap`, `restoring_dhcp`, `dhcp_failed` | WAIT | The watchdog repairs the access point. Read again in 1 s to 2 s. After `restoring_ap`, the clients connect again and you must apply the QoS profile again. |
| `200`, `restore_failed` | WAIT | The access point is down and the watchdog retries. Alternatives: `DELETE /access-point/{reservation_id}`, or a new create. |
| `200`, `stop_failed` | FIX | Repeat the `DELETE /access-point/{reservation_id}` that answered `503 / 1012`. |

**`DELETE /access-point/{reservation_id}` (stop):**

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `200` | DONE | — | — | The access point is stopped, or the start is cancelled, or `start_failed` is cleared. The reservation stays. |
| `409 / 1007` | DONE | — | — | No access point runs. Also the usual end of a stop that first answered `503 / 1006`. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | The antenna is busy, or the rollback of a cancelled start took more than 30 s. Repeat until `200` or `409 / 1007`: the two mean "stopped". |
| `503 / 1012` + `Retry-After: 5` | REPEAT | `Retry-After` (5 s) | 12 times (60 s) | The stop did not complete. The server repeated it every 2 s for 15 s before this answer (hostapd stuck in the kernel). Rare. Repeat until `200`. After the maximum, release the reservation: the release always answers `200` and the server continues the cleanup. |

**Internet (`PUT .../internet`) and QoS profile:**

| Operation | Answer | Action | Notes |
|---|---|---|---|
| Internet, QoS profile | `200` | DONE | For Internet, the answer is the new state `{"enabled": ...}`. |
| Internet | `422` | FIX | The body is not `{"enabled": true}` or `{"enabled": false}` (a JSON boolean, no other field). |
| Internet, QoS profile | `409 / 1007` | FIX | No access point runs. Create it first. |
| Internet, QoS profile | `409 / 1012` | FIX | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`. |
| Start a QoS profile | `409 / 1010` | FIX | A profile already runs. Stop it first. |
| Stop a QoS profile | `409 / 1011` | DONE | No profile runs. |
| Start a QoS profile | `422` | FIX | Also an unknown `profile_id`. |

**`DELETE /reservations/{reservation_id}` (release):**

| Answer | Action | Notes |
|---|---|---|
| `200` | DONE | Always, also if the cleanup failed: then the server keeps the antenna out of the pool and repeats the cleanup. |
| `404` (each reason) | DONE | There is nothing to release. |

### 3.2 Radio failures (such as a hostapd crash)

The API client does not need to know **why** the radio failed (hostapd crash, driver firmware
timeout, unplugged adapter). The answer is sufficient. There are two cases. The first is much
more frequent.

1. **The server absorbs the failure: WAIT.** During a create, Wi-Lab starts the access point
   again by itself: a maximum of 3 starts 1 s apart, then one after 5 s, then one after 10 s. The
   polling shows `starting` for a longer time, then the access point. The watchdog does the same
   for an access point that runs: `GET /access-point/{reservation_id}` shows `restoring_ap`, then
   `state: active`, and `restarts.ap` increases.
2. **The server invalidates the reservation: RESERVE AGAIN.** This occurs when all the starts of
   the create failed, or when a restart by the watchdog fails because of the radio, or when the
   repair budget of the antenna is used. The next call with the ID answers `404` with
   `detail.reason: reservation_invalidated`. The antenna is quarantined (`state` `recovering` or
   `unavailable` in `GET /antennas`). Do not release the ID. A new reservation gets a different antenna.

An API client that obeys the tables in 3.1 handles the two cases without special code for
crashes.

### 3.3 What to do after a lost answer

A lost answer is a transport timeout or a closed connection: the API client does not know if the
server did the operation. Only `POST /reservations` needs a key (the header `Idempotency-Key`) for a safe
repeat. The other operations are safe to repeat without a key.

| Operation | After a lost answer | How to know the result |
|---|---|---|
| All `GET` operations | Repeat immediately. A `GET` changes nothing. | — |
| `POST /reservations` | Send the same body again, **with the same `Idempotency-Key`**. Never make a new key for a repeat. See [1.1](#11-the-idempotency-key). | `200`: the reservation. If the first request reserved an antenna, it is the same `reservation_id`: the server does not reserve a second antenna. If the first request did not arrive, the server reserves now. `409 / 1014` with an `ended_reason`: the first request reserved an antenna, and that reservation ended. |
| `POST /access-point/{reservation_id}` | Send the same body again, or poll `GET /access-point/{reservation_id}`. | `202`: the start runs. `200`: the access point runs. The same body never starts a second access point. If the poll shows `state: reserved`, the request did not arrive: send it again. |
| `DELETE /access-point/{reservation_id}` | Repeat. | `200` or `409 / 1007`: stopped. `409 / 1007` means that the first request stopped the access point. |
| `DELETE /reservations/{reservation_id}` | Repeat. | `200` or `404`: released. `404` with `reservation_released` means that the first request released it. |
| `PUT .../internet` | Repeat. The operation is idempotent. | `internet.enabled` of `GET /access-point/{reservation_id}`. |
| Start a QoS profile | Repeat. | `409 / 1010` means that a profile runs: read `GET /reservations/{reservation_id}/qos/profile`. |
| Stop a QoS profile | Repeat. | `409 / 1011` means that no profile runs: done. |

- Repeat a maximum of 3 times, with 2 s between the repeats. Then stop and examine the connection
  to the server. For a reservation, keep the key: when the connection is back, repeat with the
  same key.
- If you make a new key for the repeat of a reservation, the first reservation stays until it
  expires. An **unlimited** reservation then stays until an operator releases it.

### 3.4 Polling intervals and timeouts

**Polling intervals:**

| What | Interval | Until |
|---|---|---|
| `GET /access-point/{reservation_id}` during a start (`starting`) | 1 s to 2 s | A result ([2.4](#24-handle-the-answer-and-the-outcome)). Usual: 0.5 s to 6 s. Worst case: about 80 s, or about 7 minutes on a DFS channel. |
| `GET /access-point/{reservation_id}` during a repair (`restoring_ap`, `restoring_dhcp`, `dhcp_failed`, `restore_failed`) | 1 s to 2 s | `state` is `active` or `reserved`, or the answer is `404`. |
| `GET /access-point/{reservation_id}` while the access point is in use | 5 s to 30 s | The end of the test. Or read `restarts` before and after the test only. |
| `GET /status` | 10 s to 30 s | Always. The server refreshes its checks every 10 s (`check_interval_seconds`). |

`GET /status` runs no host command and answers immediately. Do not poll faster than 1 s.

**Waits that the server gives:**

| Answer | Wait |
|---|---|
| `503 / 1006` | `Retry-After: 2` |
| `503 / 1012` (stop) | `Retry-After: 5` |
| `503 / 1002` (reserve) | `Retry-After: 10` |
| `503 / 1006` (reserve, the same key runs) | `Retry-After: 2` |
| `409 / 1005` (reserve) | `detail.next_available_in` seconds, or a backoff of 10 s to 60 s when it is `null` |

Always read the `Retry-After` header: do not write these numbers in the code of the API client.

**HTTP timeout of the API client.** Use 30 s for each request, and 60 s for the stop and the
release.

| Operation | The longest time before the server answers |
|---|---|
| `GET /status`, `GET /antennas...`, `GET /reservations/{reservation_id}` | Immediate: these calls do not wait for an antenna. |
| `POST /reservations` | Immediate. While a request with the same `Idempotency-Key` runs: a wait of 10 s (then `503 / 1006`). |
| `POST /access-point/{reservation_id}` | Immediate (`202`). In its `200` case: a wait of 5 s for the antenna. |
| `GET /access-point/{reservation_id}`, Internet, QoS profile | A wait of 5 s for the antenna (then `503 / 1006`), plus the operation. |
| `DELETE /access-point/{reservation_id}` | 30 s when it cancels a start (then `503 / 1006`). 15 s or more when the server repeats a stop that did not complete (then `503 / 1012`). |
| `DELETE /reservations/{reservation_id}` | Usually less than 2 s. 30 s or more when it cancels a start or when the cleanup is slow. |

## 4. Reference client logic

```python
def send(call):
    """Send a request. Repeat it only for an answer that has a Retry-After header."""
    for _ in range(30):
        r = call()
        if r.status_code == 503 and "Retry-After" in r.headers:
            sleep(int(r.headers["Retry-After"]))
            continue
        return r
    raise GiveUp(r.status_code, r.json())


def reserve(api, duration_seconds, interface=None):
    # One key for this reservation. Each repeat below uses the same key.
    body = {"duration_seconds": duration_seconds, "interface": interface}
    key = {"Idempotency-Key": str(uuid.uuid4())}
    for _ in range(3):
        try:
            r = send(lambda: api.post("/reservations", json=body, headers=key, timeout=30))
            break
        except TransportError:
            sleep(2)  # Lost answer: the same key never reserves a second antenna.
    else:
        raise GiveUp("no answer")
    if r.status_code != 200:
        raise ReserveFailed(r.status_code, r.json())  # 409 / 1005: wait; 1014, 422: fix.
    return r.json()


def create_ap(api, reservation_id, body):
    url = f"/access-point/{reservation_id}"
    try:
        r = send(lambda: api.post(url, json=body, timeout=30))
    except TransportError:
        # Lost answer. The same body never starts a second access point.
        r = send(lambda: api.post(url, json=body, timeout=30))
    if r.status_code not in (200, 202):
        raise CreateFailed(r.status_code, r.json())  # 422, 409, 404: no automatic retry.
    access_point = r.json()
    while access_point["state"] == "starting":
        sleep(1.5)
        r = send(lambda: api.get(url, timeout=30))
        if r.status_code == 404:
            reason = r.json()["detail"]["reason"]
            if reason in ("reservation_invalidated", "reservation_expired"):
                raise ReserveAgain(reason)  # Do not release this ID.
            raise ReservationGone(reason)
        access_point = r.json()
    if access_point["state"] == "start_failed":
        raise CreateFailed(access_point["error"])  # Reservation still valid; no automatic retry.
    return access_point  # state active
```

## 5. What happens on the server

The API client sees only the result. This section helps you to understand it. The details and
the diagrams are in [Architecture](architecture.md).

- **Radio failures.** These are a hostapd crash (segfault), a beacon that is rejected during the
  interface setup, a timeout during the preparation of the radio, an antenna that disappears, and
  an access point that does not get to the `ENABLED` state in time. The server retries them
  during the start (a maximum of 5 starts). If all starts fail, the server quarantines the
  antenna and invalidates the reservation (polling: `404`, `reservation_invalidated`).
- **Other failures.** Examples are hostapd that exits with code 1, and an error of the gateway,
  of DHCP or of the captive portal. The server rolls back the start and shows
  `state: start_failed` with `error` (`code` 1013, `stage`). They are not radio failures
  and do not invalidate the reservation.
- **Rollback that fails.** If Wi-Lab cannot roll back a failed start, it quarantines the antenna
  and invalidates the reservation immediately (polling: `404`, `reservation_invalidated`). There
  are no more starts.
- **Too little time.** If the reservation expires before the next start can complete, the server
  ends the reservation (polling: `404`, `reservation_expired`).
- **Quarantine and USB recovery.** Wi-Lab can reset a quarantined USB antenna automatically in
  the background. Until Wi-Lab examines it with success, the antenna is `recovering` and cannot
  be reserved. The other antennas stay available. See
  [Architecture](architecture.md#8-quarantine-and-automatic-usb-recovery) and the
  [manual recovery procedure](architecture.md#82-manual-recovery).

## 6. Swagger UI and the OpenAPI schema

The API reference is generated from the code. It has the schema, the answers and the examples of
each operation, and the same error tables and retry rules as this guide.

| Address | Content |
|---|---|
| `http://<host>:8080/docs` | Swagger UI. It can send requests. |
| `http://<host>:8080/redoc` | ReDoc. The same contract, read only. |
| `http://<host>:8080/openapi.json` | The OpenAPI schema, for client generators. |

`8080` is `api_port` of the example configuration.

To send requests from Swagger UI:

1. Open `http://<host>:8080/docs`.
2. Click **Authorize** (top right).
3. Enter the `auth_token` of `config.yaml`.
4. Open an operation, click **Try it out**, then **Execute**.

- **The token is masked.** After **Execute**, the cURL box of Swagger UI shows `********` in
  place of the values of `Authorization` and `X-Confirm-Password`. The request that Swagger UI
  sends has the correct values. If you copy the cURL command, put the token back.
- **Operation IDs are stable names.** Each operation has an explicit `operationId`, for example
  `create_reservation`, `create_access_point`, `get_access_point`, `stop_access_point` and
  `release_reservation`. A client generator such as openapi-generator uses them as method names.
- **One error type.** The schema has the components `ErrorResponse` and `ErrorDetail` for all
  errors. Thus a generated client gets one error type.
- **Examples.** Each operation has examples of its answers under **Responses → Examples**. The
  create also has examples of its body (WPA2, Wi-Fi 5 at 80 MHz, Wi-Fi 6 only, legacy WPA,
  captive portal).
