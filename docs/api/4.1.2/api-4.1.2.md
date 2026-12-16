# API reference: inputs and answers

This document gives, for each API operation:

- Every input that the API client can send: the path parameters, the headers and the fields of
  the body.
- Every field of the successful answer (`200` or `202`).

Use it to know exactly which data each operation needs, accepts and gives.

| If you look for | Read |
|---|---|
| The examples, the error answers and the HTTP codes of each operation | Swagger UI (`http://<host>:8080/docs`) |
| The sequence of the operations, the retry rules, and a short path for a simple API client | [API client guide](api-client-guide-4.1.2.md) |
| The meaning of each error code | [Error codes](../../error-codes.md) |

A unit test (`tests/unit-tests/test_api_md.py`) compares this document with the OpenAPI schema.
For an input: each field, its requirement, its default and its values must agree. For an answer:
each field, its values, its limits and `null` must agree.

## Rules for all the operations

- All the paths start with `/api/v2`.
- Each operation needs the header `Authorization: Bearer <auth_token>`. A wrong or missing token
  gives `401`. This header is not in the tables below.
- Each body is JSON. The server refuses an unknown field and a wrong JSON type with `422`. For
  example, `"120"` is not an integer, and `1` is not a boolean.
- Always send all the fields of a body, also the optional ones. Send `null` or the default for an
  optional field that you do not use. Then the body shows all the settings.
- Each answer is JSON. The server sends every field of the answer table, also when its value is
  `null`. The exceptions are `clients[].captive_authorized` of the access point and
  `checks.upstream_interface` of the status: their rows tell when a field is not in the answer.
- Each time is in UTC, in the RFC 3339 format with a `Z` suffix, in whole seconds:
  `2026-11-25T18:30:00Z`. The string always has 20 characters and no fraction of a second. A
  time of an event is rounded down. A deadline (`expires_at`, `frees_at`, `next_available_at`)
  is rounded up: if you wait until it, you are not early. The rule for the server is in the
  [architecture, Times in the API](../../architecture.md#times-in-the-api).
- A `detail` or `message` text is for display. Do not parse it: the text can change between
  versions.

How to read the tables of the inputs:

| Column | Meaning |
|---|---|
| Field | The name of the parameter. A body field has its full path, with dots: `radio.band`. |
| Location | `path`, `header` or `body`. |
| Type and values | The JSON type and the permitted values. |
| Required | `yes`: the server refuses the request without it. `no`: you can omit it. `conditional`: the Rules column tells when it is necessary. |
| Default | The value that the server uses when the field is missing. `—`: the field is required. |
| Rules | The conditions, and the relations with other fields. |

How to read the tables of the answers:

| Column | Meaning |
|---|---|
| Field | The name of the field, with its full path. A dot separates an object and its field: `service.health`. `[]` is each item of an array: `antennas[].state`. |
| Type and values | The JSON type and the possible values. `or null`: the value can be `null`. |
| Meaning | What the value tells, and when it changes. |

If two operations give the same object, the second section links the first one.

## Reservation

### `create_reservation`

`POST /reservations`: reserve an antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `duration_seconds` | body | integer | yes | — | `0`: unlimited, only if `reservation_policy.allow_unlimited` of `GET /antennas` is `true`. Other values: from `reservation_policy.min_seconds` to `reservation_policy.max_seconds`. Else `422`. |
| `interface` | body | string or `null` | no | `null` | `null`: the server selects a free antenna. An `interface` from `antennas[]` of `GET /antennas`: the server reserves that antenna, or answers an error (`409 / 1005` if it is reserved, `503 / 1002` or `1003` if it is quarantined, `422` if it is not an antenna of Wi-Lab). |
| `Idempotency-Key` | header | string, pattern `^[A-Za-z0-9_-]{8,64}$` | yes | — | A new random UUID for each new reservation. Each repeat of the same reservation uses the same key and the same body: the answer is the same reservation, never a second antenna. The same key with a different `duration_seconds` or `interface`, or with a reservation that ended, answers `409 / 1014`. While a request with the same key runs: a wait of 10 s, then `503 / 1006`. Missing or not valid: `422`. Rules: [API client guide, 7.2](api-client-guide-4.1.2.md#72-the-idempotency-key). |

**Answer `200`:** the reservation. A repeat with the same `Idempotency-Key` gives the same reservation.

| Field | Type and values | Meaning |
|---|---|---|
| `reservation_id` | string | The ID of the reservation. Use it as the path parameter of the other operations. |
| `display_name` | string | The name of the antenna from the server configuration. If there is no name, the `interface`. |
| `interface` | string | The Linux interface name of the reserved antenna. |
| `expires_at` | string or `null` | The time when the reservation ends. `null`: the reservation has no time limit. |
| `expires_in` | integer or `null` | The seconds until the reservation ends. `null`: the reservation has no time limit. |

### `get_reservation`

`GET /reservations/{reservation_id}`: read a reservation.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. If the reservation does not exist, the answer is `404` with a `reason`. |

**Answer `200`:** the same object as in [`create_reservation`](#create_reservation), with
the time that remains now.

### `release_reservation`

`DELETE /reservations/{reservation_id}`: stop the access point and release the antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

**Answer `200`:** the reservation ended. The access point stopped.

| Field | Type and values | Meaning |
|---|---|---|
| `detail` | string | A sentence for display. |

### `release_all_reservations`

`DELETE /reservations/all`: release all the reservations. For maintenance only. An API client
must not use it.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `X-Confirm-Password` | header | string or `null` | conditional | `null` | Must agree with `protected_commands_password` of the server configuration. If it is missing or wrong, the answer is `403`. If the server configuration has no password, the operation is disabled (`403`). |

**Answer `200`:**

| Field | Type and values | Meaning |
|---|---|---|
| `detail` | string | A sentence for display. |
| `released` | integer | The number of the reservations that the server released. |

## Antennas and status

### `get_status`

`GET /status`: read the health of the service. No parameters.

**Answer `200`:** the version and the health of the service. The antennas are in
[`list_antennas`](#list_antennas).

| Field | Type and values | Meaning |
|---|---|---|
| `version` | string | The version of Wi-Lab. |
| `started_at` | string | The time when the service started. |
| `uptime_seconds` | integer | The seconds since the service started. |
| `service` | object | The state of Wi-Lab. |
| `service.health` | `good`, `degraded` | `good`: no problem. `degraded`: `degraded_reasons` has one or more entries. |
| `service.free_antennas` | integer | The number of antennas that a reservation can get now: not reserved, not quarantined, and not held by a failed cleanup. `0`: a reservation answers `409 / 1005` or `503`. |
| `service.degraded_reasons` | array of objects | Why `health` is `degraded`. Empty when `health` is `good`. |
| `service.degraded_reasons[].code` | string | A stable code. The codes and their meaning are in [Error codes](../../error-codes.md). |
| `service.degraded_reasons[].interface` | string or `null` | The antenna that has the problem. `null`: the problem is not on one antenna. |
| `service.degraded_reasons[].message` | string | A sentence for display. |
| `service.restart_required` | object or `null` | `null`: no restart is necessary. An object: security updates are installed on the host and a restart is necessary. Wi-Lab does not restart by itself. This field does not make `health` `degraded`. |
| `service.restart_required.service` | boolean | `true`: an update replaced a library that Wi-Lab uses. Restart the service (`systemctl restart wi-lab`). |
| `service.restart_required.system` | boolean | `true`: an update asks for a reboot of the host. |
| `service.restart_required.since` | string or `null` | The time when the server first saw the update. |
| `service.restart_required.message` | string | A sentence for display. |
| `checked_at` | string or `null` | The time of the last run of the checks that use host commands. `null`: the first run did not occur. |
| `check_interval_seconds` | integer | The interval between two runs of the checks that use host commands. |
| `checks` | object | The details of each check, for an operator and a monitoring view. The server gives `service` from these details. |
| `checks.commands.stuck` | integer | The number of host commands that did not stop after `SIGKILL`. Usually a driver of an antenna does not answer. |
| `checks.loops.stale` | array of string | The names of the background loops that did not run for 3 minutes. |
| `checks.hostapd.running` | boolean | `true`: each access point has its `hostapd` process. |
| `checks.hostapd.instances` | integer | The number of access points that have their `hostapd` process. |
| `checks.hostapd.missing` | array of string | The antennas whose access point has no `hostapd` process. |
| `checks.dnsmasq.running` | boolean | `true`: each access point has its `dnsmasq` (DHCP) process. |
| `checks.dnsmasq.instances` | integer | The number of access points that have their `dnsmasq` process. |
| `checks.dnsmasq.missing` | array of string | The antennas whose access point has no `dnsmasq` process. |
| `checks.iptables_nat.configured` | boolean | `true`: each access point with Internet access has its NAT rule (`wilab-nat-<interface>`). |
| `checks.iptables_nat.missing` | array of string | The antennas with Internet access and no NAT rule. |
| `checks.iptables_nat.errors` | array of string | The errors of the server when it read the rules. |
| `checks.upstream_interface` | object | The network interface of the host to the upstream network. For information only: it does not make `health` `degraded`. If the server cannot read the interface, the object has only `name` and `error`. |
| `checks.upstream_interface.name` | string | The interface name. |
| `checks.upstream_interface.error` | string | Only if the server cannot read the interface: the error. |
| `checks.upstream_interface.operstate` | string or `null` | The state of the interface from the kernel: `UP`, `DOWN` and the other kernel values. |
| `checks.upstream_interface.mac` | string or `null` | The MAC address. |
| `checks.upstream_interface.mtu` | integer or `null` | The MTU in bytes. |
| `checks.upstream_interface.ipv4` | array of string | The global IPv4 addresses, with the prefix length. |
| `checks.upstream_interface.ipv6` | array of string | The global IPv6 addresses, with the prefix length. |
| `checks.upstream_interface.gateway` | string or `null` | The IPv4 default gateway. |
| `checks.os_updates` | object | The security updates of the operating system that need a restart. `service.restart_required` is the summary. |
| `checks.os_updates.service_restart_required` | boolean | `true`: an update replaced a library that Wi-Lab uses. |
| `checks.os_updates.replaced_libraries` | array of string | The replaced libraries. |
| `checks.os_updates.system_reboot_required` | boolean | `true`: an update asks for a reboot, or a newer kernel is installed. |
| `checks.os_updates.reboot_packages` | array of string | The packages that ask for the reboot. |
| `checks.os_updates.since` | string or `null` | The time when the server first saw the update. |

The server does not judge an access point while a start, a stop or a repair runs. Thus a create
or a stop does not change `health`.

### `list_antennas`

`GET /antennas`: read all the antennas and the reservation policy. No parameters.

**Answer `200`:** all the antennas and the limits of a reservation.

| Field | Type and values | Meaning |
|---|---|---|
| `free_antennas` | integer | The number of antennas that a reservation can get now. The same value as `service.free_antennas` of [`get_status`](#get_status). |
| `reservation_policy` | object | The limits of `duration_seconds` of [`create_reservation`](#create_reservation). |
| `reservation_policy.min_seconds` | integer | The minimum duration. |
| `reservation_policy.max_seconds` | integer | The maximum duration. |
| `reservation_policy.allow_unlimited` | boolean | `true`: `duration_seconds: 0` (no time limit) is permitted. |
| `antennas` | array of objects | One item for each antenna. |
| `antennas[].interface` | string | The Linux interface name. It identifies the antenna in the API. |
| `antennas[].display_name` | string | The name of the antenna from the server configuration. If there is no name, the `interface`. |
| `antennas[].state` | `unavailable`, `recovering`, `cleaning_up`, `stop_failed`, `starting`, `start_failed`, `restoring_ap`, `restoring_dhcp`, `dhcp_failed`, `restore_failed`, `active`, `reserved`, `free` | The state of the antenna now. The value is the first that applies, in this order. `unavailable`, `recovering`: quarantined. `cleaning_up`: the server repeats a failed cleanup. `stop_failed` to `restore_failed`: the same value as `state` of [`get_access_point`](#get_access_point). `active`: the access point runs. `reserved`: reserved, no access point. `free`: a reservation can get the antenna. |
| `antennas[].reservation` | object or `null` | The reservation of the antenna. `null`: the antenna is not reserved. |
| `antennas[].reservation.expires_at` | string or `null` | The time when the reservation ends. `null`: no time limit. |
| `antennas[].reservation.expires_in` | integer or `null` | The seconds until the reservation and its access point end. `null`: no time limit. |
| `antennas[].reservation.reservation_id` | string | The ID of the reservation. Each API client with the token can read it and use it. |
| `antennas[].reservation.api_client_ip` | string or `null` | The IP address of the API client that made the reservation, as the server saw it. A proxy shows its own address. `null`: not known. |
| `antennas[].reserved_seconds` | integer | The real time that reservations held the antenna since the service started. The requested duration does not count. |

### `get_antenna`

`GET /antennas/{interface}`: read one antenna.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `interface` | path | string | yes | — | An `interface` from `antennas[]` of `GET /antennas`. Else `404`. |

**Answer `200`:** the antenna, where it is attached, and its repairs.

| Field | Type and values | Meaning |
|---|---|---|
| `interface` | string | The Linux interface name. It identifies the antenna in the API. |
| `display_name` | string | The name of the antenna from the server configuration. If there is no name, the `interface`. |
| `device` | object or `null` | Where the antenna is attached. `null`: the kernel (`sysfs`) does not show it. |
| `device.bus` | string | `usb`, `pci` (also a card on the motherboard) or `sdio`. |
| `device.address` | string | The USB port (`2-1.3`), the PCI address (`0000:02:00.0`) or the SDIO device. |
| `device.driver` | string or `null` | The kernel driver, for example `mt7921u`. |
| `state` | `unavailable`, `recovering`, `cleaning_up`, `stop_failed`, `starting`, `start_failed`, `restoring_ap`, `restoring_dhcp`, `dhcp_failed`, `restore_failed`, `active`, `reserved`, `free` | The same as `antennas[].state` of [`list_antennas`](#list_antennas). |
| `reservation` | object or `null` | The reservation of the antenna. `null`: the antenna is not reserved. |
| `reservation.expires_at` | string or `null` | The time when the reservation ends. `null`: no time limit. |
| `reservation.expires_in` | integer or `null` | The seconds until the reservation and its access point end. `null`: no time limit. |
| `reservation.reservation_id` | string | The ID of the reservation. Each API client with the token can read it and use it. |
| `reservation.api_client_ip` | string or `null` | The IP address of the API client that made the reservation, as the server saw it. A proxy shows its own address. `null`: not known. |
| `reserved_seconds` | integer | The real time that reservations held the antenna since the service started. The requested duration does not count. |
| `health` | object | The repairs of the watchdog on this antenna since the service started. The limits come from `watchdog` of the server configuration, for the driver of the antenna. |
| `health.ap_restores` | object | The restarts of the full access point. |
| `health.ap_restores.used` | integer | The restarts in the current window. |
| `health.ap_restores.limit` | integer | The restarts permitted in a window. The next failure after them quarantines the antenna. |
| `health.ap_restores.window_minutes` | integer | The length of the sliding window. |
| `health.ap_restores.frees_at` | string or `null` | The time when the oldest restart leaves the window. `null`: `used` is `0`. |
| `health.dhcp_restarts` | object | The restarts of DHCP only. |
| `health.dhcp_restarts.used` | integer | The restarts in the current window. |
| `health.dhcp_restarts.limit` | integer | The restarts permitted in a window. |
| `health.dhcp_restarts.window_minutes` | integer | The length of the sliding window. |
| `health.dhcp_restarts.frees_at` | string or `null` | The time when the oldest restart leaves the window. `null`: `used` is `0`. |
| `health.quarantines` | object | The quarantines of the antenna. |
| `health.quarantines.count` | integer | The number of quarantines since the service started. |
| `health.quarantines.last_at` | string or `null` | The time of the last quarantine. `null`: no quarantine. |
| `health.quarantines.last_usb_recovery` | boolean or `null` | `true`: the last quarantine started a USB reset. `false`: the server only examined the antenna again. `null`: no quarantine. |
| `health.last_usb_reset_at` | string or `null` | The time of the last USB reset. `null`: no USB reset since the service started. |

### `get_antenna_capabilities`

`GET /antennas/{interface}/capabilities`: read what the antenna can do (encryptions, bands,
Wi-Fi generations, channel widths, channels).

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `interface` | path | string | yes | — | An `interface` from `antennas[]` of `GET /antennas`. Else `404`. |

**Answer `200`:** the values that a create can use on this antenna.

| Field | Type and values | Meaning |
|---|---|---|
| `interface` | string | The Linux interface name of the antenna. |
| `encryptions` | array of string | The values of `wifi.security.encryption` that a create can use. `wpa1` is permitted only with `wifi_generation` 4 at 20 MHz. |
| `bands` | object | The options for each band. The key is the value of `radio.band`. |
| `bands.2.4ghz` | object | The options of `radio.band: 2.4ghz`. |
| `bands.2.4ghz.wifi_generations` | array of objects | The Wi-Fi generations that the antenna can use on this band. |
| `bands.2.4ghz.wifi_generations[].wifi_generation` | integer | `4`: Wi-Fi 4 (802.11n). `5`: Wi-Fi 5 (802.11ac). `6`: Wi-Fi 6 (802.11ax). |
| `bands.2.4ghz.wifi_generations[].channel_widths` | array of integer | The channel widths in MHz that this generation can use on this band. |
| `bands.2.4ghz.channels` | array of objects | The channels that a create can use. A disabled channel is not in the list. A DFS channel is in the list only if the antenna has `enable_dfs_channels: true` in the server configuration and its driver can do the radar check ([architecture, DFS channels](../../architecture.md#dfs-channels)). |
| `bands.2.4ghz.channels[].channel` | integer | The channel number. |
| `bands.2.4ghz.channels[].frequency_mhz` | integer | The center frequency in MHz. |
| `bands.2.4ghz.channels[].max_power_dbm` | number | The maximum transmit power in dBm on this channel. |
| `bands.2.4ghz.channels[].dfs` | boolean | `true`: a DFS channel. The access point listens for a radar for about 60 s before it starts. |
| `bands.2.4ghz.channels[].channel_widths` | array of integer | The channel widths in MHz for which this channel can be the primary channel. |
| `bands.5ghz` | object | The options of `radio.band: 5ghz`. |
| `bands.5ghz.wifi_generations` | array of objects | The Wi-Fi generations that the antenna can use on this band. |
| `bands.5ghz.wifi_generations[].wifi_generation` | integer | `4`: Wi-Fi 4 (802.11n). `5`: Wi-Fi 5 (802.11ac). `6`: Wi-Fi 6 (802.11ax). |
| `bands.5ghz.wifi_generations[].channel_widths` | array of integer | The channel widths in MHz that this generation can use on this band. |
| `bands.5ghz.channels` | array of objects | The channels that a create can use. A disabled channel is not in the list. A DFS channel is in the list only if the antenna has `enable_dfs_channels: true` in the server configuration and its driver can do the radar check ([architecture, DFS channels](../../architecture.md#dfs-channels)). |
| `bands.5ghz.channels[].channel` | integer | The channel number. |
| `bands.5ghz.channels[].frequency_mhz` | integer | The center frequency in MHz. |
| `bands.5ghz.channels[].max_power_dbm` | number | The maximum transmit power in dBm on this channel. |
| `bands.5ghz.channels[].dfs` | boolean | `true`: a DFS channel. The access point listens for a radar for about 60 s before it starts. |
| `bands.5ghz.channels[].channel_widths` | array of integer | The channel widths in MHz for which this channel can be the primary channel. |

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
| `internet` | body | object | yes | — | The Internet settings. `null` is not accepted. |
| `internet.enabled` | body | boolean | yes | — | `true`: the clients can get to the Internet (NAT). `false`: no Internet access. `null` is not accepted. You can change it later with `set_internet`. |
| `captive_portal` | body | object | yes | — | The captive portal settings. `null` is not accepted. |
| `captive_portal.enabled` | body | boolean | yes | — | `true`: each new client stays behind a portal page until it pushes the sign-in button. `false`: no portal. `null` is not accepted. See the [API client guide, 8.8](api-client-guide-4.1.2.md#88-captive-portal). |

**Answer `202`:** the start began. `state` is `starting` and `active` is `false`. The same
answer comes if you send the same body again while the start runs.

**Answer `200`:** an access point with exactly these settings runs already. The server did not
restart it. This occurs when you repeat a create after a lost answer.

The two answers are the same object as in [`get_access_point`](#get_access_point).

### `get_access_point`

`GET /access-point/{reservation_id}`: read the state and the settings of the access point.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

**Answer `200`:** the state, the settings and the clients of the access point. This is the
operation to poll.

If `active` is `false`, and during `restoring_dhcp`, only `interface`, `active`, `state`,
`reservation`, `restarts` and `error` have a value. The sections `radio`, `wifi`, `ip`,
`internet`, `captive_portal` and `clients` are `null`. In the other states with `active: true`
(`active`, `dhcp_failed`, `stop_failed`), the sections have their values.

| Field | Type and values | Meaning |
|---|---|---|
| `interface` | string | The Linux interface name of the antenna. |
| `active` | boolean | `true`: the access point runs and the clients can connect. |
| `state` | `starting`, `start_failed`, `restoring_ap`, `restoring_dhcp`, `dhcp_failed`, `restore_failed`, `stop_failed`, `active`, `reserved` | The state of the access point now. The meaning of each value and the action of the API client are in the [API client guide](api-client-guide-4.1.2.md#87-read-the-access-point-and-the-watchdog). |
| `reservation` | object | The time of the reservation. |
| `reservation.expires_at` | string or `null` | The time when the reservation and the access point end. `null`: no time limit. |
| `reservation.expires_in` | integer or `null` | The seconds until the reservation and the access point end. `null`: no time limit. |
| `restarts` | object | The repairs of the watchdog during the reservation. The counters do not decrease. Compare them before and after a test. |
| `restarts.ap` | integer | The restarts of the full access point. Each restart disconnected the clients, and removed the QoS profile and the sign-ins of the captive portal. |
| `restarts.dhcp` | integer | The restarts of DHCP only. The access point stayed up. |
| `restarts.last_at` | string or `null` | The time of the last restart. `null`: no restart. |
| `restarts.last_reason` | string or `null` | Why the last restart occurred: `hostapd_not_running`, `hostapd_not_enabled`, `dnsmasq_not_running`, `dhcp_failed` (the repair of DHCP alone failed) or `network_check_failed` (the check of the gateway, of a rule or of the captive portal failed). `null`: no restart. |
| `error` | object or `null` | Why the last create failed. An object only with `state: start_failed`. Else `null`. The reservation stays valid. Show the error and do not retry automatically. |
| `error.code` | integer | Always `1013`. |
| `error.reason` | string | Always `startup_failed`. |
| `error.message` | string | What failed, for display. |
| `error.stage` | string or `null` | The step that failed: `subnet`, `interface`, `hostapd`, `gateway`, `dhcp`, `captive_portal`, `nat`, `internet_block`, `isolation` or `host_guard`. `subnet`: no subnet for the access point; the host routes could not be read (a maximum of 3 reads), or no free `/24`. `null`: an unexpected error. |
| `radio` | object or `null` | The radio settings. |
| `radio.band` | `2.4ghz`, `5ghz` | The band. |
| `radio.channel` | integer | The primary channel. After a radar event on a DFS channel, the channel that the access point moved to. |
| `radio.channel_width` | object | The channel width. |
| `radio.channel_width.requested` | integer | The channel width in MHz from the create. |
| `radio.channel_width.reported` | integer or `null` | The channel width in MHz that the radio uses. The read is a maximum of 1.5 s old. It is lower than `requested` when `hostapd` went back to 20 MHz on 2.4 GHz. `null`: not known. |
| `radio.wifi_generation` | integer | `4`: Wi-Fi 4 (802.11n). `5`: Wi-Fi 5 (802.11ac). `6`: Wi-Fi 6 (802.11ax). |
| `radio.enable_generation_fallback` | boolean | `false`: the access point refuses the clients of an older generation than `wifi_generation`. |
| `radio.enable_ht_vht_capab` | boolean | `true`: the access point announces the optional 802.11n/ac features of the antenna. |
| `radio.tx_power` | object or `null` | The transmit power. `null`: not known. |
| `radio.tx_power.requested_level` | integer, `1` to `4` | The level from the create. |
| `radio.tx_power.reported_level` | integer, `1` to `4` or `null` | The level that agrees with `reported_dbm`. `null`: not known. |
| `radio.tx_power.reported_dbm` | number or `null` | The transmit power in dBm that the antenna reports. The read is a maximum of 1.5 s old. `null`: not known. |
| `wifi` | object or `null` | The Wi-Fi settings. |
| `wifi.ssid` | string | The SSID. |
| `wifi.hidden` | boolean | `true`: the beacons do not show the SSID. |
| `wifi.security` | object | The security settings. |
| `wifi.security.encryption` | `open`, `wpa1`, `wpa2`, `wpa3`, `wpa2-wpa3` | The encryption. |
| `wifi.security.password` | string or `null` | The Wi-Fi password. The test devices use it to connect. `null` with `open`. |
| `ip` | object or `null` | The IP settings that the clients get. |
| `ip.subnet` | string | The subnet of the access point, for example `192.168.120.0/24`. |
| `ip.gateway` | string or `null` | The address of Wi-Lab on the access point. It is also the router of the clients. |
| `ip.dhcp_range` | object or `null` | The addresses that DHCP gives to the clients. |
| `ip.dhcp_range.start` | string | The first address. |
| `ip.dhcp_range.end` | string | The last address. |
| `ip.dns_server` | string or `null` | The DNS server that DHCP gives to the clients. |
| `internet` | object or `null` | The Internet access. [`set_internet`](#set_internet) changes it. |
| `internet.enabled` | boolean | `true`: the clients can get to the Internet (NAT). |
| `captive_portal` | object or `null` | The captive portal. |
| `captive_portal.enabled` | boolean | `true`: the portal is on. |
| `captive_portal.url` | string or `null` | The address of the portal page. The clients of the access point can open it. `null`: no portal. |
| `clients` | array of objects or `null` | The connected clients: associated, and with a DHCP lease. The number of clients is the length of the list. |
| `clients[].mac` | string | The MAC address of the client. |
| `clients[].ip` | string | The IP address of the client. |
| `clients[].captive_authorized` | boolean or `null` | Only with a captive portal. If there is no portal, the field is not in the answer. `true`: the client pushed the sign-in button. |

### `stop_access_point`

`DELETE /access-point/{reservation_id}`: stop the access point and keep the reservation.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

**Answer `200`:** the access point stopped, the start stopped, or the `start_failed` error is
cleared. The reservation stays valid. The same object as in
[`release_reservation`](#release_reservation).

### `set_internet`

`PUT /access-point/{reservation_id}/internet`: enable or disable the Internet access of a running
access point.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |
| `enabled` | body | boolean | yes | — | `true`: the clients can get to the Internet. `false`: no Internet access. |

**Answer `200`:** the new state. The same object as `internet` of
[`get_access_point`](#get_access_point).

| Field | Type and values | Meaning |
|---|---|---|
| `enabled` | boolean | `true`: the clients can get to the Internet. `false`: no Internet access. |

## QoS (experimental)

All of QoS can change in a future version. Do not use it in a stable test setup. The details
are in [QoS](../../qos.md).

### `list_qos_profiles`

`GET /qos/profiles`: read the catalogue of the QoS profiles. No parameters.

**Answer `200`:** an array with one item for each profile of the catalogue. The meaning of the
modes and of the steps is in [QoS](../../qos.md).

| Field | Type and values | Meaning |
|---|---|---|
| `[].id` | string | The ID of the profile. Use it as `profile_id` of [`start_qos_profile`](#start_qos_profile). |
| `[].description` | string | What the profile simulates. |
| `[].source_file` | string | The JSON file of the profile on the server. |
| `[].mode` | `loop`, `bounce`, `once`, `once-hold-last` | The order of the steps. |
| `[].steps` | array of objects | The steps, in order. One step or more. |
| `[].steps[].duration_sec` | integer, `1` or more | The duration of the step in seconds. |
| `[].steps[].quality` | integer, `0` to `100`, or `null` | The link quality. `null`: not set. |
| `[].steps[].dl_speed_kbit` | integer, `1` to `1000000`, or `null` | The maximum download speed in kbit/s. `null`: no limit. |
| `[].steps[].ul_speed_kbit` | integer, `1` to `1000000`, or `null` | The maximum upload speed in kbit/s. `null`: no limit. |
| `[].steps[].advanced` | object or `null` | The netem parameters. They replace `quality`. `null`: not set. |
| `[].steps[].advanced.packet_loss_percent` | number, `0` to `100`, or `null` | The percentage of lost packets. |
| `[].steps[].advanced.delay_ms` | integer, `0` to `5000`, or `null` | The delay in milliseconds. |
| `[].steps[].advanced.jitter_ms` | integer, `0` to `1000`, or `null` | The variation of the delay in milliseconds. |
| `[].steps[].advanced.corruption_percent` | number, `0` to `5`, or `null` | The percentage of corrupted bits. |
| `[].steps[].advanced.delay_distribution` | `normal`, `pareto`, `paretonormal` | The distribution of the delay. |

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

**Answer `200`:** the state of the profile that started.

| Field | Type and values | Meaning |
|---|---|---|
| `interface` | string | The Linux interface name of the antenna. |
| `active` | boolean | `true`: a profile runs. |
| `profile_id` | string or `null` | The ID of the profile. With inline parameters, it ends with `:generated_static`. `null`: no profile runs. |
| `description` | string or `null` | The description of the profile. `null`: no profile runs. |
| `source_file` | string or `null` | The JSON file of the profile. `null`: no profile runs. |
| `mode` | `loop`, `bounce`, `once`, `once-hold-last`, or `null` | The order of the steps. Inline parameters give `once-hold-last`. `null`: no profile runs. |
| `steps` | integer or `null` | The number of steps of the profile. `null`: no profile runs. |
| `current_step` | object or `null` | The step that applies now. `null`: no profile runs. |
| `current_step.index` | integer | The index of the step. The first step is `0`. |
| `current_step.elapsed_sec` | integer | The seconds since the step started. |
| `current_step.duration_sec` | integer | The duration of the step in seconds. |
| `total_elapsed_sec` | integer or `null` | The seconds since the profile started. `null`: no profile runs. |

### `get_qos_profile`

`GET /reservations/{reservation_id}/qos/profile`: read the state of the QoS profile.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

**Answer `200`:** the same object as in [`start_qos_profile`](#start_qos_profile). If no
profile runs, `active` is `false` and the other fields except `interface` are `null`.

### `stop_qos_profile`

`DELETE /reservations/{reservation_id}/qos/profile`: stop the QoS profile.

| Field | Location | Type and values | Required | Default | Rules |
|---|---|---|---|---|---|
| `reservation_id` | path | string | yes | — | The `reservation_id` from `POST /reservations`. |

**Answer `200`:** the profile stopped. The same object as in
[`release_reservation`](#release_reservation).
