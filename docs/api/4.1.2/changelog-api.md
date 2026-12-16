# Changes of the API in 4.1.2

This document is for the developers of the API clients. It tells each difference of the API
between 4.1.1 and 4.1.2: what changes, the effect on an API client, and what to do. Read it
first. Then read the sections of the [API reference](api-4.1.2.md) and of the
[API client guide](api-client-guide-4.1.2.md) that it links.

The documents of 4.1.1 are in [../4.1.1/](../4.1.1/).

## 1. Summary

4.1.2 does not change the API contract. An API client of 4.1.1 operates without a change. Some
rare cases now operate as the guide of 4.1.1 already tells.

| ID | Change | Effect on an API client |
|---|---|---|
| RV-01 | A stop during `restore_failed` stops the access point. The watchdog does not start it again. | None. Make sure that your code does not expect `active: true` with `state: restore_failed`. |

## 2. Changes of the contract

None. No path, field, value, header, status code or error code changes.

## 3. Changes of the behavior

### 3.1 RV-01: `restore_failed` after a cleanup that failed

**The case.** The watchdog restarts an access point. Its cleanup of the old access point fails, and
the antenna is present (for example hostapd stays in the kernel). The state is `restore_failed`.

| Operation | 4.1.1 | 4.1.2 |
|---|---|---|
| `GET /access-point/{reservation_id}` | `state: restore_failed` with `active: true` and all the sections. | `state: restore_failed`, `active: false`, the sections are `null`. |
| `DELETE /access-point/{reservation_id}` | `200`. Some seconds later, the watchdog started the access point again. | `200`. The access point stays stopped. |
| `POST /access-point/{reservation_id}` | `200` (the same body) or `409 / 1008`. | `202`: a new start, as for each `restore_failed`. |
| `PUT /access-point/{reservation_id}/internet`, QoS profile | The change went to the old access point. | `409 / 1007`. |

In the other cases of `restore_failed`, 4.1.1 already operated in this way. The rules:
[API client guide, 8.7](api-client-guide-4.1.2.md#87-read-the-access-point-and-the-watchdog) and
[10.6](api-client-guide-4.1.2.md#106-stop-the-access-point).

**Effect.** An API client that stops the access point finds it stopped. A test that examines the
disconnection of the Wi-Fi client after the stop gets the correct result.

## 4. What to do in an API client

1. Make sure that your code does not expect `active: true` with `state: restore_failed` (RV-01).
