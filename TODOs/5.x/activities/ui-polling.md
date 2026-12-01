# Web UI: Polling of N+1 Requests, or Events (UI-POLL)

**Priority:** 5.0.0 (with the new web UI)  
**Status:** TO DECIDE  
**Estimated Effort:** it depends on the design of the new web UI  

## Description

Today the web UI reads `GET /status` and `GET /antennas` each 10 s. Then it reads
`GET /access-point/{reservation_id}` each 5 s for each reserved antenna, its own and those of other
users (the `reservation_id` is public: [sec-3-public-reservation-id.md](sec-3-public-reservation-id.md)).
These are N+1 requests. Each one reads `iw` and the leases, and can answer `503 / 1006`. With 2 or 3
antennas the cost is very small (test of 2026-11-29: no `503`).

The new web UI of 5.0.0 must select one of these:

1. Keep the polling of N+1 requests.
2. Use events: [event-stream.md](event-stream.md).

**Refused:** put the data of the access point in `GET /antennas`. It repeats `GET /access-point`
(a section `access_point` was added and removed on 2026-11-29).
