# API client guide (4.2.0)

This guide is for developers who write a Wi-Lab API client. It tells you which operations to
call, in which sequence, which answers to expect, and when you can repeat a request.

- **Part A** ([1](#1-before-you-start) to [6](#6-while-the-access-point-runs)) is the simple
  path: three tasks, each with its procedure. A simple API client needs only part A and the
  answer tables of [10](#10-what-to-do-with-each-answer).
- **Part B** ([7](#7-the-reservation-in-detail) to [17](#17-swagger-ui-and-the-openapi-schema))
  has all the rules and the special cases.

| If you look for | Read |
|---|---|
| The steps of a simple API client | Part A: [1](#1-before-you-start) to [6](#6-while-the-access-point-runs) |
| The idempotency key of the reservation: why, the rules, an example | [7.2](#72-the-idempotency-key) |
| **The retry rules**: each answer, each lost answer, the intervals and the timeouts | [10](#10-what-to-do-with-each-answer) to [14](#14-times-and-timeouts) |
| The full flow in one diagram | [9. Sequence diagram](#9-sequence-diagram) |
| Each input and each field of the answer of an operation | [API reference](api-4.2.0.md) |
| The meaning of each error code | [Error codes](../../error-codes.md) |
| The examples of each operation | Swagger UI, see [17](#17-swagger-ui-and-the-openapi-schema) |
| The server internals behind each step | [Architecture](../../architecture.md) |

In this guide, "client" is a Wi-Fi station that connects to the access point. "API client" is
the program that calls the API.

## Conventions

- **Base path:** all operations are below `http://<host>:8080/api/v2`. `8080` is `api_port` of
  the example configuration.
- **Authentication:** every operation needs the header `Authorization: Bearer <auth_token>`.
  The operator of the server gives you `auth_token` (it is in the server configuration). Without
  a correct token, the answer is `401`.
- **Identifiers:** `interface` (for example `wlx7419f8176286`) identifies an antenna.
  `reservation_id` identifies a reservation. `GET /api/v2/antennas` shows it to every API client
  with the token. Use only the `reservation_id` of your reservations.
- **JSON types are strict.** A number sent as a string (`"6"`), `true` for a number, or a number
  for a boolean gives `422`. A field that the schema does not have gives `422` too.
- **Time:** each time is a string in UTC, in whole seconds (`2026-11-19T23:00:00Z`). The rules are in
  the [API reference](api-4.2.0.md#rules-for-all-the-operations).
  `expires_in`, `next_available_in` and the `Retry-After` header are in seconds.
- **Answers without data** are `{"detail": "a sentence"}`. Do not parse the sentence.
- **Maintenance operations** (`DELETE /api/v2/reservations/all`) are for operators. An API client
  must not use them.

**Not stable in the series 4.** These two items can change in any release. Do not build client
logic on them.

- **TX power.** `radio.tx_power_level` is required in the create body, but the MT7921U in AP mode
  ignores the level. It always transmits at its calibrated maximum (about 18 dBm, measured on
  2026-11-28). `radio.tx_power.reported_dbm` comes from a driver value that is always 3 dBm on
  that chipset: it is not a measurement. Send `4`. No operation changes the power of an access
  point that runs.
- **QoS profiles** ([QoS](../../qos.md)) are experimental and not tested. All of QoS will change in a
  future version. Do not use it in a stable test setup.

### Read each answer in this sequence

1. Read the HTTP status.
2. If the answer has a `Retry-After` header, the error is temporary. Wait that number of seconds,
   then send the same request again.
3. If the status is `4xx` or `5xx`, read `detail.code` and `detail.reason` of the body. Each error
   has this envelope:

   ```json
   {"detail": {"code": 1006, "reason": "device_busy", "message": "text for display"}}
   ```

4. If the status is `404` on an operation with a `reservation_id`, read `detail.reason`. It tells
   why the reservation ended.
5. If the status is `200` on `GET /access-point/{reservation_id}`, read `state`. A failed start
   is **not** an HTTP error: it is `state: start_failed`, with the object `error`.

Use the HTTP status, `detail.code` and `detail.reason` for the logic of the API client. Use
`detail.message` only to show it to a person. The message can change between versions. All the
codes are in [Error codes](../../error-codes.md).

### The six actions

Each answer leads to one of six actions. The [Error codes](../../error-codes.md) use the same words.

| Action | What the API client does |
|---|---|
| **DONE** | Success. Continue with the next step. |
| **WAIT** | The server works on it. Send nothing that changes the access point. Read `GET /access-point/{reservation_id}` again at the polling interval. |
| **REPEAT** | Send the **same** request again (same ID, same body) after the given time. Only this action permits an automatic retry. |
| **FIX** | The request or the state is wrong. Change it. Never send the same request again. |
| **RESERVE AGAIN** | The reservation ID is no longer valid. Stop its use. **Do not release it.** Reserve again (`POST /reservations`) if you still need an access point. You can get a different antenna. |
| **STOP** | The API client cannot solve the problem. Show `detail.message`, read `GET /status` one time, and tell an operator. No automatic retry. |

### The retry rules in short

1. **Repeat automatically only an answer with a `Retry-After` header.** These are `503` with
   code `1002`, `1006` or `1012`. Always read the value of the header. Do not write the numbers
   in the code.
2. **`409 / 1005` is ordinary contention.** Repeat after `detail.next_available_in` seconds. If
   it is `null`, use a backoff of 10 s to 60 s.
3. **Never repeat** a `401`, `403`, `422`, `500`, `503 / 1003` or a different `409`. Correct the
   request or the state first. The exceptions of `503 / 1003` are in [10.2](#102-reserve).
4. **The server retries the radio failures itself** during a create. The API client never repeats
   a create because a start failed ([11](#11-radio-failures-such-as-a-hostapd-crash)).
5. **A lost answer is not an answer of the server.** What to do depends on the operation
   ([12](#12-what-to-do-after-a-lost-answer)).
6. **Poll at the recommended intervals** ([14](#14-times-and-timeouts)).

The server sets no limit on the number of repeats. The maximums in this guide are
recommendations. After the maximum, change to **STOP**.

# Part A: the simple path

## 1. Before you start

### 1.1 The operations that a simple API client uses

With part A, an API client can do three tasks:

1. Reserve an antenna. The server selects the antenna.
2. Create an access point of each type that the API permits.
3. Enable and disable the Internet access of the access point.

| Step | Operation | `operationId` | Necessary |
|---|---|---|---|
| Reserve an antenna | `POST /reservations` | `create_reservation` | Yes |
| Create the access point | `POST /access-point/{reservation_id}` | `create_access_point` | Yes |
| Read the access point (and poll the start) | `GET /access-point/{reservation_id}` | `get_access_point` | Yes |
| Enable or disable the Internet access | `PUT /access-point/{reservation_id}/internet` | `set_internet` | Only for task 3 |
| Stop the access point and keep the antenna | `DELETE /access-point/{reservation_id}` | `stop_access_point` | No |
| Release the antenna (also stops the access point) | `DELETE /reservations/{reservation_id}` | `release_reservation` | Yes |

### 1.2 `GET /status` and `GET /antennas`: when to use them

A simple API client does not need these operations in the usual flow. Use them only in the cases
of this table.

| Operation | Use it when | Do not use it to |
|---|---|---|
| `GET /antennas/{interface}/capabilities` | You want an access point that is not the safe default of [3.1](#31-select-the-type-of-access-point). It tells you what the antenna of your reservation can do. | Select an antenna. The server selects it. |
| `GET /antennas` | You want the limits of `duration_seconds` (`reservation_policy`). For a lost answer of `POST /reservations`, use the key ([12](#12-what-to-do-after-a-lost-answer)), not this operation. | Find a free antenna before you reserve. A different API client can take it first. Reserve, and handle the answer. |
| `GET /status` | You must tell an operator about a problem (action **STOP**). Read it one time and show `service.health` and `service.degraded_reasons` with your message. | Poll it in a simple API client. A dashboard polls it every 10 s to 30 s ([8.9](#89-service-health-degraded-and-quarantined-antennas)). |

### 1.3 The usual flow in one diagram

The diagram shows the usual flow, from the reservation to the release. `id` is the
`reservation_id`. Each request has the header `Authorization: Bearer <token>`. The diagram with
each answer is in [9](#9-sequence-diagram).

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant W as Wi-Lab API

    Note over C,W: Task 1 - reserve an antenna
    Note over C: Make a new Idempotency-Key (a UUID)
    C->>W: POST /reservations, header Idempotency-Key {"duration_seconds": 600, "interface": null}
    W-->>C: 200 reservation_id, interface, expires_at
    Note over C: Keep id and interface

    opt Only if the settings are not the safe default
        C->>W: GET /antennas/{interface}/capabilities
        W-->>C: 200 encryptions, bands, generations, widths, channels
        Note over C: Build the body from the capabilities
    end

    Note over C,W: Task 2 - create the access point
    C->>W: POST /access-point/{id} {radio, wifi, internet, captive_portal}
    W-->>C: 202 state starting
    Note over W: The access point starts in the background.<br/>The server starts the radio again if it fails
    loop Every 1 s to 2 s, while state is starting (limit 180 s, 8 minutes on DFS)
        C->>W: GET /access-point/{id}
        W-->>C: 200 state starting
    end
    C->>W: GET /access-point/{id}
    W-->>C: 200 state active, wifi, ip, restarts
    Note over C: Record restarts.ap. The clients can connect

    Note over C,W: Task 3 - Internet access (optional)
    C->>W: PUT /access-point/{id}/internet {"enabled": false}
    W-->>C: 200 {"enabled": false}
    C->>W: PUT /access-point/{id}/internet {"enabled": true}
    W-->>C: 200 {"enabled": true}

    Note over C,W: End of the test
    C->>W: GET /access-point/{id}
    W-->>C: 200 state active, restarts
    Note over C: If restarts.ap increased, the clients disconnected during the test
    C->>W: DELETE /reservations/{id}
    W-->>C: 200 released (the access point is also stopped)
```

### 1.4 After a start of the service

**Recommendation, not a rule of the server.** After a start of the service, wait until the
service has run for 5 minutes. Then start to use Wi-Lab. During this time, the drivers and the
antennas become stable, and the discovery finds each antenna.

1. Read `uptime_seconds` of `GET /status`.
2. If `uptime_seconds` is less than 300, wait `300 - uptime_seconds` seconds.
3. If `uptime_seconds` is 300 or more, do not wait.

The server does not refuse a request during the first 5 minutes. An API client that does not wait
must obey the exception of `503 / 1003` in [10.2](#102-reserve). After the 5 minutes, the start of
the service is not the cause of a `503 / 1003`: STOP.

## 2. Task 1: reserve an antenna

1. Make a new key for this reservation: a random UUID. Do not use a counter or a fixed value.
   Keep the key until the end of the repeats of this reservation.
2. Send `POST /reservations` with the key in the header `Idempotency-Key`, and a body with the
   two fields:

   ```http
   POST /api/v2/reservations
   Content-Type: application/json
   Idempotency-Key: 3f2b8c1e-7d4a-4e9b-a1c2-5d6e7f8a9b0c

   {"duration_seconds": 600, "interface": null}
   ```

3. Send `interface: null`. Then the server selects a free antenna, and you wait less.
4. If the answer is `200`, keep `reservation_id` and `interface`. For the other answers, see
   [10.2](#102-reserve).
5. If the answer is lost, send the same body again with the same key. See
   [12](#12-what-to-do-after-a-lost-answer).

All the inputs and the fields of the answer:
[API reference, `create_reservation`](api-4.2.0.md#create_reservation). The rules of the key, and
an example: [7.2](#72-the-idempotency-key).

Select a limited duration that is sufficient for the full test. A create or a restart of the
access point never extends the reservation. At `expires_at`, the server stops the access point
and frees the antenna. Do not use `duration_seconds: 0` (unlimited) in a simple API client: if
the API client stops before the release, the antenna stays reserved until an operator releases it.

## 3. Task 2: create an access point

### 3.1 Select the type of access point

The body of the create has four sections. Always send all the fields, also the optional ones.
Then the body shows all the settings of the access point.

```http
POST /api/v2/access-point/{reservation_id}
Content-Type: application/json

{
  "radio": {
    "band": "2.4ghz",
    "channel": 6,
    "channel_width": 20,
    "wifi_generation": 4,
    "enable_generation_fallback": true,
    "enable_ht_vht_capab": true,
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

**The safe default.** The body above uses 2.4 GHz, channel 6, 20 MHz and Wi-Fi 4 (802.11n). The
antennas of Wi-Lab usually accept these settings with `open` and `wpa2`. For this access point, a
simple API client does not need to read the capabilities.

**Each type of access point.** To make each type of access point, change the fields of the body.
Each field, with its requirement, its default, its values and its rules, is in the
[API reference, `create_access_point`](api-4.2.0.md#create_access_point). If a required field is
missing, the answer is `422`.

**When the settings are not the safe default**, read the capabilities of your antenna first
([8.1](#81-read-what-the-antenna-can-use)):

1. Send `GET /antennas/{interface}/capabilities`. `interface` comes from the answer of the
   reservation.
2. Make sure that `encryptions` contains your encryption.
3. Select a band in `bands`.
4. Select a Wi-Fi generation in `wifi_generations` of that band.
5. Select a width in `channel_widths` of that generation.
6. Select a channel whose `channel_widths` contains that width.

The create accepts each combination that you make in this way. The only other rules are for `wpa1`:
it accepts only `wifi_generation` 4 at 20 MHz, and only `enable_generation_fallback: true`. Channels 52 to 144 on 5 GHz are DFS channels: the
start waits about 60 s for the radar check. A simple API client must avoid them, or accept a
start of some minutes.

If you do not read the capabilities, the create can answer `422`. The message names the field
that the antenna cannot use. Then change that field (FIX). The server did not touch the antenna.

### 3.2 Send the create, then poll

The create is asynchronous. The `POST` answers immediately, and the access point starts in the
background.

1. Send `POST /access-point/{reservation_id}` with the body.
2. If the answer is `202`, the start runs. Go to step 3. For the other answers, see
   [10.4](#104-create).
3. Read `GET /access-point/{reservation_id}` every 1 s to 2 s.
4. Stop at the first result that is not `state: starting`. See [10.5](#105-read-the-access-point).
5. If the answer of the create is lost, send the same body again. The same body never starts a
   second access point. See [12](#12-what-to-do-after-a-lost-answer).

| Channel | Usual time from the `202` to the result | Recommended limit for the poll |
|---|---|---|
| 2.4 GHz, and 5 GHz that is not DFS | 0.5 s to 6 s | 180 s |
| 5 GHz DFS (52 to 144) | about 60 s | 8 minutes |

During the start, the server makes a maximum of 5 starts. The API client does
nothing during these starts. It sees only `state: starting` for a longer time
([8.4](#84-the-start-in-the-background)).

If the poll goes past the recommended limit, this is not a usual behavior. Do these steps:

1. Send `DELETE /reservations/{reservation_id}`. The release cancels the start.
2. Read `GET /status` one time.
3. Tell an operator (STOP).

### 3.3 Change the settings of the access point

The create does not change an access point that runs. A different body answers `409 / 1008`.

1. Send `DELETE /access-point/{reservation_id}`. The reservation stays valid.
2. If the answer is `200` or `409 / 1007`, the access point is stopped. For the other answers,
   see [10.6](#106-stop-the-access-point).
3. Send the create with the new body, and poll.

## 4. Task 3: enable and disable the Internet access

You can set the Internet access in two ways:

- **At the start.** Send `internet.enabled` in the body of the create.
- **While the access point runs.** Send `PUT /access-point/{reservation_id}/internet`.

1. Make sure that the access point runs (`state: active`).
2. Send the `PUT` with `{"enabled": true}` or `{"enabled": false}`.
3. If the answer is `200`, the body is the new state, `{"enabled": ...}`. For the other answers,
   see [10.7](#107-internet-and-qos-profile).
4. If the answer is lost, send the same `PUT` again.

With `enabled: false`, the server also cuts the open connections of the clients. The clients stay
connected to the access point and keep DHCP and DNS. The operation is idempotent: the same body
two times gives the same result.

## 5. Stop and release

**Stop the access point and keep the antenna.** This step is optional. Use it to change the
settings ([3.3](#33-change-the-settings-of-the-access-point)), or to keep the antenna for a
subsequent test. Send `DELETE /access-point/{reservation_id}`. The answers are in
[10.6](#106-stop-the-access-point).

**Release the reservation.** Always release the reservation at the end of the test. The release
also stops the access point. A separate stop is not necessary.

1. Send `DELETE /reservations/{reservation_id}`.
2. If the answer is `200` or `404`, the reservation is released.

**The release never fails.** `200` means that the ID is no longer valid. If the server cannot
clean the antenna, it keeps the antenna and repeats the cleanup. The API client does nothing.

**Exception:** after `404` with `reservation_invalidated` or `reservation_expired`, do not send
the release. There is nothing to release.

## 6. While the access point runs

The watchdog of Wi-Lab examines each access point about every 5 seconds. It repairs a failed
access point with the same settings and the same reservation. The API client does not need to
poll continuously. Do these two steps:

1. Before the test, read `GET /access-point/{reservation_id}` and record `restarts.ap`.
2. After the test, read it again. If `restarts.ap` increased, the access point stopped for a
   short time, and the clients disconnected. It is possible that you must do the test again.

If you read the access point during the test, `state` can show a repair of the watchdog. The
action for each value is in [10.5](#105-read-the-access-point). The meaning of each value is in
[8.7](#87-read-the-access-point-and-the-watchdog).

If a repair fails because of the radio, the server quarantines the antenna immediately. There is
no notification. The next call with the ID answers `404` with `reason: reservation_invalidated`.
Reserve again.

# Part B: all the rules

## 7. The reservation in detail

### 7.1 The rules of a reservation

An access point always runs on a reserved antenna. The reservation gives you one antenna for a
limited time.

- `GET /api/v2/antennas` gives the limits of `duration_seconds` in `reservation_policy`
  (`min_seconds`, `max_seconds`, `allow_unlimited`).
- `duration_seconds: 0` asks for an unlimited reservation. The server accepts it only when
  `reservation_policy.allow_unlimited` is `true`. If not, the answer is `422`.
- Without `interface` (or with `null`), the server gives a free antenna. The server setting
  `antenna_selection` chooses it (`sequential`, `round_robin`, `least_reserved` or `random`; see
  `config.example.yaml`). Do not expect a given antenna: to get one, send its `interface`.
- To reserve one given antenna, send its `interface` (from `antennas[]` of
  `GET /api/v2/antennas`): `{"duration_seconds": 600, "interface": "wlx7419f8176286"}`. The server
  then reserves that antenna or answers an error. It never gives a different antenna, and the
  error answers are about that antenna only. Send `interface: null` unless you need that antenna:
  you wait less.
- Keep `reservation_id`: all the subsequent calls use it. `GET /antennas` also shows it, but it
  does not tell you which reservation is yours: after a lost answer, use the key.
- The access point lives only as long as the reservation. A create or a restart of the access
  point **never extends** `expires_at`. When the reservation expires, Wi-Lab stops the access
  point and frees the antenna.
- `GET /api/v2/reservations/{reservation_id}` returns the antenna and the remaining time. It
  never waits for the antenna and never answers `503 / 1006`.
- When you are done, release the reservation: `DELETE /api/v2/reservations/{reservation_id}`.
  The release also stops the access point. If the server cannot clean the antenna (for example,
  hostapd is stuck in the kernel), it keeps the antenna out of the pool and repeats the cleanup.
- When a reservation ends, every call with its ID answers `404`. `detail.reason` gives the cause:
  `reservation_released`, `reservation_expired`, `reservation_invalidated` or
  `reservation_not_found`. See [10.1](#101-all-the-operations).

### 7.2 The idempotency key

**Why.** A lost answer (a timeout or a closed connection) does not tell you if the server
reserved an antenna. Without a key, a repeat can reserve a second antenna, and the first antenna
stays reserved with an ID that you do not know. With the key, the server knows that the repeat is
the same request.

**Rules for the API client:**

1. Make a new key for each new reservation. Use a random UUID (version 4), 8 to 64 characters:
   letters, digits, `-`, `_`. Do not use a counter, a time stamp, a host name or a fixed value.
   The server does not connect a key to an API client: if two API clients send the same key, they
   interfere.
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
one of the answers in [10.2](#102-reserve).

## 8. The access point in detail

### 8.1 Read what the antenna can use

The answer of the reservation gives the antenna (`interface`). These operations tell you what an
access point on it can use. They do not need a reservation, thus a GUI can also show the free
antennas.

```http
GET /api/v2/antennas                              → antennas[]: interface, display_name, reservation
GET /api/v2/antennas/{interface}                  → one antenna now: device, reservation, health
GET /api/v2/antennas/{interface}/capabilities     → encryptions, and for each band the
                                                    Wi-Fi generations, widths and channels
```

The capabilities do not change while the antenna stays the same. Read them one time for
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

To fill a form, use the sequence of [3.1](#31-select-the-type-of-access-point): band, then
generation, then width, then channel.

- **Only the channels that a create can use are in the list.** The list does not have the
  channels that the regulatory domain disables, the No-IR channels and the 6 GHz channels. Some
  Wi-Fi 6E antennas report 6 GHz channels, but Wi-Lab cannot create a 6 GHz access point.
- **DFS channels** (5 GHz, 52 to 144, shared with radar) are in the list, with `dfs: true`, only
  when two conditions are true: the antenna has `enable_dfs_channels: true` in `config.yaml`, and
  the driver of the antenna can do the radar check of an access point. The default of
  `enable_dfs_channels` is `false`. Many antennas cannot do the radar check: the antennas of the
  lab cannot. If a DFS channel is not in the list, a create that asks for it answers `422`. The
  rule is in [architecture, DFS channels](../../architecture.md#dfs-channels). Before the radio
  transmits on a DFS channel, it listens for radar (CAC), usually for about 60 seconds. The
  startup timeout of Wi-Lab for these channels is 75 seconds by default
  ([8.4](#84-the-start-in-the-background)).
- **Weather-radar channels 120, 124 and 128** are never in the list. In Europe they need a radar check of 10 minutes. A create that asks
  for one of them, or for a 40 MHz or 80 MHz block that contains one, answers `422`.
- The fields of `GET /api/v2/antennas/{interface}` (`device`, `health`) are in the
  [API reference, `get_antenna`](api-4.2.0.md#get_antenna).

### 8.2 The checks of the body

If possible, validate the body in the API client. An invalid body gives `422` and the server does
not touch the antenna. The message starts with the path of the refused field, written with dots:

- `radio.channel_width: Input should be 20, 40 or 80`
- `wifi.security.password: wpa2 requires a password of 8 to 63 bytes (got 5)`

A rule between two fields names the field that it refuses: the password for a short password,
`radio.channel` for a channel outside the band, `radio.channel_width` for a width that the
channel or the antenna cannot use. The antenna checks before the start do the same.

### 8.3 Encryption, channel width and Wi-Fi generation

Each antenna reports what it supports in `GET /api/v2/antennas/{interface}/capabilities`
([8.1](#81-read-what-the-antenna-can-use)). Wi-Lab reads the data from the radio (`iw phy`).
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
- With `wpa1`, only 20 MHz, `wifi_generation` 4 and `enable_generation_fallback: true` are accepted.
- A client connects with the highest generation that it and the access point share. For example,
  a Wi-Fi 5 telephone on a Wi-Fi 6 access point gets a Wi-Fi 5 link. To make sure that a client
  uses the generation, set `radio.enable_generation_fallback: false`: the access point then
  refuses a client that cannot.
- On 5 GHz, a wide channel is a fixed block of 20 MHz channels. At 40 MHz the blocks are 36+40,
  44+48, 52+56, and so on. At 80 MHz they are 36–48, 52–64, 100–112, 116–128, 132–144, 149–161
  and 165–177. `channel` is the primary channel in the block.
- **Each channel of the block** must be enabled on the antenna. For example, 165 at 80 MHz
  usually answers `422`, because 169–177 are not permitted. A block with DFS channels obeys the
  same rule as a DFS channel, and the driver must do the radar check at this width.
- On 2.4 GHz, `channel_width: 40` is accepted. The second channel is 4 above the primary channel,
  or 4 below when the channel above is not available. This width uses most of the band. hostapd
  falls back to 20 MHz when it sees adjacent Wi-Fi networks (20/40 coexistence), which is usual
  with many access points on. `radio.channel_width.reported` of
  `GET /access-point/{reservation_id}` is the width that the radio uses.
- `wifi_generation: 6` (802.11ax) is accepted where the antenna supports 802.11ax in AP mode. On
  5 GHz, the access point announces it together with 802.11ac.

### 8.4 The start in the background

`POST /access-point/{reservation_id}` checks the request and answers immediately: `202`, with
`"state": "starting"` and `"active": false`. The body has the same schema as the answer of
`GET /access-point/{reservation_id}`. During a start, `GET /access-point/{reservation_id}`
answers immediately.

A start usually takes about 0.5 s, thus the first read frequently shows the access point. If the
radio fails (for example, hostapd crashes), Wi-Lab rolls back the start and starts again, and
`state` stays `starting`. The server makes a maximum of 5 starts: 3 starts with 1 s
between them, then one start after a pause of 5 s, then the last start after a pause of 10 s.
**The API client does nothing during these starts.**

| Channel | Usual | Worst case |
|---|---|---|
| 2.4 GHz, and 5 GHz that is not DFS | 0.5 s to 6 s | about 80 s |
| 5 GHz DFS (52 to 144) | about 60 s (radar check) | about 7 minutes |

If the host routes cannot be read, a create can take approximately 20 s more, one time only
([16](#16-what-happens-on-the-server)). The recommended limits of [14](#14-times-and-timeouts)
include this time.

For one start, the server waits a maximum of 10 s for the access point (75 s on a DFS channel).
These are the default time limits. The times in the table above use them.

An operator can set longer time limits for a driver of antenna (`access_point_start` in
`config.yaml`), because some antennas need more time to start. On such an antenna the worst
case is longer: approximately 5 times the limit, plus 20 s. For example, a limit of 30 s gives
approximately 3 minutes. The API does not show the limits: ask the operator of Wi-Lab.

It is possible that you do not see each intermediate state: a state is what the server does at
the moment of the read. There is no percentage of progress, because the duration cannot be
calculated. A `restoring_*` state never shows between `starting` and the result. The watchdog
takes an access point only after its start is complete.

**The `error` field.** The create answers `202` before the start runs. Thus the `POST` cannot
give a failure of the start: `error` in `GET /access-point/{reservation_id}` gives it, with
`state: start_failed`. The server rolled back the start. The reservation is **still valid**.
`start_failed` stays until a new create, a `DELETE /access-point/{reservation_id}` or the end of
the reservation. The fields of `error`:
[API reference, `get_access_point`](api-4.2.0.md#get_access_point).

### 8.5 The rules of a repeated create

**No result of a create permits an automatic retry.** The server retries the radio failures
during the start ([8.4](#84-the-start-in-the-background)). The API client never repeats a create
because a start failed. The only exception is one move to a different antenna after
`start_failed` ([8.10](#810-move-to-a-different-antenna-after-start_failed)).

- **Send only one create at a time for each reservation.** The same body again is safe. A
  different body during a start answers `409 / 1008`.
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

### 8.6 The antenna is busy: `503 / 1006`

Each call on a reservation that needs the antenna waits a maximum of **5 s** for a different
operation on the same antenna. Such an operation is, for example, a start (for its duration, see
[8.4](#84-the-start-in-the-background)), a repair of the watchdog, or a stop that the server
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
| `POST /reservations` | Only while a request with the same `Idempotency-Key` runs ([7.2](#72-the-idempotency-key)). |
| `GET` and `DELETE /reservations/{reservation_id}`, `GET /status`, `GET /antennas...` | Never. |

### 8.7 Read the access point and the watchdog

`GET /api/v2/access-point/{reservation_id}` returns the access point in sections:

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
    "tx_power": {"requested_level": 4, "reported_level": 4, "reported_dbm": 3.0}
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

The meaning of each field, and when a section is `null`:
[API reference, `get_access_point`](api-4.2.0.md#get_access_point).

**The watchdog.** The watchdog of Wi-Lab examines each access point about every 5 seconds. If the
access point failed, the watchdog restarts it with the same settings and the same reservation.
The restart keeps the Internet setting of the moment. Each antenna has a repair budget
(`watchdog:` in `config.yaml`; in the example configuration, 3 restarts in 60 minutes). The next
failure in that time quarantines the antenna.

`state` is always present. It tells the state of the access point now. The action for each value
is in [10.5](#105-read-the-access-point).

| `state` | `active` | Meaning |
|---|---|---|
| `active` | `true` | The access point is up and DHCP runs. |
| `reserved` | `false` | No access point on this reservation. |
| `starting` | `false` | A create runs ([8.4](#84-the-start-in-the-background)). |
| `start_failed` | `false` | The last create failed, and the cause is not the radio. See `error` ([8.4](#84-the-start-in-the-background)). |
| `restoring_ap` | `false` | The watchdog restarts the access point. The clients must connect again. |
| `restoring_dhcp` | `true` | The watchdog restarts only DHCP. The access point stays up. |
| `dhcp_failed` | `true` | The watchdog could not repair DHCP alone: a restart failed, or the DHCP repair budget is used. In 5 s the watchdog restarts the full access point (`restoring_ap`). |
| `restore_failed` | `false` | The restart of the access point failed, and the cause is not the radio (also a cleanup that failed one time). The access point is down. The watchdog tries again after 15 s, 30 s, 60 s, 120 s, then every 5 minutes while the reservation is valid. |
| `stop_failed` | any | A `DELETE /access-point/{reservation_id}` answered `503 / 1012`. The access point is half stopped and the watchdog does not touch it. The usual cause: hostapd stays stuck in the kernel for some seconds after a driver firmware timeout. |

Only the stop that the owner sends sets `stop_failed`. The server retries a failed cleanup after
an expiry, a rollback or a release by itself, and `GET /status` shows it as `cleanup_failed`.

- A restart of the access point removes the traffic shaping, the QoS profile and the sign-ins of
  the captive portal. Apply the QoS profile again after a `restoring_ap` phase.
- **It is not necessary to poll `state` continuously.** A repair that starts and ends between two
  reads leaves `state` at `active`. But `restarts` counts the repairs of the full reservation. It
  never decreases, also when you create the access point again:

  ```json
  "restarts": {"ap": 1, "dhcp": 0, "last_at": "2026-11-25T22:40:12Z", "last_reason": "hostapd_not_running"}
  ```

  Read it before and after a test ([6](#6-while-the-access-point-runs)).
- If a restart fails because of the radio, or the repair budget is used, the server quarantines
  the antenna and invalidates the reservation **immediately**. There is no notification: the
  next call with the ID answers `404` with `reason: reservation_invalidated`
  ([11](#11-radio-failures-such-as-a-hostapd-crash)).

### 8.8 Captive portal

With `"captive_portal": {"enabled": true}`, the access point holds each client that connects
behind a simple portal until the client signs in. Use it to examine how a client detects a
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

### 8.9 Service health: `degraded` and quarantined antennas

To show if each antenna is usable, a dashboard reads `GET /api/v2/status` every 10 s to 30 s.
`service` is the state of Wi-Lab. `GET /api/v2/antennas` gives the state of each antenna, the
same `free_antennas`, and `reservation_policy`. The meaning of each field is in the API
reference: [`get_status`](api-4.2.0.md#get_status) and
[`list_antennas`](api-4.2.0.md#list_antennas).

```json
GET /api/v2/status
{
  "version": "4.2.0",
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
  "checks": {
    "commands": {"stuck": 0},
    "loops": {"stale": []},
    "hostapd": {"running": true, "instances": 1, "missing": []},
    "dnsmasq": {"running": true, "instances": 1, "missing": []},
    "iptables_nat": {"configured": true, "missing": [], "errors": []},
    "upstream_interface": {
      "name": "eth0", "operstate": "UP", "mac": "bc:24:11:07:a6:9b", "mtu": 1500,
      "ipv4": ["192.168.10.146/24"], "ipv6": ["fd15:fccc:74a7:0:be24:11ff:fe07:a69b/64"],
      "gateway": "192.168.10.1"
    },
    "os_updates": {
      "service_restart_required": false, "replaced_libraries": [],
      "system_reboot_required": false, "reboot_packages": [], "since": null
    }
  }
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
[Error codes](../../error-codes.md#servicedegraded_reasons-codes-get-status).

- `free_antennas` is a hint for a dashboard or a queue. To get an antenna, reserve it
  (`POST /api/v2/reservations`): a different API client can take the last free antenna before you.
- The server refreshes the checks that run host commands every 10 s in the background. Thus a
  problem can take 10 s to show. An API client needs only `service`. `checks` is for operators
  and monitoring views.
- **Warning:** every API client with the token can read the `reservation_id` of each antenna. With
  it, an API client can read, change or stop the access point of a different API client. Do not
  use the `reservation_id` of a reservation that you did not make.
- A restart of the service gives a new `started_at`. It sets `uptime_seconds` and
  `reserved_seconds` to zero.
- Only `state: free` means that a reservation can get the antenna. `free_antennas` is the number
  of antennas with `state: free`. A quarantined antenna has `reservation: null` but it is not
  free.

`state` of an antenna is the first value that applies, in this order:

| `state` | Meaning | Action |
|---|---|---|
| `unavailable` | Quarantined. No USB reset runs. Wi-Lab examines the antenna again after 30 s, then at longer intervals, to a maximum of 15 minutes. | Tell an operator if it stays. |
| `recovering` | Quarantined. Wi-Lab resets the antenna and examines it. | Wait. The antenna can come back without help. |
| `cleaning_up` | The cleanup after a release or an expiry failed. Wi-Lab holds the antenna and repeats the cleanup (5 s, 15 s, 60 s, then every 5 minutes). | Wait. |
| `stop_failed` to `reserved` | The state of the access point of the reservation: the same values and meaning as in [8.7](#87-read-the-access-point-and-the-watchdog). | Owner: see [10.5](#105-read-the-access-point). |
| `free` | No reservation holds the antenna and it is not quarantined. | Reserve it. |

- An API client learns that *its* antenna is quarantined in one way only. Each call with the
  reservation ID, the polling of a create included, answers `404` with
  `detail.reason: reservation_invalidated`. Discard the ID and reserve again.
- A reservation never gets a quarantined antenna. When no
  antenna can be given because of a quarantine, the reserve answers `503 / 1002` (a recovery
  runs) or `503 / 1003` (no recovery runs).

### 8.10 Move to a different antenna after `start_failed`

An API client that must make the create successful, if possible, can move one time to a different
antenna after `state: start_failed`. This is not a repeat of the same create: the cause changes.

**Why hold the first reservation.** A reservation without `interface` can give the antenna that
failed. For example, the selection `least_reserved` takes the antenna with the least reserved
time, and the failed antenna was reserved only for some seconds. Thus reserve the second antenna
**before** you release the first: while you hold the first, the server cannot give it again.

**When to move.** `error.stage` tells if a different antenna can help:

| `error.stage` | Move to a different antenna |
|---|---|
| `hostapd`, `interface`, `gateway`, `dhcp`, `null` | Yes, one time. The cause can be the antenna. |
| `subnet`, `internet_block`, `host_guard`, `isolation`, `nat`, `captive_portal` | No. The cause is the host: a different antenna fails in the same way. Release the reservation and stop. |

**Procedure:**

1. If the API client already moved one time for this create, release the reservation and stop.
2. Keep the first reservation. Reserve again with `interface: null`, with a **new**
   `Idempotency-Key` ([7.2](#72-the-idempotency-key)).
3. Release the first reservation: `DELETE /reservations/{reservation_id}`. Do this step also if
   step 2 failed.
4. If step 2 failed (for example `409 / 1005`, `503 / 1002` or `503 / 1003`), stop and show the
   error.
5. The new antenna can have different capabilities. If the body is not the safe default of
   [3.1](#31-select-the-type-of-access-point), read
   `GET /antennas/{interface}/capabilities` first ([8.1](#81-read-what-the-antenna-can-use)).
6. Send the create on the new reservation, then poll ([3.2](#32-send-the-create-then-poll)).
7. If this create also ends in `start_failed`, release the reservation and stop. Do not move a
   second time.

**Other results:**

- `404` with `reservation_invalidated`: the antenna is in quarantine, and the reservation ended.
  There is nothing to release. Reserve again ([8.9](#89-service-health-degraded-and-quarantined-antennas)).
  The server never gives a quarantined antenna.
- `404` with `reservation_expired`: reserve again.

**Warnings:**

- For some seconds the API client holds two antennas. Other API clients cannot reserve them.
- Each move uses a new `Idempotency-Key`. The old key gives the old reservation, or `409 / 1014`.

## 9. Sequence diagram

The diagram shows the full flow of an API client, from the reservation to the release, with each
answer that the API client must handle. The same answers, with one action each, are in
[10](#10-what-to-do-with-each-answer). `id` is the `reservation_id`. Each call has the header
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
        Note over C: Not expected with the interface of a reservation: release it and reserve again
    end
    end

    rect rgba(128,128,128,0.08)
    Note over C,W: Phase 3 - create the access point (asynchronous: POST, then poll GET)
    C->>W: POST /access-point/{id} {radio, wifi, internet, captive_portal}
    alt 202 state starting
        W-->>C: accepted, same schema as GET /access-point/{id}
        Note over W: In the background: prepares the radio, starts hostapd, waits for the access point<br/>(by default 10 s, 75 s on DFS), gateway, DHCP, NAT, isolation. Radio failure: a maximum of<br/>3 starts 1 s apart, then one after 5 s, then one after 10 s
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

## 10. What to do with each answer

Sections 10 to 14 are **the retry rules** of the API. The six actions are in
[the conventions](#the-six-actions). The column **Maximum** is a recommendation for the API
client: after it, change to **STOP**. For an answer with `Retry-After`, the maximum is a time
limit for the operation, not a number of repeats: see the limits of the repeats in [14](#14-times-and-timeouts). The
meaning of each code is in [Error codes](../../error-codes.md).

### 10.1 All the operations

| Operation | Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|---|
| All | `401` | FIX | — | — | The token is missing or wrong. |
| All | `500` | STOP | — | — | Unexpected server error. On `PUT .../internet`: the firewall rules were not applied and the state did not change. |
| All with a `reservation_id` | `404`, `reason: reservation_invalidated` or `reservation_expired` | RESERVE AGAIN | — | — | The antenna was quarantined, or the reservation expired. On a release: DONE. |
| All with a `reservation_id` | `404`, `reason: reservation_released` or `reservation_not_found` | DONE | — | — | The reservation was released (by you or by an operator), or the ID was never valid, or it ended more than one hour ago. There is nothing to release. |
| `GET` and `DELETE /access-point/{reservation_id}`, Internet, QoS profile | `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | The limit of the operation ([14](#14-times-and-timeouts)) | A different operation holds the antenna ([8.6](#86-the-antenna-is-busy-503--1006)). Nothing changed. If `GET /access-point/{reservation_id}` shows `starting` or `restoring_ap`, wait until `state` is `active` or `reserved` first, then repeat. |
| Operations with a body | `422` | FIX | — | — | The message starts with the path of the refused field, for example `radio.channel_width: ...` ([8.2](#82-the-checks-of-the-body)). |

### 10.2 Reserve

`POST /reservations`:

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `200` | DONE | — | — | Keep `reservation_id` and `interface`. After a lost answer, the same key gives the same reservation again. |
| `409 / 1005` | REPEAT | `next_available_in` seconds. If it is `null`: a backoff of 10 s to 60 s. | The time that your test can wait | All antennas are reserved (with `interface`: that antenna). This is usual contention. An antenna whose cleanup failed counts as reserved until the next cleanup of the server. `next_available_in` is an estimate. It is `null` when no release is scheduled (unlimited reservations). If it is `0`, wait 2 s. Repeat with the same key. |
| `409 / 1014` | FIX | — | — | The `Idempotency-Key` was used with a different body (`detail.ended_reason: null`), or its reservation ended (`detail.ended_reason` is `reservation_released`, `reservation_expired` or `reservation_invalidated`). A new reservation needs a new key. |
| `503 / 1002` + `Retry-After: 10` | REPEAT | `Retry-After` (10 s) | 10 minutes for the reserve ([14](#14-times-and-timeouts)) | An antenna is in recovery (USB reset). It can come back. `Retry-After` is a polling interval, not a promise. Repeat with the same key. With `interface`: that antenna is in recovery; wait, or reserve with `interface: null`. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 10 minutes for the reserve ([14](#14-times-and-timeouts)) | A request with the same key still runs after 10 s. Repeat with the same key. |
| `503 / 1003` | STOP | — | — | No antenna is usable and no recovery runs. Exception 1: immediately after a service start, wait a maximum of 30 s for the discovery, read `GET /status`, then reserve one time more. To prevent it, obey the recommendation of [1.4](#14-after-a-start-of-the-service). Exception 2: with `interface`, that antenna is quarantined: reserve without `interface`. |
| `422` | FIX | — | — | `duration_seconds` is out of the limits (`reservation_policy` of `GET /antennas`), or `0` while unlimited reservations are off, or `interface` is not a managed antenna, or the header `Idempotency-Key` is missing or not valid. |

### 10.3 Capabilities

`GET /antennas/{interface}/capabilities`. The `404` row is also for `GET /antennas/{interface}`:

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `200` | DONE | — | — | Build the body. |
| `503` (no `Retry-After`) | REPEAT | 5 s | 3 requests in total: the first request and 2 repeats | The radio cannot be read now (unplugged or in a reset). Alternative: create with the safe default (20 MHz, 802.11n), or release and reserve again. |
| `404` | FIX | — | — | No managed antenna has this interface. If the interface came from your reservation, release it and reserve again. |

### 10.4 Create

`POST /access-point/{reservation_id}`:

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `202`, `state: starting` | WAIT | — | — | Poll `GET /access-point/{reservation_id}` every 1 s to 2 s ([10.5](#105-read-the-access-point)). |
| `200` | DONE | — | — | An access point with the same body already runs. The server restarted nothing. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 2 minutes ([14](#14-times-and-timeouts)) | Only for the same body on an access point that runs. Nothing changed. |
| `409 / 1008` | FIX | — | — | An access point with **different** settings runs or starts. Read it with `GET /access-point/{reservation_id}`. To replace it, see [3.3](#33-change-the-settings-of-the-access-point). |
| `409 / 1012` | FIX | — | — | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`, then send the create again. |
| `409 / 1009` | WAIT | — | — | The watchdog repairs the access point. Poll until `state` is `active` or `reserved`. Then create only if `state` is `reserved`. |

### 10.5 Read the access point

`GET /access-point/{reservation_id}` (read, poll). The meaning of each `state` is in
[8.7](#87-read-the-access-point-and-the-watchdog).

| Answer | Action | Notes |
|---|---|---|
| `200`, `state: active` | DONE | The access point is up and DHCP runs. The clients can connect. |
| `200`, `state: reserved` | DONE | No access point on this reservation. Send a create if you need one. After a lost answer of the create: the create did not arrive, send it again. |
| `200`, `state: starting` | WAIT | Read again in 1 s to 2 s. For the limit, see [3.2](#32-send-the-create-then-poll). |
| `200`, `state: start_failed` | STOP | The failure is not a radio failure. Show `error.message`, and record `error.stage`. The reservation is still valid. Do not retry automatically. Send a new create only after you change the cause, or release the reservation. `DELETE /access-point/{reservation_id}` clears the state. To try one different antenna: [8.10](#810-move-to-a-different-antenna-after-start_failed). |
| `200`, `restoring_ap`, `restoring_dhcp`, `dhcp_failed` | WAIT | The watchdog repairs the access point. Do not send a create. Read again in 1 s to 2 s until `state` is `active`. After `restoring_ap`, the clients connect again and you must apply the QoS profile again. |
| `200`, `restore_failed` | WAIT | The access point is down and the watchdog retries. Alternatives: `DELETE /access-point/{reservation_id}` to stop the retries (the reservation stays valid), or a new create. |
| `200`, `stop_failed` | FIX | Repeat the `DELETE /access-point/{reservation_id}` that answered `503 / 1012`, after `Retry-After` (5 s). |

### 10.6 Stop the access point

`DELETE /access-point/{reservation_id}`:

| Answer | Action | Wait before the repeat | Maximum | Notes |
|---|---|---|---|---|
| `200` | DONE | — | — | The access point is stopped, or the start is cancelled, or `start_failed` is cleared. The reservation stays. |
| `409 / 1007` | DONE | — | — | No access point runs. Also the usual end of a stop that first answered `503 / 1006`. |
| `503 / 1006` + `Retry-After: 2` | REPEAT | `Retry-After` (2 s) | 2 minutes for the stop ([14](#14-times-and-timeouts)) | The antenna is busy, or the rollback of a cancelled start took more than 30 s. Repeat until `200` or `409 / 1007`: the two mean "stopped". |
| `503 / 1012` + `Retry-After: 5` | REPEAT | `Retry-After` (5 s) | 2 minutes for the stop ([14](#14-times-and-timeouts)) | The stop did not complete. The server repeated it every 2 s for 15 s before this answer (hostapd stuck in the kernel). Rare. Repeat until `200`. After the limit, release the reservation: the release always answers `200` and the server continues the cleanup. |
| `404` | DONE | — | — | The reservation ended. The server stopped the access point with it. |

### 10.7 Internet and QoS profile

`PUT /access-point/{reservation_id}/internet` and the QoS profile operations:

| Operation | Answer | Action | Notes |
|---|---|---|---|
| Internet, QoS profile | `200` | DONE | For Internet, the answer is the new state `{"enabled": ...}`. |
| Internet | `422` | FIX | The body is not `{"enabled": true}` or `{"enabled": false}` (a JSON boolean, no other field). |
| Internet, QoS profile | `409 / 1007` | FIX | No access point runs. Create it first, and wait for `state: active`. During `restore_failed` too: the change is not applied. |
| Internet, QoS profile | `409 / 1012` | FIX | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`. |
| Start a QoS profile | `409 / 1010` | FIX | A profile already runs. Stop it first. |
| Stop a QoS profile | `409 / 1011` | DONE | No profile runs. |
| Start a QoS profile | `422` | FIX | Also an unknown `profile_id`. |

The answers `503 / 1006`, `404`, `401` and `500` are in [10.1](#101-all-the-operations).

### 10.8 Release

`DELETE /reservations/{reservation_id}`:

| Answer | Action | Notes |
|---|---|---|
| `200` | DONE | Always, also if the cleanup failed: then the server keeps the antenna out of the pool and repeats the cleanup. |
| `404` (each reason) | DONE | There is nothing to release. |

## 11. Radio failures (such as a hostapd crash)

The API client does not need to know **why** the radio failed (hostapd crash, driver firmware
timeout, disconnected antenna). The answer is sufficient. There are two cases. The first is much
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
   `unavailable` in `GET /antennas`). Do not release the ID. A new reservation gets a different
   antenna.

An API client that obeys the tables in [10](#10-what-to-do-with-each-answer) handles the two
cases without special code for crashes.

## 12. What to do after a lost answer

A lost answer is a transport timeout or a closed connection: the API client does not know if the
server did the operation. Only `POST /reservations` needs a key (the header `Idempotency-Key`)
for a safe repeat. The other operations are safe to repeat without a key.

| Operation | After a lost answer | How to know the result |
|---|---|---|
| All `GET` operations | Repeat. A `GET` changes nothing. | — |
| `POST /reservations` | Send the same body again, **with the same `Idempotency-Key`**. Never make a new key for a repeat. See [7.2](#72-the-idempotency-key). | `200`: the reservation. If the first request reserved an antenna, it is the same `reservation_id`: the server does not reserve a second antenna. If the first request did not arrive, the server reserves now. `409 / 1014` with an `ended_reason`: the first request reserved an antenna, and that reservation ended. Make a new key and reserve again. |
| `POST /access-point/{reservation_id}` | Send the same body again, or poll `GET /access-point/{reservation_id}`. | `202`: the start runs. `200`: the access point runs. The same body never starts a second access point. If the poll shows `state: reserved`, the request did not arrive: send it again. |
| `DELETE /access-point/{reservation_id}` | Repeat. | `200` or `409 / 1007`: stopped. `409 / 1007` means that the first request stopped the access point. |
| `DELETE /reservations/{reservation_id}` | Repeat. | `200` or `404`: released. `404` with `reservation_released` means that the first request released it. |
| `PUT .../internet` | Repeat. The operation is idempotent. | `internet.enabled` of `GET /access-point/{reservation_id}`. |
| Start a QoS profile | Repeat. | `409 / 1010` means that a profile runs: read `GET /reservations/{reservation_id}/qos/profile`. |
| Stop a QoS profile | Repeat. | `409 / 1011` means that no profile runs: done. |

- Send a maximum of 3 requests in total: the first request and 2 repeats. Wait 2 s before each
  repeat. Then stop and examine the connection to the server. For a reservation, keep the key:
  when the connection is back, repeat with the same key.
- If you make a new key for the repeat of a reservation, the first reservation stays until it
  expires. An **unlimited** reservation then stays until an operator releases it.

## 13. Error scenarios

This section starts from what occurs, not from the answer. Each scenario tells what the API
client sees and what it must do.

| # | Scenario | What the API client sees | What to do |
|---|---|---|---|
| 1 | The token is wrong or missing. | `401` on each operation. | Correct the token. Never repeat with the same token. |
| 2 | All antennas are reserved by other API clients. | `409 / 1005` on the reserve, with `next_available_in`. | Wait `next_available_in` seconds (or 10 s to 60 s if `null`), then reserve again. Stop when your test cannot wait more. |
| 3 | No antenna is free, and an antenna is in USB recovery. | `503 / 1002` with `Retry-After: 10` on the reserve. | Repeat after `Retry-After`. After 10 minutes, STOP. |
| 4 | No antenna is usable, and no recovery runs. | `503 / 1003` on the reserve. | STOP. Read `GET /status` one time and tell an operator. |
| 5 | The service started a short time ago. | `503 / 1003` on the reserve. | Wait 30 s, then reserve one more time. If the answer is the same, STOP. To prevent this scenario, obey the recommendation of [1.4](#14-after-a-start-of-the-service). |
| 6 | The duration is outside the limits. | `422` on the reserve. | Read `reservation_policy` of `GET /antennas`, and correct `duration_seconds`. |
| 7 | The body of the create has an error. | `422` on the create. The message starts with the field. | Correct that field. The server did not touch the antenna. |
| 8 | The antenna cannot do the requested setting (encryption, channel, width, generation). | `422` on the create. | Read the capabilities ([3.1](#31-select-the-type-of-access-point)), and select a setting that the antenna supports. Or release, reserve again, and try a different antenna. |
| 9 | The radio fails one time during the start (for example, hostapd crashes). | `state: starting` for a longer time, then `state: active`. | Nothing. The server starts the radio again. |
| 10 | The radio fails during all the starts. | `404` with `reason: reservation_invalidated` during the poll. | RESERVE AGAIN. Do not release the ID. The new reservation gets a different antenna. |
| 11 | The start fails for a cause that is not the radio (subnet, DHCP, gateway, NAT, captive portal, hostapd configuration). | `200` with `state: start_failed` and `error`. | STOP. Show `error.message` and `error.stage`. The reservation is still valid: release it, or send a create with a different body. To try one different antenna: [8.10](#810-move-to-a-different-antenna-after-start_failed). |
| 12 | The reservation has too little time for the start. | `404` with `reason: reservation_expired` during the poll. | Reserve again with a longer `duration_seconds`. |
| 13 | The poll does not end in the recommended time. | `state: starting` after 180 s (8 minutes on DFS). | Release the reservation, read `GET /status`, and tell an operator. |
| 14 | You send a different create while an access point runs or starts. | `409 / 1008`. | Stop the access point first ([3.3](#33-change-the-settings-of-the-access-point)). |
| 15 | You send the same create two times. | `202` while it starts, `200` when it runs. | Nothing. No second access point starts. |
| 16 | A different operation holds the antenna. | `503 / 1006` with `Retry-After: 2`. | Repeat the same request after `Retry-After`, until the limit of the operation ([14](#14-times-and-timeouts)). |
| 17 | You change the Internet access before the access point runs. | `409 / 1007` on the `PUT`. | Create the access point first, and wait for `state: active`. |
| 18 | The access point fails during the test, and the watchdog repairs it. | `state: restoring_ap`, then `active`. `restarts.ap` increases. A change of the Internet access during the repair answers `503 / 1006`. | Wait. Repeat the change after `Retry-After`. The clients must connect again. Examine if the test is still valid. |
| 19 | The access point fails during the test, and the repair fails. | `state: restore_failed`, or `404` with `reservation_invalidated`. | `restore_failed`: wait, or stop and create again. `404`: RESERVE AGAIN. |
| 20 | The reservation expires during the test. | `404` with `reason: reservation_expired` on each operation. | The access point is gone. Reserve again if necessary. Next time, select a longer duration. |
| 21 | An operator released your reservation. | `404` with `reason: reservation_released`. | DONE. There is nothing to release. Reserve again if necessary. |
| 22 | The stop does not complete (hostapd stuck in the kernel). | `503 / 1012` with `Retry-After: 5` on the stop. Then `409 / 1012` on a create or an Internet request. | Repeat the stop after `Retry-After`, for a maximum of 2 minutes ([14](#14-times-and-timeouts)). Then release the reservation. |
| 23 | The connection to the server is lost during a request. | A timeout or a closed connection. | See [12](#12-what-to-do-after-a-lost-answer). |
| 24 | The server has an unexpected error. | `500`. | STOP. Show `detail.message` and tell an operator. |
| 25 | You use a key again for a different reservation, or after the reservation of the key ended. | `409 / 1014` on the reserve. | Make a new key for each new reservation. |

## 14. Times and timeouts

**Polling intervals:**

| What | Interval | Until |
|---|---|---|
| `GET /access-point/{reservation_id}` during a start (`starting`) | 1 s to 2 s | A result ([10.5](#105-read-the-access-point)). Usual: 0.5 s to 6 s. Worst case with the default time limits: about 80 s (about 100 s if the host routes cannot be read for some seconds), or about 7 minutes on a DFS channel. Worst case on an antenna with a time limit of 30 s (90 s on DFS): about 3 minutes, or about 8 minutes on DFS ([8.4](#84-the-start-in-the-background)). Recommended limit: 180 s, or 8 minutes on DFS. If the operator sets longer time limits, use a longer limit. |
| `GET /access-point/{reservation_id}` during a repair (`restoring_ap`, `restoring_dhcp`, `dhcp_failed`, `restore_failed`) | 1 s to 2 s | `state` is `active` or `reserved`, or the answer is `404`. |
| `GET /access-point/{reservation_id}` while the access point is in use | 5 s to 30 s | The end of the test. Or read `restarts` before and after the test only. |
| `GET /status` | 10 s to 30 s | Always, in a dashboard. The server refreshes its checks every 10 s (`check_interval_seconds`). |

`GET /status` usually runs no host command and answers immediately. If the background checks
are late, the request runs them. Do not poll faster than 1 s.

**Waits before a repeat:**

| Answer | Wait |
|---|---|
| `503 / 1006` | `Retry-After: 2` |
| `503 / 1012` (stop) | `Retry-After: 5` |
| `503 / 1002` (reserve) | `Retry-After: 10` |
| `409 / 1005` (reserve) | `detail.next_available_in` seconds, or a backoff of 10 s to 60 s when it is `null` |
| `503` of the capabilities (no `Retry-After`) | 5 s. A maximum of 3 requests in total: the first request and 2 repeats. |
| A lost answer | 2 s. A maximum of 3 requests in total: the first request and 2 repeats ([12](#12-what-to-do-after-a-lost-answer)). |

In this version, these values are fixed for each code. A later version can change them. Thus always read
the `Retry-After` header: do not write these numbers in the code of the API client.

**Limits of the repeats.** Each answer with `Retry-After` has a time limit. The limit is for the
operation, not for the code: one operation can get different codes. Start the time at the first
request of the operation. For the reserve, a `409 / 1005` answer starts the time again: the wait
for a free antenna has its own limit, the time that your test can wait ([10.2](#102-reserve)).

| Operation | Answers that you repeat | Limit |
|---|---|---|
| `POST /reservations` | `503 / 1002`, `503 / 1006` | 10 minutes |
| `POST /access-point/{reservation_id}`, `GET /access-point/{reservation_id}`, Internet, QoS profile | `503 / 1006` | 2 minutes |
| `DELETE /access-point/{reservation_id}` | `503 / 1006`, `503 / 1012` | 2 minutes. Then release the reservation. |
| `DELETE /reservations/{reservation_id}` | None: the answer is always `200` or `404`. | — |

The `409` answers are not in this table. `409 / 1005` has its own wait ([10.2](#102-reserve)).
The other `409` answers are FIX or WAIT ([10](#10-what-to-do-with-each-answer)).

Obey these rules:

1. Do not count the repeats. Each request can wait in the server before the answer (see the
   table of the longest times below). Thus a number of repeats does not give a time. This rule
   is for the answers with `Retry-After`. After a lost answer, count the requests
   ([12](#12-what-to-do-after-a-lost-answer)).
2. Do not start a repeat if the time now plus `Retry-After` is after the limit. Then change to
   **STOP**.
3. The last request can wait in the server for the longest time of its operation. Thus the
   longest time that an operation can block your API client is the limit plus this time.

**HTTP timeout of the API client.** Use 30 s for each request, and 120 s for the stop and the
release. The HTTP timeout must be longer than the longest time before the server answers (the
table below). If the HTTP timeout is shorter, you do not get the `503` with `Retry-After`: you
get a lost answer.

The table gives the longest time before the server answers.

| Operation | The longest time before the server answers |
|---|---|
| `GET /status`, `GET /antennas...`, `GET /reservations/{reservation_id}` | Immediate: these calls do not wait for an antenna. |
| `POST /reservations` | Usually immediate. While a request with the same `Idempotency-Key` runs: a wait of 10 s (then `503 / 1006`). |
| `POST /access-point/{reservation_id}` | Usually immediate (`202`). Before a `422` for the radio settings, the server reads the radio one more time: some seconds. In its `200` case: a wait of 5 s for the antenna. |
| `GET /access-point/{reservation_id}`, Internet, QoS profile | A wait of 5 s for the antenna (then `503 / 1006`), plus the operation: usually less than 1 s. Internet and the QoS profile also wait for the firewall changes of the other access points. |
| `DELETE /access-point/{reservation_id}` | Usually less than 2 s. 30 s when it cancels a start (then `503 / 1006`). Approximately 60 s when it cancels a start and then repeats a stop that did not complete (then `503 / 1012`). |
| `DELETE /reservations/{reservation_id}` | Usually less than 2 s. 30 s when it cancels a start. It also waits for an operation in progress on the antenna, for example a repair of the watchdog: on a DFS channel, this can be more than 60 s. |

The server does not limit the stop and the release to a fixed time. If the HTTP timeout of
120 s ends, do the procedure for a lost answer ([12](#12-what-to-do-after-a-lost-answer)).

**Idle connections.** The server closes an HTTP connection that is idle for 60 s: more than the
longest polling interval of this section (30 s). If the API client sends a request on a connection
at the moment the server closes it, the request fails with a network error. Thus:

1. Keep an idle connection for less than 60 s in the API client (for example 2 s).
2. If a `GET` fails with a network error, send it again.

## 15. Reference client logic

```python
RESERVE_LIMIT = 600       # s: the limits of the repeats (chapter 14)
ACCESS_POINT_LIMIT = 120  # s: create, read, Internet, QoS profile, stop


def send(call, limit_seconds):
    """Send a request. Repeat it only for an answer with a Retry-After header, until the limit."""
    deadline = monotonic() + limit_seconds
    while True:
        r = call()
        if r.status_code != 503 or "Retry-After" not in r.headers:
            return r
        wait = int(r.headers["Retry-After"])
        if monotonic() + wait > deadline:
            raise GiveUp(r.status_code, r.json())  # Do not start a repeat after the limit.
        sleep(wait)


def send_after_lost_answers(call, limit_seconds):
    """Send a request. After a lost answer, repeat it: 3 requests in total, 2 s apart."""
    for attempt in range(3):
        try:
            return send(call, limit_seconds)
        except TransportError:
            if attempt == 2:
                raise GiveUp("no answer")  # Examine the connection to the server (chapter 12).
            sleep(2)


def reserve(api, duration_seconds, interface=None):
    # One key for this reservation. Each repeat below uses the same key.
    body = {"duration_seconds": duration_seconds, "interface": interface}
    key = {"Idempotency-Key": str(uuid.uuid4())}
    # After a lost answer, the same key never reserves a second antenna.
    r = send_after_lost_answers(
        lambda: api.post("/reservations", json=body, headers=key, timeout=30), RESERVE_LIMIT)
    if r.status_code != 200:
        raise ReserveFailed(r.status_code, r.json())  # 409 / 1005: wait; 1014, 422: fix.
    return r.json()


def create_ap(api, reservation_id, body, poll_limit=180):
    url = f"/access-point/{reservation_id}"
    # After a lost answer, the same body never starts a second access point.
    r = send_after_lost_answers(lambda: api.post(url, json=body, timeout=30), ACCESS_POINT_LIMIT)
    if r.status_code not in (200, 202):
        raise CreateFailed(r.status_code, r.json())  # 422, 409, 404: no automatic retry.
    access_point = r.json()
    limit = monotonic() + poll_limit  # 180 s, or 480 s on a DFS channel
    while access_point["state"] == "starting":
        if monotonic() > limit:
            raise GiveUp("the start did not end")  # Release, read GET /status, tell an operator.
        sleep(1.5)
        r = send_after_lost_answers(lambda: api.get(url, timeout=30), ACCESS_POINT_LIMIT)
        if r.status_code == 404:
            reason = r.json()["detail"]["reason"]
            if reason in ("reservation_invalidated", "reservation_expired"):
                raise ReserveAgain(reason)  # Do not release this ID.
            raise ReservationGone(reason)
        if r.status_code != 200:
            raise GiveUp(r.status_code, r.json())
        access_point = r.json()
    if access_point["state"] != "active":
        # start_failed (see `error`), or `reserved` after a stop: no automatic retry.
        raise CreateFailed(access_point["state"], access_point["error"])
    return access_point
```

**Checklist for the API client:**

1. Send the Bearer token with each request.
2. Reserve with `interface: null`, with a limited duration.
3. Keep `reservation_id`.
4. Use the safe default, or read the capabilities before the create.
5. Send the create, then poll `GET /access-point/{reservation_id}` until `state` is not
   `starting`.
6. Repeat automatically only the answers with `Retry-After`, and `409 / 1005`.
7. Use `detail.code` and `detail.reason` for the logic, and `detail.message` only for display.
8. After `404` with `reservation_invalidated` or `reservation_expired`, reserve again. Do not
   release the old ID.
9. Compare `restarts.ap` before and after the test.
10. Release the reservation at the end.

## 16. What happens on the server

The API client sees only the result. This section helps you to understand it. The details and
the diagrams are in [Architecture](../../architecture.md).

- **Radio failures.** These are a hostapd crash (segfault), a beacon that is rejected during the
  interface setup, a timeout during the preparation of the radio, an antenna that disappears, and
  an access point that does not get to the `ENABLED` state in time. The server retries them
  during the start (a maximum of 5 starts). If all starts fail, the server quarantines the
  antenna and invalidates the reservation (polling: `404`, `reservation_invalidated`).
- **Other failures.** Examples are hostapd that exits with code 1, and an error of the gateway,
  of DHCP or of the captive portal. The server rolls back the start and shows
  `state: start_failed` with `error` (`code` 1013, `stage`). They are not radio failures
  and do not invalidate the reservation.
- **The host does not answer for some seconds.** A driver that waits for its firmware can stop
  the network commands of the host. The server repeats the read of the host routes during the
  start (a maximum of 3 reads). Thus the start can take approximately 20 s more. If the host
  does not answer, the result is `state: start_failed` with `stage: subnet`.
- **`error.stage` can be `null`.** The API client must accept `null` as a value. The action is
  the same as for the other values.
- **Rollback that fails.** If Wi-Lab cannot roll back a failed start, it quarantines the antenna
  and invalidates the reservation immediately (polling: `404`, `reservation_invalidated`). There
  are no more starts.
- **Too little time.** If the reservation expires before the next start can complete, the server
  ends the reservation (polling: `404`, `reservation_expired`).
- **Quarantine and USB recovery.** Wi-Lab can reset a quarantined USB antenna automatically in
  the background. Until Wi-Lab examines it with success, the antenna is `recovering` and cannot
  be reserved. The other antennas stay available. See
  [Architecture](../../architecture.md#8-quarantine-and-automatic-usb-recovery) and the
  [manual recovery procedure](../../architecture.md#82-manual-recovery).

## 17. Swagger UI and the OpenAPI schema

The API reference is generated from the code. It has the schema, the answers and the examples of
each operation, and the same error tables and retry rules as this guide.

| Address | Content |
|---|---|
| `http://<host>:8080/docs` | Swagger UI. It can send requests. |
| `http://<host>:8080/redoc` | ReDoc. The same contract, read only. |
| `http://<host>:8080/openapi.json` | The OpenAPI schema, for client generators. |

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
