# API getting started (4.0.1)

This guide is for developers who write a simple Wi-Lab API client. It tells you which operations
to call, in which sequence, and what to do with each answer. Use it together with the Swagger UI
(`/docs`) and the OpenAPI schema (`/openapi.json`). This guide does not show code.

With this guide, an API client can do three tasks:

1. Reserve an antenna. The server selects the antenna.
2. Create an access point of each type that the API permits.
3. Enable and disable the Internet access of the access point.

| If you look for | Read |
|---|---|
| The schema, the fields and the examples of each operation | Swagger UI (`http://<host>:8080/docs`) or `http://<host>:8080/openapi.json` |
| The meaning of each error code | [Error codes](error-codes.md) |
| All the rules, the sequence diagram and the special cases | [Access point creation procedure](ap-creation-procedure.md) |

In this guide, "client" is a Wi-Fi station that connects to the access point. "API client" is
the program that calls the API.

## 1. Before you start

### 1.1 What the API client needs

- **The base URL.** All operations are below `http://<host>:8080/api/v2`. `8080` is `api_port`
  of the example configuration.
- **The token.** Send the header `Authorization: Bearer <auth_token>` with each request. The
  operator of the server gives you `auth_token`.
- **JSON with strict types.** Send numbers as numbers and booleans as booleans. Do not send a
  field that the schema does not have. If you do, the answer is `422`.
- **An HTTP timeout.** Use 30 s for each request. Use 60 s for the two `DELETE` operations.

### 1.2 The operations that a simple API client uses

A simple API client needs only the reservation operations and the access point operations.

| Step | Operation | `operationId` | Necessary |
|---|---|---|---|
| Reserve an antenna | `POST /reservations` | `create_reservation` | Yes |
| Create the access point | `POST /access-point/{reservation_id}` | `create_access_point` | Yes |
| Read the access point (and poll the start) | `GET /access-point/{reservation_id}` | `get_access_point` | Yes |
| Enable or disable the Internet access | `PUT /access-point/{reservation_id}/internet` | `set_internet` | Only for task 3 |
| Stop the access point and keep the antenna | `DELETE /access-point/{reservation_id}` | `stop_access_point` | No |
| Release the antenna (also stops the access point) | `DELETE /reservations/{reservation_id}` | `release_reservation` | Yes |

### 1.3 `GET /status` and `GET /antennas`: when to use them

A simple API client does not need these two operations in the usual flow. Use them only in the
cases of this table.

| Operation | Use it when | Do not use it to |
|---|---|---|
| `GET /antennas/{interface}/capabilities` | You want an access point that is not the safe default of [4.1](#41-select-the-type-of-access-point). It tells you what the antenna of your reservation can do. | Select an antenna. The server selects it. |
| `GET /antennas` | You want the limits of `duration_seconds` (`reservation_policy`). For a lost answer of `POST /reservations`, use the key ([3.3](#33-if-the-answer-is-lost)), not this operation. | Find a free antenna before you reserve. A different API client can take it first. Reserve, and handle the answer. |
| `GET /status` | You must tell an operator about a problem (action **STOP**). Read it one time and show `service.health` and `service.degraded_reasons` with your message. | Poll it in a simple API client. A dashboard polls it every 10 s to 30 s. See the [procedure, 2.8](ap-creation-procedure.md#28-service-health-degraded-and-quarantined-antennas). |

**Do not use `reservation_id` values that you read in `GET /antennas`.** Every API client can see
them. Use only the `reservation_id` of your reservations.

### 1.4 The creation of an access point in two diagrams

**Diagram 1** shows the usual flow, from the reservation to the release. `id` is the
`reservation_id`. Each request has the header `Authorization: Bearer <token>`. The details of each
step are in sections [3](#3-task-1-reserve-an-antenna) to [6](#6-stop-and-release).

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
    loop Every 1 s to 2 s, while state is starting (limit 120 s, 8 minutes on DFS)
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

**Diagram 2** shows each answer of the creation, and the action for each answer. The actions
(REPEAT, FIX, WAIT, RESERVE AGAIN, STOP) are in [2.2](#22-the-six-actions).

```mermaid
sequenceDiagram
    autonumber
    participant C as API client
    participant W as Wi-Lab API

    Note over C,W: Step 1 - reserve
    Note over C: Make a new Idempotency-Key one time. Each repeat uses the same key
    loop Until 200, or until the API client stops
        C->>W: POST /reservations, header Idempotency-Key {"duration_seconds": 600, "interface": null}
        alt 200
            W-->>C: reservation_id, interface
            Note over C: DONE. Go to step 2
        else 409 / 1005 all antennas reserved
            W-->>C: next_available_in
            Note over C: REPEAT after next_available_in<br/>(10 s to 60 s if null)
        else 503 / 1002 + Retry-After 10
            W-->>C: an antenna is in recovery
            Note over C: REPEAT after Retry-After (maximum 10 minutes)
        else 503 / 1006 + Retry-After 2
            W-->>C: a request with the same key still runs
            Note over C: REPEAT after Retry-After, with the same key
        else 409 / 1014
            W-->>C: the key has a different body, or its reservation ended
            Note over C: FIX. A new reservation needs a new key
        else 503 / 1003
            W-->>C: no antenna is usable
            Note over C: STOP. After a service start: wait 30 s and reserve one more time
        else 422
            W-->>C: duration_seconds outside the limits
            Note over C: FIX the body
        else lost answer
            Note over C: REPEAT the same body with the same key (section 3.3)
        end
    end

    Note over C,W: Step 2 - create
    C->>W: POST /access-point/{id} {body}
    alt 202 state starting
        W-->>C: the start runs
        Note over C: WAIT. Go to step 3
    else 200
        W-->>C: the same body already runs
        Note over C: DONE
    else 422
        W-->>C: the message starts with the refused field
        Note over C: FIX that field. The antenna is not touched
    else 409 / 1008
        W-->>C: an access point with other settings runs or starts
        Note over C: FIX. DELETE /access-point/{id}, then create again
    else 409 / 1009
        W-->>C: the watchdog repairs the access point
        Note over C: WAIT until state is active or reserved
    else 409 / 1012
        W-->>C: the last stop did not complete
        Note over C: FIX. Repeat DELETE /access-point/{id} until 200, then create
    else 404 reservation_invalidated or reservation_expired
        W-->>C: the id is no longer valid
        Note over C: RESERVE AGAIN. Do not release the id
    else lost answer
        Note over C: Send the SAME body again.<br/>The same body never starts a second access point
    end

    Note over C,W: Step 3 - poll the result
    loop Every 1 s to 2 s, while state is starting
        C->>W: GET /access-point/{id}
        alt 200 state starting
            W-->>C: the start runs
            Note over C: WAIT
        else 200 state active
            W-->>C: the access point
            Note over C: DONE
        else 200 state start_failed + error
            W-->>C: error.code 1013, error.stage, error.message
            Note over C: STOP. Show the message. The reservation is still valid:<br/>release it, or create again with a different body
        else 404 reservation_invalidated
            W-->>C: all the starts failed, the antenna is quarantined
            Note over C: RESERVE AGAIN. Do not release the id
        else 404 reservation_expired
            W-->>C: too little time for the start
            Note over C: RESERVE AGAIN with a longer duration
        else 503 / 1006 + Retry-After 2
            W-->>C: the antenna is busy, nothing changed
            Note over C: REPEAT after Retry-After
        end
    end
    opt The poll goes past the limit (120 s, 8 minutes on DFS)
        C->>W: DELETE /reservations/{id}
        W-->>C: 200 released, the start is cancelled
        Note over C: STOP. Read GET /status one time and tell an operator
    end
```

## 2. How to identify an error

### 2.1 Read each answer in this sequence

1. Read the HTTP status.
2. If the answer has a `Retry-After` header, the error is temporary. Wait that number of seconds,
   then send the same request again.
3. If the status is `4xx` or `5xx`, read `detail.code` and `detail.reason` of the body:

   ```json
   {"detail": {"code": 1006, "reason": "device_busy", "message": "text for display"}}
   ```

4. If the status is `404` on an operation with a `reservation_id`, read `detail.reason`. It tells
   why the reservation ended.
5. If the status is `200` on `GET /access-point/{reservation_id}`, read `state`. A failed start
   is **not** an HTTP error: it is `state: start_failed`, with the object `error`.

Use the HTTP status, `detail.code` and `detail.reason` for the logic of the API client. Use
`detail.message` only to show it to a person. The message can change between versions.

### 2.2 The six actions

Each answer leads to one of six actions. The [Error codes](error-codes.md) and the
[procedure](ap-creation-procedure.md#31-what-to-do-with-each-answer) use the same words.

| Action | What the API client does |
|---|---|
| **DONE** | Continue with the next step. |
| **WAIT** | The server works on it. Send nothing that changes the access point. Read `GET /access-point/{reservation_id}` again at the polling interval. |
| **REPEAT** | Send the **same** request again after the given time. Only this action permits an automatic retry. |
| **FIX** | The request or the state is wrong. Change it. Never send the same request again. |
| **RESERVE AGAIN** | The reservation ID is no longer valid. Stop its use. **Do not release it.** Reserve again if you still need an access point. You can get a different antenna. |
| **STOP** | The API client cannot solve the problem. Show `detail.message`, read `GET /status` one time, and tell an operator. |

### 2.3 The main errors

These are the errors that a simple API client can see. All the codes are in
[Error codes](error-codes.md).

| HTTP | `code` | `reason` | Where | What it tells you | Action |
|---|---|---|---|---|---|
| `401` | `401` | `unauthorized` | All | The token is missing or wrong. | FIX |
| `422` | `422` | `validation_error` | Operations with a body | The body is not valid, or the antenna cannot do what you ask. The message starts with the field: `radio.channel_width: ...`. | FIX |
| `409` | `1005` | `no_device_available` | Reserve | All antennas are reserved. | REPEAT after `detail.next_available_in` |
| `503` | `1002` | `device_recovering` | Reserve | No antenna is free, and an antenna is in recovery. Has `Retry-After`. | REPEAT |
| `503` | `1003` | `device_unavailable` | Reserve | No antenna is usable, and no recovery runs. | STOP |
| `503` | `1006` | `device_busy` | Access point operations | A different operation holds the antenna. The server changed nothing. Has `Retry-After`. | REPEAT |
| `409` | `1007` | `access_point_not_active` | Internet, stop | No access point runs on this reservation. | FIX (for a stop: DONE) |
| `409` | `1008` | `access_point_already_active` | Create | An access point with different settings runs or starts. | FIX |
| `409` | `1009` | `restoration_in_progress` | Create | The watchdog repairs the access point. | WAIT |
| `503` | `1012` | `stop_incomplete` | Stop | The stop did not complete. Has `Retry-After`. | REPEAT |
| `409` | `1012` | `stop_incomplete` | Create, Internet | The last stop did not complete. | FIX: repeat the stop first |
| `404` | `404` | `reservation_invalidated` | All with a `reservation_id` | The antenna failed and the server quarantined it. | RESERVE AGAIN |
| `404` | `404` | `reservation_expired` | All with a `reservation_id` | The reservation expired. | RESERVE AGAIN |
| `404` | `404` | `reservation_released`, `reservation_not_found` | All with a `reservation_id` | The reservation was released, or the ID was never valid. | DONE: nothing to release |
| `200` | `1013` in `error` | `startup_failed` | `GET /access-point/{reservation_id}` | The start failed for a cause that is not the radio. The reservation is still valid. | STOP (no automatic retry) |
| `500` | `500` | `internal_server_error` | All | An unexpected server error. | STOP |

### 2.4 The retry rules in short

1. Repeat automatically only an answer with a `Retry-After` header: `503` with code `1002`,
   `1006` or `1012`. Always read the value of the header. Do not write the numbers in the code.
2. Repeat `409 / 1005` after `detail.next_available_in` seconds. If it is `null`, use a backoff
   of 10 s to 60 s.
3. Never repeat a `401`, `422`, `500`, `503 / 1003` or a different `409`.
4. Never repeat a create because the start failed. The server already retried the radio
   failures.
5. A lost answer (timeout, closed connection) is not an answer of the server. The action depends
   on the operation. Each task section tells you what to do.

The server sets no limit on the number of repeats. The maximums in this guide are
recommendations. After the maximum, change to **STOP**.

## 3. Task 1: reserve an antenna

### 3.1 Procedure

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
4. If the answer is `200`, keep `reservation_id` and `interface`.

| Input | Location | Required | Value |
|---|---|---|---|
| `duration_seconds` | Body | Yes | The duration in seconds. The limits are in `reservation_policy` of `GET /antennas`. |
| `interface` | Body | No (default `null`) | `null`: the server selects the antenna. An interface name: that antenna only. |
| `Idempotency-Key` | Header | Yes | A new random UUID for each new reservation (8 to 64 characters: letters, digits, `-` and `_`). Use the same value for each repeat of this reservation, with the same body. |

The key prevents a second reservation when you repeat a request. The full rules, and an example,
are in the [procedure, 1.1](ap-creation-procedure.md#11-the-idempotency-key).

Select a limited duration that is sufficient for the full test. A create or a restart of the
access point never extends the reservation. At `expires_at`, the server stops the access point
and frees the antenna. Do not use `duration_seconds: 0` (unlimited) in a simple API client: if
the API client stops before the release, the antenna stays reserved until an operator releases it.

### 3.2 Answers

| Answer | Action | Wait before the repeat | Maximum | What to do |
|---|---|---|---|---|
| `200` | DONE | — | — | Keep `reservation_id` and `interface`. Go to task 2. |
| `409 / 1005` | REPEAT | `detail.next_available_in` seconds. If `null`: 10 s to 60 s. | The time that your test can wait | All antennas are reserved. This is usual contention. The wait is an estimate. Use the same key. |
| `409 / 1014` | FIX | — | — | The key was used with a different body, or its reservation ended (`detail.ended_reason`). Make a new key for a new reservation. |
| `503 / 1002` | REPEAT | `Retry-After` (10 s) | 60 times (10 minutes) | An antenna is in recovery (USB reset). It can come back. Use the same key. |
| `503 / 1006` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | A request with the same key still runs. Use the same key. |
| `503 / 1003` | STOP | — | — | No antenna is usable. One exception: immediately after a start of the service, wait 30 s for the discovery of the antennas, then reserve one more time. |
| `422` | FIX | — | — | `duration_seconds` is outside the limits (the limits are in `reservation_policy` of `GET /antennas`), or the header `Idempotency-Key` is missing or not valid. |
| `401` | FIX | — | — | Correct the token. |

### 3.3 If the answer is lost

**Send the same body again, with the same header `Idempotency-Key`.** Do not make a new key.

1. Wait 2 s.
2. Send the same request again. Repeat a maximum of 3 times.
3. If the first request reserved an antenna, the answer is `200` with the same
   `reservation_id`. The server does not reserve a second antenna.
4. If the first request did not arrive, the server does the request now. The answer is in
   [3.2](#32-answers), as for a first request.
5. If the answer is `409 / 1014` with an `ended_reason`, the first request reserved an antenna,
   and that reservation ended. Make a new key and reserve again.
6. If you get no answer after 3 repeats, stop and tell an operator. Keep the key: when the
   server answers again, repeat with the same key.

If your API client can stop and start again during a test, write the key to a file before you
send the reservation. After the start, repeat the request with that key. If the key is lost, you
cannot get the reservation back: the antenna stays reserved until the reservation expires.

The server keeps a key while its reservation is valid, and for one hour after the reservation
ends.

## 4. Task 2: create an access point

### 4.1 Select the type of access point

The body of the create has four sections. Only `radio` and `wifi` are necessary.

```json
{
  "radio": {"band": "2.4ghz", "channel": 6, "tx_power_level": 4},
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

**Each type of access point.** Change these fields. The full rules of each field are in Swagger
and in the [procedure, 2.2](ap-creation-procedure.md#22-build-the-request).

| What you want | Fields | Values |
|---|---|---|
| The encryption | `wifi.security.encryption`, `wifi.security.password` | `open` (no password), `wpa2`, `wpa3`, `wpa2-wpa3`, `wpa1` (legacy, not secure). The password has 8 to 63 bytes. |
| The band and the channel | `radio.band`, `radio.channel` | `2.4ghz` or `5ghz`, and a channel of that band. |
| The Wi-Fi generation | `radio.wifi_generation` | `4` (802.11n, default), `5` (802.11ac, 5 GHz only), `6` (802.11ax). |
| The channel width | `radio.channel_width` | `20` (default), `40`, `80` (5 GHz only, with generation 5 or 6). |
| Only clients of the selected generation | `radio.enable_generation_fallback` | `false`. The default is `true`. Not permitted with `wpa1`. |
| A hidden SSID | `wifi.hidden` | `true` |
| A captive portal | `captive_portal.enabled` | `true`. See the [procedure, 2.7](ap-creation-procedure.md#27-captive-portal). |
| Internet access at the start | `internet.enabled` | `true` or `false`. If you omit it, the server configuration gives the value. |
| The TX power | `radio.tx_power_level` | Always send `4`. This setting is not stable in 4.0.0. |

**Rules between the fields:**

- `wpa1` accepts only `wifi_generation` 4 at 20 MHz.
- On 5 GHz, a channel of 40 MHz or 80 MHz is a fixed block of channels. Each channel of the
  block must be enabled on the antenna.
- Channels 52 to 144 on 5 GHz are DFS channels. The start waits about 60 s for the radar check.
  A simple API client must avoid them, or accept a start of some minutes.

**When the settings are not the safe default**, read the capabilities of your antenna first:

1. Send `GET /antennas/{interface}/capabilities`. `interface` comes from the answer of the
   reservation.
2. Make sure that `encryptions` contains your encryption.
3. Select a band in `bands`.
4. Select a Wi-Fi generation in `wifi_generations` of that band.
5. Select a width in `channel_widths` of that generation.
6. Select a channel whose `channel_widths` contains that width.

The create accepts each combination that you make in this way. The capabilities do not change
for an antenna. You can keep them for the duration of the reservation.

| Answer of the capabilities | Action | What to do |
|---|---|---|
| `200` | DONE | Build the body. |
| `503` (no `Retry-After`) | REPEAT | The radio cannot be read now. Repeat after 5 s, a maximum of 3 times. Then use the safe default, or release and reserve again. |
| `404` | RESERVE AGAIN | Not expected with the `interface` of your reservation. Release the reservation and reserve again. |

If you do not read the capabilities, the create can answer `422`. The message names the field
that the antenna cannot use. Then change that field (FIX). The server did not touch the antenna.

### 4.2 Procedure

The create is asynchronous. The `POST` answers immediately, and the access point starts in the
background. The diagrams of [1.4](#14-the-creation-of-an-access-point-in-two-diagrams) show this
procedure.

1. Send `POST /access-point/{reservation_id}` with the body.
2. If the answer is `202`, the start runs. Go to step 3. For other answers, see
   [4.3](#43-answers-of-the-create).
3. Read `GET /access-point/{reservation_id}` every 1 s to 2 s.
4. Stop at the first result that is not `state: starting`. See [4.4](#44-results-of-the-poll).

Times from the `202` to the result:

| Channel | Usual | Worst case | Recommended limit for the poll |
|---|---|---|---|
| 2.4 GHz, and 5 GHz that is not DFS | 0.5 s to 6 s | about 80 s | 120 s |
| 5 GHz DFS (52 to 144) | about 60 s | about 7 minutes | 8 minutes |

During the start, the server can start the radio again a maximum of 5 times. The API client does
nothing during these starts. It sees only `state: starting` for a longer time.

If the poll goes past the recommended limit, this is not a usual behavior. Do these steps:

1. Send `DELETE /reservations/{reservation_id}`. The release cancels the start.
2. Read `GET /status` one time.
3. Tell an operator (STOP).

### 4.3 Answers of the create

| Answer | Action | Wait before the repeat | Maximum | What to do |
|---|---|---|---|---|
| `202`, `state: starting` | WAIT | — | — | Poll ([4.4](#44-results-of-the-poll)). |
| `200` | DONE | — | — | An access point with the same body already runs. The server restarted nothing. |
| `422` | FIX | — | — | The message starts with the refused field. Correct it. The server did not touch the antenna. |
| `409 / 1008` | FIX | — | — | An access point with different settings runs or starts. To replace it, see [4.6](#46-change-the-settings-of-the-access-point). |
| `409 / 1009` | WAIT | — | — | The watchdog repairs the access point. Poll until `state` is `active` or `reserved`. Create again only if `state` is `reserved`. |
| `409 / 1012` | FIX | — | — | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`, then create. |
| `503 / 1006` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | Only for the same body on an access point that runs. Nothing changed. |
| `404` | See [2.3](#23-the-main-errors) | — | — | Read `detail.reason`. |

### 4.4 Results of the poll

| Answer of `GET /access-point/{reservation_id}` | Action | What to do |
|---|---|---|
| `200`, `state: starting` | WAIT | Read again after 1 s to 2 s. |
| `200`, `state: active` | DONE | The access point is up and DHCP runs. The clients can connect. |
| `200`, `state: start_failed` | STOP | The start failed, and the cause is not the radio. Show `error.message`, and record `error.stage`. The reservation is still valid. Do not retry automatically. Send a new create only after you change the cause, or release the reservation. |
| `404`, `reason: reservation_invalidated` | RESERVE AGAIN | All the starts failed because of the radio. The server quarantined the antenna. Do not release the ID. |
| `404`, `reason: reservation_expired` | RESERVE AGAIN | The reservation expired, or it had too little time for the next start. Reserve with a longer duration. |
| `503 / 1006` | REPEAT | Not expected during a start. Repeat after `Retry-After`. |

`error.stage` tells which part of the start failed: `hostapd`, `interface`, `gateway`, `dhcp`,
`captive_portal`, `nat`, `internet_block`, `isolation` or `host_guard`. A simple API client only
shows it.

### 4.5 If the answer is lost

The create is safe to repeat with the same body. The same body never starts a second access
point.

1. Send the same `POST /access-point/{reservation_id}` again, with the same body.
2. If the answer is `202`, the start runs. Poll.
3. If the answer is `200`, the access point runs. DONE.

As an alternative, read `GET /access-point/{reservation_id}`. If `state` is `reserved`, the
request did not arrive. Send it again.

Repeat a maximum of 3 times, with 2 s between the repeats. Then examine the connection to the
server.

### 4.6 Change the settings of the access point

The create does not change an access point that runs. A different body answers `409 / 1008`.

1. Send `DELETE /access-point/{reservation_id}`. The reservation stays valid.
2. If the answer is `200` or `409 / 1007`, the access point is stopped.
3. Send the create with the new body, and poll.

The answers of the stop are in [6.1](#61-stop-the-access-point-and-keep-the-antenna).

## 5. Task 3: enable and disable the Internet access

### 5.1 Procedure

You can set the Internet access in two ways:

- **At the start.** Send `internet.enabled` in the body of the create.
- **While the access point runs.** Send `PUT /access-point/{reservation_id}/internet`:

  ```json
  {"enabled": false}
  ```

1. Make sure that the access point runs (`state: active`).
2. Send the `PUT` with `{"enabled": true}` or `{"enabled": false}`.
3. If the answer is `200`, the body is the new state, `{"enabled": ...}`.

With `enabled: false`, the server also cuts the open connections of the clients. The clients stay
connected to the access point. The operation is idempotent: the same body two times gives the
same result.

### 5.2 Answers

| Answer | Action | Wait before the repeat | Maximum | What to do |
|---|---|---|---|---|
| `200` | DONE | — | — | The body is the new state. |
| `422` | FIX | — | — | The body must be `{"enabled": true}` or `{"enabled": false}`, with a JSON boolean and no other field. |
| `409 / 1007` | FIX | — | — | No access point runs. Create it first. |
| `409 / 1012` | FIX | — | — | The last stop did not complete. Repeat `DELETE /access-point/{reservation_id}` until `200`. |
| `503 / 1006` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | A different operation holds the antenna. Nothing changed. If the access point is `starting` or `restoring_ap`, wait for `state: active` first. |
| `500` | STOP | — | — | The server did not apply the firewall rules. The state did not change. |
| `404` | See [2.3](#23-the-main-errors) | — | — | Read `detail.reason`. |

### 5.3 If the answer is lost

Send the same `PUT` again. The operation is idempotent. To know the state, read
`internet.enabled` of `GET /access-point/{reservation_id}`.

## 6. Stop and release

### 6.1 Stop the access point and keep the antenna

This step is optional. Use it to change the settings ([4.6](#46-change-the-settings-of-the-access-point)),
or to stop the access point and keep the antenna for a subsequent test.

| Answer of `DELETE /access-point/{reservation_id}` | Action | Wait before the repeat | Maximum | What to do |
|---|---|---|---|---|
| `200` | DONE | — | — | The access point is stopped. A start that runs is cancelled. `start_failed` is cleared. |
| `409 / 1007` | DONE | — | — | No access point runs. |
| `503 / 1006` | REPEAT | `Retry-After` (2 s) | 30 times (60 s) | The antenna is busy. Repeat until `200` or `409 / 1007`. |
| `503 / 1012` | REPEAT | `Retry-After` (5 s) | 12 times (60 s) | The stop did not complete (hostapd stuck in the kernel). Rare. After the maximum, release the reservation. |
| `404` | DONE | — | — | The reservation ended. The server stopped the access point with it. |

If the answer is lost, repeat the stop. `409 / 1007` then means that the first request stopped
the access point.

### 6.2 Release the reservation

Always release the reservation at the end of the test. The release also stops the access point.
A separate stop is not necessary.

1. Send `DELETE /reservations/{reservation_id}`.
2. If the answer is `200` or `404`, the reservation is released.

**The release never fails.** `200` means that the ID is no longer valid. If the server cannot
clean the antenna, it keeps the antenna and repeats the cleanup. The API client does nothing. If
the answer is lost, repeat the release. `404` with `reservation_released` then means that the
first request released it.

**Exception:** after `404` with `reservation_invalidated` or `reservation_expired`, do not send
the release. There is nothing to release.

## 7. While the access point runs

The watchdog of Wi-Lab examines each access point about every 5 seconds. It repairs a failed
access point with the same settings and the same reservation. The API client does not need to
poll continuously. Do these two steps:

1. Before the test, read `GET /access-point/{reservation_id}` and record `restarts.ap`.
2. After the test, read it again. If `restarts.ap` increased, the access point stopped for a
   short time, and the clients disconnected. It is possible that you must do the test again.

If you read the access point during the test, these values of `state` can occur:

| `state` | Action | What to do |
|---|---|---|
| `active` | DONE | Use the access point. |
| `restoring_ap`, `restoring_dhcp`, `dhcp_failed` | WAIT | The watchdog repairs the access point. Do not send a create. Poll every 1 s to 2 s until `state` is `active`. |
| `restore_failed` | WAIT | The access point is down. The watchdog retries with a backoff. Poll, or send `DELETE /access-point/{reservation_id}` and create again. |
| `stop_failed` | FIX | Repeat `DELETE /access-point/{reservation_id}`. |

If a repair fails because of the radio, the server quarantines the antenna immediately. There is
no notification. The next call with the ID answers `404` with `reason: reservation_invalidated`.
Reserve again.

## 8. Error scenarios

This section starts from what occurs, not from the answer. Each scenario tells what the API
client sees and what it must do.

| # | Scenario | What the API client sees | What to do |
|---|---|---|---|
| 1 | The token is wrong or missing. | `401` on each operation. | Correct the token. Never repeat with the same token. |
| 2 | All antennas are reserved by other API clients. | `409 / 1005` on the reserve, with `next_available_in`. | Wait `next_available_in` seconds (or 10 s to 60 s if `null`), then reserve again. Stop when your test cannot wait more. |
| 3 | No antenna is free, and an antenna is in USB recovery. | `503 / 1002` with `Retry-After: 10` on the reserve. | Repeat after `Retry-After`. After 10 minutes, STOP. |
| 4 | No antenna is usable, and no recovery runs. | `503 / 1003` on the reserve. | STOP. Read `GET /status` one time and tell an operator. |
| 5 | The service started a short time ago. | `503 / 1003` on the reserve. | Wait 30 s, then reserve one more time. If the answer is the same, STOP. |
| 6 | The duration is outside the limits. | `422` on the reserve. | Read `reservation_policy` of `GET /antennas`, and correct `duration_seconds`. |
| 7 | The body of the create has an error. | `422` on the create. The message starts with the field. | Correct that field. The server did not touch the antenna. |
| 8 | The antenna cannot do the requested setting (encryption, channel, width, generation). | `422` on the create. | Read the capabilities ([4.1](#41-select-the-type-of-access-point)), and select a setting that the antenna supports. Or release, reserve again, and try a different antenna. |
| 9 | The radio fails one time during the start (for example, hostapd crashes). | `state: starting` for a longer time, then `state: active`. | Nothing. The server starts the radio again. |
| 10 | The radio fails during all the starts. | `404` with `reason: reservation_invalidated` during the poll. | RESERVE AGAIN. Do not release the ID. The new reservation gets a different antenna. |
| 11 | The start fails for a cause that is not the radio (DHCP, gateway, NAT, captive portal, hostapd configuration). | `200` with `state: start_failed` and `error`. | STOP. Show `error.message` and `error.stage`. The reservation is still valid: release it, or send a create with a different body. |
| 12 | The reservation has too little time for the start. | `404` with `reason: reservation_expired` during the poll. | Reserve again with a longer `duration_seconds`. |
| 13 | The poll does not end in the recommended time. | `state: starting` after 120 s (8 minutes on DFS). | Release the reservation, read `GET /status`, and tell an operator. |
| 14 | You send a different create while an access point runs or starts. | `409 / 1008`. | Stop the access point first ([4.6](#46-change-the-settings-of-the-access-point)). |
| 15 | You send the same create two times. | `202` while it starts, `200` when it runs. | Nothing. No second access point starts. |
| 16 | A different operation holds the antenna. | `503 / 1006` with `Retry-After: 2`. | Repeat the same request after `Retry-After`. Maximum 30 times. |
| 17 | You change the Internet access before the access point runs. | `409 / 1007` on the `PUT`. | Create the access point first, and wait for `state: active`. |
| 18 | The access point fails during the test, and the watchdog repairs it. | `state: restoring_ap`, then `active`. `restarts.ap` increases. | Wait. The clients must connect again. Examine if the test is still valid. |
| 19 | The access point fails during the test, and the repair fails. | `state: restore_failed`, or `404` with `reservation_invalidated`. | `restore_failed`: wait, or stop and create again. `404`: RESERVE AGAIN. |
| 20 | The reservation expires during the test. | `404` with `reason: reservation_expired` on each operation. | The access point is gone. Reserve again if necessary. Next time, select a longer duration. |
| 21 | An operator released your reservation. | `404` with `reason: reservation_released`. | DONE. There is nothing to release. Reserve again if necessary. |
| 22 | The stop does not complete (hostapd stuck in the kernel). | `503 / 1012` with `Retry-After: 5` on the stop. Then `409 / 1012` on a create or an Internet request. | Repeat the stop after `Retry-After`. After 12 times, release the reservation. |
| 23 | The connection to the server is lost during a request. | A timeout or a closed connection. | It depends on the operation. Reserve: [3.3](#33-if-the-answer-is-lost). Create: [4.5](#45-if-the-answer-is-lost). Internet: [5.3](#53-if-the-answer-is-lost). Stop and release: repeat. `GET`: repeat. |
| 24 | The server has an unexpected error. | `500`. | STOP. Show `detail.message` and tell an operator. |
| 25 | You use a key again for a different reservation, or after the reservation of the key ended. | `409 / 1014` on the reserve. | Make a new key for each new reservation. |

## 9. Summary of the times

| What | Value |
|---|---|
| HTTP timeout | 30 s. For the two `DELETE` operations: 60 s. |
| Poll of a start | Every 1 s to 2 s. Limit: 120 s (8 minutes on DFS). |
| Poll during a repair of the watchdog | Every 1 s to 2 s, until `state` is `active`. |
| Read of the access point during a test | Before and after the test. If you poll: every 5 s to 30 s. |
| Repeat after `503` | The value of `Retry-After`: 2 s (`1006`), 5 s (`1012`), 10 s (`1002`). |
| Repeat after `409 / 1005` | `detail.next_available_in`, or 10 s to 60 s. |
| Repeat after a lost answer | A maximum of 3 times, with 2 s between the repeats. |
| Repeat of the capabilities after `503` | 5 s, a maximum of 3 times. |

## 10. Checklist for the API client

1. Send the Bearer token with each request.
2. Reserve without `interface`, with a limited duration.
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
