# Changes of the API in 4.2.0

This document is for the developers of the API clients. It tells each difference of the API
between 4.1.1 and 4.2.0: what changes, the effect on an API client, and what to do. Read it
first. Then read the sections of the [API reference](api-4.2.0.md) and of the
[API client guide](api-client-guide-4.2.0.md) that it links.

The documents of 4.1.1 are in [../4.1.1/](../4.1.1/).

## 1. Summary

4.2.0 does not change the API contract, except one rule of the QoS bodies (QoS is experimental).
An API client of 4.1.1 operates without a change if it sends the JSON types that the documents
tell. Some rare cases now operate as the guide of 4.1.1 already tells.

| ID | Change | Effect on an API client |
|---|---|---|
| RV-01 | A stop during `restore_failed` stops the access point. The watchdog does not start it again. | None. Make sure that your code does not expect `active: true` with `state: restore_failed`. |
| RV-07 | The stop after a start that failed never stops the access point of another API client. In a rare case, it answers `404` or `503 / 1006`. | None, if your code obeys the answers of the stop that the guide tells. |
| RV-08 | The `503 / 1012` of the stop of the leftovers of a start comes after 15 s, and sets `state: stop_failed`. A create then answers `409 / 1012`. | Make sure that your HTTP timeout for the stop is the value of the guide. |
| RV-15 | `GET /status` finds a missing NAT rule also when another antenna has a longer name with the same start. | None. A monitoring tool can see a correct `degraded` that 4.1.1 did not show. |
| USB-1 (point 1) | An antenna that comes again as a new radio under an access point ends the reservation. | None, if your code obeys the guide: `404 reservation_invalidated`, then reserve again. Before, the access point looked active. |
| USB-1 (point 2) | A start of DHCP fails if dnsmasq cannot bind its socket to the antenna. | None, if your code obeys the guide: in a rare case, `start_failed` with `error.stage: dhcp`, or `restoring_dhcp`, instead of an access point without DHCP. |
| FS-23 (block rules) | An access point with Internet on removes a block rule of its antenna that an earlier run left. | None. The clients get the Internet access that the status tells. |
| FS-23 (no IPv6) | On a host where the kernel has no IPv6, a create operates. | None. Before, each create ended in `start_failed` with `error.stage: host_guard` on such a host. |
| RV-10 | The body of `start_qos_profile` is strict: a number sent as a string or as a boolean answers `422`. | A check, only if your code uses QoS: send numbers as JSON numbers. |
| ARCH-11 D2 | A hostapd that crashes with `SIGABRT`, `SIGBUS`, `SIGILL` or `SIGFPE` is a radio failure, as `SIGSEGV`. | None, if your code obeys the guide: a create that ended in `start_failed` now shows `starting` for a longer time, then the access point or `404 reservation_invalidated`. |

## 2. Changes of the contract

One change, in the experimental QoS operations only. No path, field, header, status code or error
code changes.

| Operation | Change | 4.1.1 | 4.2.0 |
|---|---|---|---|
| [`start_qos_profile`](api-4.2.0.md#start_qos_profile) | The body is strict, as each body (RV-10). | `{"download_speed_kbit": "1000"}` and `true` for a number passed as numbers. | `422`. A number must be a JSON number, a string a JSON string. `advanced.delay_distribution` stays a string of its values. |

The rule of the strict types: [API reference, Rules for all the operations](api-4.2.0.md#rules-for-all-the-operations).

## 3. Changes of the behavior

### 3.1 RV-01: `restore_failed` after a cleanup that failed

**The case.** The watchdog restarts an access point. Its cleanup of the old access point fails, and
the antenna is present (for example hostapd stays in the kernel). The state is `restore_failed`.

| Operation | 4.1.1 | 4.2.0 |
|---|---|---|
| `GET /access-point/{reservation_id}` | `state: restore_failed` with `active: true` and all the sections. | `state: restore_failed`, `active: false`, the sections are `null`. |
| `DELETE /access-point/{reservation_id}` | `200`. Some seconds later, the watchdog started the access point again. | `200`. The access point stays stopped. |
| `POST /access-point/{reservation_id}` | `200` (the same body) or `409 / 1008`. | `202`: a new start, as for each `restore_failed`. |
| `PUT /access-point/{reservation_id}/internet`, QoS profile | The change went to the old access point. | `409 / 1007`. |

In the other cases of `restore_failed`, 4.1.1 already operated in this way. The rules:
[API client guide, 8.7](api-client-guide-4.2.0.md#87-read-the-access-point-and-the-watchdog) and
[10.6](api-client-guide-4.2.0.md#106-stop-the-access-point).

**Effect.** An API client that stops the access point finds it stopped. A test that examines the
disconnection of the Wi-Fi client after the stop gets the correct result.

### 3.2 RV-07: the stop after a start

**The case.** `DELETE /access-point/{reservation_id}` after `start_failed`, or during a start. The
reservation ends at the same time (expiry or release), and the antenna is reserved again.

| 4.1.1 | 4.2.0 |
|---|---|
| The stop waited for the start of the other API client (up to about 40 s), then stopped its access point. | `404` with the reason, or `503 / 1006` with `Retry-After` if the antenna is busy. The access point of the other API client stays active. |

The two answers were already possible for the stop. The rules:
[API client guide, 10.6](api-client-guide-4.2.0.md#106-stop-the-access-point).

**Effect.** The stop does not wait for a long time, and it does not stop the access point of
another API client.

### 3.3 RV-08: `503 / 1012` on the stop of the leftovers of a start

**The case.** `DELETE /access-point/{reservation_id}` after a start that failed or that the stop
cancelled, when the server cannot stop what the start left (usually hostapd stuck in the kernel).

| Item | 4.1.1 | 4.2.0 |
|---|---|---|
| The answer of the stop | `503 / 1012` immediately. | `503 / 1012` after up to 15 s of server repeats, as for an active access point. |
| `GET /access-point/{reservation_id}` | `state: reserved`. | `state: stop_failed`. |
| A create | `202`. If the leftovers were still there, the antenna went to quarantine. | `409 / 1012`: repeat the stop first. |
| The repeated stop | It stopped the leftovers again. | The same, and `200` also if nothing is left. |

This is the behavior that the guide of 4.1.1 already tells for each `503 / 1012`:
[API client guide, 10.6](api-client-guide-4.2.0.md#106-stop-the-access-point) and
[14](api-client-guide-4.2.0.md#14-times-and-timeouts).

**Effect.** After `1012`, the state tells that the stop did not complete. The antenna does not go to
quarantine because of a create.

### 3.4 RV-15: the NAT check of `GET /status`

**The case.** An access point with Internet access has no NAT rule, and another antenna has a
name that starts with the same characters (for example `wlan1` and `wlan10`). The USB antennas
(`wlx<mac>`) are not affected: their names have the same length.

| 4.1.1 | 4.2.0 |
|---|---|
| `checks.iptables_nat.configured: true`, `service.health` can be `good`. | `checks.iptables_nat.missing` has the antenna, `configured: false`, `service.health: degraded`. |

The fields: [API reference, `get_status`](api-4.2.0.md#get_status).

**Effect.** `GET /status` tells the truth in this case.

### 3.5 ARCH-11 D2: a hostapd crash by a signal other than `SIGSEGV`

**The case.** During a create, hostapd stops with a crash signal other than `SIGSEGV`: `SIGABRT`
(an internal check of hostapd), `SIGBUS`, `SIGILL` or `SIGFPE`. This is rare.

| 4.1.1 | 4.2.0 |
|---|---|
| `state: start_failed`, `error.stage: hostapd`, `error.message: hostapd exited with code -6 on <antenna>`. No retry. The reservation stays valid. | A radio failure, as a `SIGSEGV`: the server starts the access point again. `state: starting` for a longer time, then the access point. If all the starts fail: `404` with `reservation_invalidated`, and the antenna is quarantined. |

A stop signal (`SIGTERM`, `SIGKILL`, `SIGINT`, `SIGHUP`) is not a radio failure: `start_failed`
as before. Each message of a death by a signal now gives the name of the signal, not a negative
code. The rules: [API client guide, 11](api-client-guide-4.2.0.md#11-radio-failures-such-as-a-hostapd-crash).

**Effect.** The guide of 4.1.1 already tells that a hostapd crash is a radio failure. Now all the
crashes obey it.

### 3.9 USB-1 (point 1): an antenna that comes again as a new radio

**The case.** A USB antenna disconnects for some seconds under an active access point, and comes
again with the same name, as a new radio. This is rare.

| 4.1.1 | 4.2.0 |
|---|---|
| The watchdog did not see it: `state: active`. hostapd continued on the new radio. The firmware timed out, and the host could stall. | In 5 s, the watchdog stops the access point and quarantines the antenna. The next call with the ID answers `404` with `reservation_invalidated`. |

The rules: [API client guide, 11](api-client-guide-4.2.0.md#11-radio-failures-such-as-a-hostapd-crash).

**Effect.** The guide of 4.1.1 already tells this answer for a disconnected antenna. Now a short
disconnection gets it too.

### 3.6 USB-1 (point 2): dnsmasq without its DHCP socket

**The case.** dnsmasq starts, but it cannot bind its DHCP socket to the antenna (for example the
antenna went away for some seconds and came again). dnsmasq does not stop for this error.

| Operation | 4.1.1 | 4.2.0 |
|---|---|---|
| Create: `GET /access-point/{reservation_id}` | `state: active`. No client got an address. | `state: start_failed`, `error.stage: dhcp`. The rules of `start_failed`: [API client guide, 10](api-client-guide-4.2.0.md#10-what-to-do-with-each-answer). |
| Access point that runs, after a repair of the gateway address | `state: active`. No client got an address. | `restoring_dhcp`, then `active` or a restore of the access point, as for each stop of dnsmasq. `restarts.dhcp` increases. |

**Effect.** The state tells the truth. A client that cannot get an address is not hidden.

### 3.7 FS-23: a block rule of an earlier run

**The case.** The cleanup at the start of the service could not remove an Internet block rule of
an antenna (for example the xtables lock was busy). Then an API client starts an access point
with `internet.enabled: true` on that antenna. This is rare.

| 4.1.1 | 4.2.0 |
|---|---|
| `internet.enabled: true` and `GET /status` without a problem, but the old rule refused each packet of the clients to the Internet. The release kept the rule. | The start of the access point removes the old rule. The clients get the Internet access. |

**Effect.** The clients get what `internet.enabled` tells.

### 3.8 FS-23: a host without IPv6

**The case.** The kernel of the Wi-Lab host has no IPv6 (`ipv6.disable=1`). This depends on the
installation, not on the API client.

| 4.1.1 | 4.2.0 |
|---|---|
| Each create: `state: start_failed`, `error.stage: host_guard` (ip6tables cannot work). | The create operates. The host guard is IPv4 only. |

**Effect.** Wi-Lab operates on such a host.

## 4. What to do in an API client

1. Make sure that your code does not expect `active: true` with `state: restore_failed` (RV-01).
2. Make sure that the HTTP timeout of the stop is the value of
   [API client guide, 14](api-client-guide-4.2.0.md#14-times-and-timeouts): the stop of the
   leftovers of a start can take up to approximately 60 s (RV-08).
3. If your code uses QoS: send each number of the body of `start_qos_profile` as a JSON number
   (RV-10).
