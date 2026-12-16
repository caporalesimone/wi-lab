# API-11: The Idempotency Key of the Reservation

**Release:** 4.0.1  
**Type:** breaking change of the API  

## What changed

`POST /reservations` requires the header `Idempotency-Key`. A request without it answers `422`.

- If the answer of a reservation is lost, the API client sends the same request again with the same
  key. The server answers with the same reservation, and does not reserve a second antenna.
- The same key with a different body, or with a reservation that ended, answers `409 / 1014`
  (`idempotency_key_conflict`), with `detail.ended_reason`.
- A repeat that arrives while the first request runs waits for it (a maximum of 10 s), then
  answers `503 / 1006` with `Retry-After: 2`.
- The server keeps a key while its reservation is valid and for one hour after its end, in memory
  only.
- The web UI sends a new key for each reservation that the user selects.
- The documents said that no operation returns `reservation_id` again. That was not correct:
  `GET /antennas` shows it. The documents are corrected.

## Why

Before 4.0.1, a lost answer sometimes reserved an antenna with an ID that nobody knew. The antenna stayed
reserved until the reservation expired, and an unlimited reservation stayed until an operator
released it. The key is in a header, not in the body, because the header `Idempotency-Key` is the
usual place for this value.

## Where the details are

- The rules for the API client and an example: [api-client-guide-4.1.1.md, 7.2](../../api/4.1.1/api-client-guide-4.1.1.md#72-the-idempotency-key).
- The input: [api-4.1.1.md, `create_reservation`](../../api/4.1.1/api-4.1.1.md#create_reservation).
- The code `1014`: [error-codes.md](../../error-codes.md).
- The server side (map of the keys, wait, lock): [architecture.md, section 4](../../architecture.md#4-reservation-lifecycle).
