# API input reference

This document gives, for each API operation, every input that the API client can send: the path
parameters, the headers and the fields of the body. Use it to know exactly which data each
operation needs and accepts.

| If you look for | Read |
|---|---|
| The answers, the examples and the error tables of each operation | Swagger UI (`http://<host>:8080/docs`) |
| The sequence of the operations and the retry rules | [Access point creation procedure](ap-creation-procedure.md) |
| A short guide for a simple API client | [API getting started](api-getting-started-4.1.0.md) |
| The meaning of each error code | [Error codes](error-codes.md) |

A unit test (`tests/unit-tests/test_api_md.py`) compares this document with the OpenAPI schema:
each field, its requirement, its default and its values must agree.

## Rules for all the operations

- All the paths start with `/api/v2`.
- Each operation needs the header `Authorization: Bearer <auth_token>`. A wrong or missing token
  gives `401`. This header is not in the tables below.
- Each body is JSON. The server refuses an unknown field and a wrong JSON type with `422`. For
  example, `"120"` is not an integer, and `1` is not a boolean.
- Always send all the fields of a body, also the optional ones. Send `null` or the default for an
  optional field that you do not use. Then the body shows all the settings.

How to read the tables:

| Column | Meaning |
|---|---|
| Field | The name of the parameter. A body field has its full path, with dots: `radio.band`. |
| Location | `path`, `header` or `body`. |
| Type and values | The JSON type and the permitted values. |
| Required | `yes`: the server refuses the request without it. `no`: you can omit it. `conditional`: the Rules column tells when it is necessary. |
| Default | The value that the server uses when the field is missing. `—`: the field is required. |
| Rules | The conditions, and the relations with other fields. |

## Reservation

### `create_reservation`

`POST /reservations`: reserve an antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `duration_seconds` | body | integer | yes | — | `0`: unlimited, only if `reservation_policy.allow_unlimited` of `GET /antennas` is `true`. Other values: from `reservation_policy.min_seconds` to `reservation_policy.max_seconds`. Else `422`. |
| `interface` | body | string or `null` | no | `null` | `null`: the server selects a free antenna. An `interface` from `antennas[]` of `GET /antennas`: the server reserves that antenna, or answers an error (`409 / 1005` if it is reserved, `503 / 1002` or `1003` if it is quarantined, `422` if it is not an antenna of Wi-Lab). |
| `Idempotency-Key` | header | string, pattern `^[A-Za-z0-9_-]{8,64}$` | yes | — | A new random UUID for each new reservation. Each repeat of the same reservation uses the same key and the same body: the answer is the same reservation, never a second antenna. The same key with a different `duration_seconds` or `interface`, or with a reservation that ended, answers `409 / 1014`. While a request with the same key runs: a wait of 10 s, then `503 / 1006`. Missing or not valid: `422`. Rules: [procedure, 1.1](ap-creation-procedure.md#11-the-idempotency-key). |

### `get_reservation`

`GET /reservations/{reservation_id}`: read a reservation.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. If the reservation does not exist, the answer is `404` with a `reason`. |

### `release_reservation`

`DELETE /reservations/{reservation_id}`: stop the access point and release the antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

### `release_all_reservations`

`DELETE /reservations/all`: release all the reservations. For maintenance only. An API client
must not use it.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `X-Confirm-Password` | header | string or `null` | conditional | `null` | Must agree with `protected_commands_password` of the server configuration. If it is missing or wrong, the answer is `403`. If the server configuration has no password, the operation is disabled (`403`). |

## Antennas and status

### `get_status`

`GET /status`: read the health of the service. No parameters.

### `list_antennas`

`GET /antennas`: read all the antennas and the reservation policy. No parameters.

### `get_antenna`

`GET /antennas/{interface}`: read one antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `interface` | path | string | yes | — | An `interface` from `antennas[]` of `GET /antennas`. Else `404`. |

### `get_antenna_capabilities`

`GET /antennas/{interface}/capabilities`: read what the antenna can do (encryptions, bands,
Wi-Fi generations, channel widths, channels).

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `interface` | path | string | yes | — | An `interface` from `antennas[]` of `GET /antennas`. Else `404`. |

## Access point

### `create_access_point`

`POST /access-point/{reservation_id}`: create and start the access point. The answer is `202`.
Then read `GET /access-point/{reservation_id}` until `state` is not `starting`.

If the antenna cannot do what the body asks, the answer is `422`. The message starts with the
path of the field: `radio.channel_width: ...`. `GET /antennas/{interface}/capabilities` gives
the values that the antenna accepts.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |
| `radio` | body | object | yes | — | The radio settings. |
| `radio.band` | body | `2.4ghz`, `5ghz` | yes | — | An access point uses one band. |
| `radio.channel` | body | integer | yes | — | A channel of `band`, supported and enabled on the antenna. Channels 52 to 144 on 5 GHz are DFS channels: the start waits about 60 s for the radar check. |
| `radio.channel_width` | body | `20`, `40`, `80` (MHz) | no | `20` | `80`: 5 GHz only, with `wifi_generation` 5 or 6. On 5 GHz, a wide channel is a fixed block, and each channel of the block must be enabled. On 2.4 GHz, hostapd can go back to 20 MHz when it sees other networks. |
| `radio.wifi_generation` | body | `4`, `5`, `6` | no | `4` | `4`: Wi-Fi 4 (802.11n). `5`: Wi-Fi 5 (802.11ac), 5 GHz only. `6`: Wi-Fi 6 (802.11ax). |
| `radio.enable_generation_fallback` | body | boolean | yes | — | `true`: clients of an older generation can also connect. `false`: only clients of `wifi_generation` or newer can connect. With `wpa1`, only `true` is permitted. |
| `radio.enable_ht_vht_capab` | body | boolean | no | `true` | `true`: the access point announces the optional 802.11n/ac features of the antenna (short guard interval, LDPC, STBC, larger frames, beamformee). Keep `true`. `false`: the access point announces none of them, to test clients without these features. No effect with `wpa1`. |
| `radio.tx_power_level` | body | integer, `1` to `4` | yes | — | `1` is low, `4` is the maximum. This setting is not stable: the MT7921U ignores it. Send `4`. |
| `wifi` | body | object | yes | — | The Wi-Fi settings. |
| `wifi.ssid` | body | string | yes | — | 1 to 32 bytes in UTF-8. A non-ASCII character is more than one byte. No control characters, such as line breaks or tabs. |
| `wifi.hidden` | body | boolean | no | `false` | `true`: the access point does not show the SSID in its beacons. |
| `wifi.security` | body | object | yes | — | The security settings. |
| `wifi.security.encryption` | body | `open`, `wpa1`, `wpa2`, `wpa3`, `wpa2-wpa3` | yes | — | The value must be in `encryptions` of the capabilities. `wpa1` (TKIP) is legacy and not secure: only with `wifi_generation` 4 at 20 MHz. `wpa` is not accepted: use `wpa2`. |
| `wifi.security.password` | body | string or `null` | conditional | `null` | Necessary with each encryption except `open`: 8 to 63 bytes in UTF-8, no control characters. With `open`, send `null`. |
| `internet` | body | object | no | `null` (all the defaults) | The Internet settings. |
| `internet.enabled` | body | boolean or `null` | no | `null` (the server configuration) | `true`: the clients can get to the Internet (NAT). `false`: no Internet access. `null`: the server configuration gives the value. You can change it later with `set_internet`. |
| `captive_portal` | body | object | no | `null` (all the defaults) | The captive portal settings. |
| `captive_portal.enabled` | body | boolean | no | `false` | `true`: each new client stays behind a portal page until it pushes the sign-in button. See the [procedure, 2.7](ap-creation-procedure.md#27-captive-portal). |

### `get_access_point`

`GET /access-point/{reservation_id}`: read the state and the settings of the access point.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

### `stop_access_point`

`DELETE /access-point/{reservation_id}`: stop the access point and keep the reservation.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

### `set_internet`

`PUT /access-point/{reservation_id}/internet`: enable or disable the Internet access of a running
access point.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |
| `enabled` | body | boolean | yes | — | `true`: the clients can get to the Internet. `false`: no Internet access. |

## QoS (experimental)

All of QoS can change in a future version. Do not use it in a stable test setup. The details
are in [QoS](qos.md).

### `list_qos_profiles`

`GET /qos/profiles`: read the catalogue of the QoS profiles. No parameters.

### `start_qos_profile`

`POST /reservations/{reservation_id}/qos/profile`: start a QoS profile on the access point.

Send a profile from the catalogue **or** the inline parameters, not the two. If you send the two
or none, the answer is `422`.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |
| `profile_id` | body | string or `null` | conditional | `null` | A profile from `GET /qos/profiles`. If you send it, all the other body fields must be `null`. |
| `download_speed_kbit` | body | integer, `1` to `1000000`, or `null` | no | `null` | The maximum download speed in kbit/s. Inline only. |
| `upload_speed_kbit` | body | integer, `1` to `1000000`, or `null` | no | `null` | The maximum upload speed in kbit/s. Inline only. |
| `download_quality` | body | integer, `0` to `100`, or `null` | no | `null` | The link quality. One quality applies to the two directions: if you send the two qualities, they must be equal. Not with `advanced`. Inline only. |
| `upload_quality` | body | integer, `0` to `100`, or `null` | no | `null` | The same rules as `download_quality`. |
| `advanced` | body | object or `null` | no | `null` | The netem parameters for the two directions. Not with a quality. Inline only. |
| `advanced.packet_loss_percent` | body | number, `0` to `100`, or `null` | no | `null` | The percentage of lost packets. |
| `advanced.delay_ms` | body | integer, `0` to `5000`, or `null` | no | `null` | The delay in milliseconds. |
| `advanced.jitter_ms` | body | integer, `0` to `1000`, or `null` | no | `null` | The variation of the delay in milliseconds. |
| `advanced.corruption_percent` | body | number, `0` to `5`, or `null` | no | `null` | The percentage of corrupted bits. |
| `advanced.delay_distribution` | body | `normal`, `pareto`, `paretonormal` | no | `normal` | The distribution of the delay. |

### `get_qos_profile`

`GET /reservations/{reservation_id}/qos/profile`: read the state of the QoS profile.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

### `stop_qos_profile`

`DELETE /reservations/{reservation_id}/qos/profile`: stop the QoS profile.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |
