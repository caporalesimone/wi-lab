# Error codes

This document is the home of the code tables of the Wi-Lab API. The steps of an API client and
the retry rules are in the [API client guide](api/4.1.1/api-client-guide-4.1.1.md).

Each error below `/api/v2` has the same body:

```json
{"detail": {"code": 1006, "reason": "device_busy", "message": "text for display"}}
```

- **`code`** (integer) and **`reason`** (string) are stable. Use them, with the HTTP status, for
  control flow.
- **`message`** is for display only. It can change between versions.
- Code `1005` adds the fields `next_available_at` and `next_available_in`.
- Code `1014` adds the field `ended_reason`.
- Some answers have a `Retry-After` header (seconds). Retry automatically only these answers.

The **Action** column uses the six actions of the
[API client guide](api/4.1.1/api-client-guide-4.1.1.md#the-six-actions): **DONE**, **WAIT**,
**REPEAT** (the same request after the given time), **FIX**, **RESERVE AGAIN** (the ID is no
longer valid: do not release it) and **STOP** (show the message, tell an operator). The waits
and the recommended number of repeats are in that section.

## Domain codes (1001 and up)

| Code | Reason | HTTP | `Retry-After` | Where | Meaning | Action |
|---|---|---|---|---|---|---|
| 1002 | `device_recovering` | 503 | 10 | Reserve | No antenna can be given while an antenna is in recovery (USB reset). With `interface`: that antenna is in recovery. | REPEAT |
| 1003 | `device_unavailable` | 503 | no | Reserve | No antenna is found or usable, and no recovery runs. With `interface`: that antenna is quarantined. | STOP. After a service start, wait for the discovery first. With `interface`, reserve without it. |
| 1005 | `no_device_available` | 409 | no | Reserve | All antennas are reserved, or the antenna in `interface` is. An antenna whose cleanup failed counts as reserved. Adds `next_available_at` (UTC) and `next_available_in` (seconds). The two are `null` when no release is scheduled. | REPEAT after `next_available_in`, or after a backoff |
| 1006 | `device_busy` | 503 | 2 | `GET` and `DELETE /access-point/{reservation_id}`, Internet, QoS profile. The create only for the same body on an access point that runs (its `200` case). The reserve only while a request with the same `Idempotency-Key` runs. Never the release or `GET /reservations/{reservation_id}`. | A different operation (for example a start or a stop) held the antenna for more than 5 s. Nothing changed. On the reserve: a request with the same `Idempotency-Key` still ran after 10 s. During a start or a repair by the watchdog, `GET /access-point/{reservation_id}` answers immediately and never `1006`. | REPEAT |
| 1007 | `access_point_not_active` | 409 | no | `DELETE /access-point/{reservation_id}`, Internet, QoS profile | The reservation is valid but no access point runs. | FIX: create the access point first. For a stop: DONE. |
| 1008 | `access_point_already_active` | 409 | no | Create | An access point with **different** settings runs or starts on this reservation. The same body answers `202` (it starts) or `200` (it runs). | FIX: read it with `GET /access-point/{reservation_id}`. To replace it, send `DELETE /access-point/{reservation_id}` first. |
| 1009 | `restoration_in_progress` | 409 | no | Create | The watchdog repairs this access point (`restoring_ap`, `restoring_dhcp`, `dhcp_failed`). | WAIT until `state` is `active` or `reserved`. Then create only if `state` is `reserved`. |
| 1010 | `qos_profile_already_active` | 409 | no | Start a QoS profile | A profile already runs on this access point. | FIX: stop it first. |
| 1011 | `qos_profile_not_active` | 409 | no | Stop a QoS profile | No profile runs on this access point. | DONE |
| 1012 | `stop_incomplete` | `DELETE /access-point/{reservation_id}`: 503. Create, Internet, QoS profile: 409. | DELETE: 5. Others: no. | `DELETE /access-point/{reservation_id}`, create, Internet, QoS profile | The stop did not complete. The server repeated it every 2 s for 15 s before the answer. The usual cause: hostapd stuck in the kernel after a driver firmware timeout. The access point is half stopped (`state: stop_failed`) and the watchdog does not touch it. Until the stop completes, a create, an Internet request or a QoS profile request on that reservation answers `409 / 1012`. Only the stop that the owner sends sets this state: a failed cleanup after an expiry, a rollback or a release is `cleanup_failed` in `GET /status` and `state: cleaning_up` in `GET /antennas`. | `503`: REPEAT the DELETE until `200`. `409`: FIX, repeat the DELETE until `200`, then send the request again. |
| 1013 | `startup_failed` | — | no | `GET /access-point/{reservation_id}`, in `error`, with `state: start_failed` | The asynchronous create failed, the cause is not the radio, and the server rolled it back. The reservation stays valid. `error.stage` is `subnet`, `interface`, `hostapd`, `gateway`, `dhcp`, `captive_portal`, `nat`, `internet_block`, `isolation` or `host_guard`. It is `null` when the start ended with an unexpected error. This is not an HTTP error: the `GET` answers `200`. | STOP. A new create starts again. Release the ID if you stop. |
| 1014 | `idempotency_key_conflict` | 409 | no | Reserve | The header `Idempotency-Key` of the request belongs to a different body (`duration_seconds` or `interface`), or to a reservation that ended. Adds `ended_reason`: `null` when the body is different, else the reason of the ended reservation (`reservation_released`, `reservation_expired` or `reservation_invalidated`). The server keeps a key while its reservation is valid, and for one hour after the reservation ends. | FIX: make a new key for a new reservation. With an `ended_reason`: the first request reserved an antenna, and that reservation ended. |

A create whose starts all failed because of the radio has no code: the polling answers `404` with
`reason: reservation_invalidated`.

### Reserved codes

The API does not answer these codes. Their numbers are not used again.

| Code | Reason | Note |
|---|---|---|
| 1001 | `retry_later` | Not answered since 4.0.0: the server retries the radio failures during the create. |
| 1004 | `cleanup_failed` | Not answered since 4.0.0: the release always answers `200`, and the server repeats a failed cleanup in the background. `GET /status` shows it as the degraded reason `cleanup_failed`. |

## Generic codes (the HTTP status)

An error without a domain meaning uses the HTTP status as `code`.

| Code | Reason | When | Action |
|---|---|---|---|
| 401 | `unauthorized` | The `Authorization: Bearer` token is missing or wrong. | FIX |
| 403 | `forbidden` | A Maintenance call without the correct `X-Confirm-Password`, or with protected commands disabled. | FIX |
| 404 | `reservation_released`, `reservation_expired`, `reservation_invalidated`, `reservation_not_found` | **Each call with a reservation ID**: the ID is no longer valid, and `reason` gives the cause. Released: by its owner or by release-all. Expired: also when it had too little time for the next start of a create. Invalidated: its antenna was quarantined. Not found: the ID was never valid, or it ended more than one hour ago. These four values are **stable**, as the codes are. | `reservation_invalidated`, `reservation_expired`: RESERVE AGAIN. `reservation_released`, `reservation_not_found`: DONE, there is nothing to release. |
| 404 | `not_found` | `GET /antennas/{interface}` and `.../capabilities`: no managed antenna has that interface. Also a path that does not exist. | FIX |
| 405 | `method_not_allowed` | The path exists, but not with this method. | FIX |
| 422 | `validation_error` | The request is not valid, or the antenna cannot do what the request asks (channel, width, generation, encryption). The message starts with the path of the refused field, with dots: `radio.channel_width: ...`, `wifi.security.password: ...`, `profile_id: ...`, `interface: ...`. Only operations with a body answer it. | FIX |
| 500 | `internal_server_error` | An unexpected server error. | STOP |
| 503 | `service_unavailable` | `GET /antennas/{interface}/capabilities`: the radio cannot be read now (unplugged or in a reset). No `Retry-After` header. | REPEAT after 5 s |

On a path with a `reservation_id`, a `404` always has one of the four `reservation_*` reasons.
A QoS profile that is not in the catalogue is `422`. A QoS profile that does not run is
`409 / 1011`.

## `service.degraded_reasons` codes (`GET /status`)

These codes are not errors. `GET /status` lists why the service is `degraded`, with one
`{code, interface, message}` for each cause. `interface` is `null` when the cause is about the
full service. The detail of each check is in `checks` of the same answer. For the fields of
`service`, see the [API reference, `get_status`](api/4.1.1/api-4.1.1.md#get_status).

| Code | `interface` | Meaning | Client action |
|---|---|---|---|
| `antenna_quarantined` | the antenna | The antenna has `state` `recovering` (Wi-Lab resets it and examines it) or `unavailable` (no USB reset runs; Wi-Lab examines it again after 30 s, then at longer intervals, to a maximum of 15 minutes) in `GET /antennas`. The server does not give it to a reservation. | Do not count it as available. It can come back by itself. Tell an operator if `unavailable` continues. |
| `access_point_being_repaired` | the antenna | The access point of a reservation has `state` `restoring_ap`, `restoring_dhcp`, `dhcp_failed` or `restore_failed`. | Owner: wait, or `DELETE /access-point/{reservation_id}` on `restore_failed`. Others: nothing. |
| `access_point_stop_incomplete` | the antenna | A `DELETE /access-point/{reservation_id}` answered `503 / 1012`. The access point is half stopped (`state: stop_failed`) until its owner repeats the DELETE. Its stopped processes are not reported as `hostapd_not_running` or `dnsmasq_not_running`. | Owner: repeat the DELETE. Others: nothing. |
| `hostapd_not_running` | the antenna | The hostapd process of that access point is dead. | Tell an operator. The watchdog usually repairs it in some seconds. |
| `dnsmasq_not_running` | the antenna | The DHCP process of that access point is dead. | Tell an operator. The watchdog usually repairs it in some seconds. |
| `nat_rule_missing` | the antenna | The access point has Internet enabled but its NAT rule is missing. | Tell an operator. Internet does not work there until the watchdog repairs it. |
| `command_stuck` | `null` | A host command (`ip`, `iw`, `usbreset`, ...) did not exit, also after SIGKILL. The usual cause is a hung Wi-Fi driver. Also set when no antenna is reserved. | Tell an operator: it is possible that the antenna needs a reset or the host a reboot. |
| `loop_stalled` | `null` | A background loop of Wi-Lab did not run for 3 minutes. Wi-Lab restarts itself when no reservation is active. | Tell an operator. Release the reservations that you do not need. |
| `cleanup_failed` | the antenna | The cleanup after a release or an expiry failed (for example, hostapd stuck in the kernel). The antenna is held and cannot be reserved. The server repeats the cleanup after 5 s, 15 s, 60 s, then every 5 minutes. | Nothing: reserve a different antenna, or wait. If it continues, an operator examines the host. |
