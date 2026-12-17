# Stop, Release and the Other Operations: a Fixed Time Before the Answer

**Priority:** 4.4.0 (moved on 2026-12-16 from the release that is now 4.2.0: 4.4.0 is the only release of the series 4 that changes operations that exist)  
**Status:** TO DESIGN (agreed in principle with the team of the API client on 2026-12-02)  
**Estimated Effort:** ~1 day, and an e2e run  

**Files:** `wilab/api/routes/network.py` (`stop_network`, `STOP_RETRY_BUDGET`), `wilab/reservation.py` (`_delete`), `wilab/wifi/manager.py` (`cancel_start`, `CANCEL_TIMEOUT`), `docs/api/4.2.0/api-client-guide-4.2.0.md` (chapter 14), [rv-03 of 4.1.0](../../../docs/4.x/activities/rv-03-time-limits-of-the-repeats.md)

## Problem

The server does not limit the time before the answer of the stop and of the release:

- The stop: up to 30 s to cancel a start, up to 5 s for the antenna lock, then the repeats of
  an incomplete stop. The budget of 15 s is checked only between two attempts. One attempt can
  take tens of seconds, because each host command has a timeout of 8 s.
- The release: up to 30 s to cancel a start, then the antenna lock **without a timeout**
  (`ReservationManager._delete`), then the cleanup. A repair of the watchdog on a DFS channel
  can hold the lock for more than 60 s.

The other operations on an access point have no guaranteed time either, but they are usually
fast:

- `GET /access-point/{reservation_id}`: 5 s for the antenna lock, then reads of the radio and of
  DHCP. Each host command has its timeout.
- Internet and the QoS profile: 5 s for the antenna lock, then the global firewall lock
  (`NetworkManager._firewall_lock`) **without a timeout**: they wait for the firewall changes of
  the other access points.

Thus chapter 14 of the guide cannot give a fixed value. An API client with an HTTP timeout that
is too short gets a lost answer and not a `503` with `Retry-After`.

## Direction

The work of the stop and of the release runs in a job in the background (as the create). The
request waits for the job for a maximum of N s:

- The job ends in time: the usual answer.
- The stop does not end in time: `503` with `Retry-After`. The job continues. A repeated stop
  joins the job in progress: nothing starts again (today the wait of 30 s for the cancel and the
  budget of 15 s start again).
- The release does not end in time: `200`. The reservation ID is not valid. The cleanup
  continues in the background.

For Internet and the QoS profile, a timeout on the firewall lock (then `503 / 1006` with
`Retry-After`) can be sufficient. Decide it in the design.

Then chapter 14 gives "the server answers within N s" for each operation, and the recommended
HTTP timeout goes down. The team of the API client was told (2026-12-02) that this comes in 4.1.1.
It did not enter 4.1.1. It is now in 4.4.0, with the other changes of the API contract.

## Requests of the team of the API client

1. Until the cleanup in the background ends, the antenna is not given to a new reservation. A
   reserve gets `409 / 1005` with `next_available_in`.
2. `GET /antennas` shows a distinct state until the cleanup ends, so that an API client knows
   when the antenna is really free. Their tests check that the antennas are free immediately
   after the release.
3. A repeated release that gets `404 reservation_released` is correct: they treat it as
   "already released".

Today, both 1 and 2 exist for a cleanup that **failed**: the reserve gets `409 / 1005` with
`next_available_*`, and the antenna state is `cleaning_up`. The design must extend them to a
cleanup that is still in progress, and decide if it is the same state.

## Open decisions

- The new meaning of `200` of the release: "the ID is not valid; the antenna is free, or it
  shows `cleaning_up` until the cleanup ends". This is a change of the behavior of the API: agree
  it with the user and with the team of the API client.
- The value of N for the stop and for the release.
- The interaction with the watchdog, with the expiry loop (it also releases) and with a create
  that starts while a cleanup runs.
