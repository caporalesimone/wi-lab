# TEST-03: A Jump of the Clock With an Active Reservation (STAB-5)

**Release:** 4.1.0  
**Type:** test on the machine  
**Date:** 2026-12-01  

## What was tested

The expiry of the reservations and of the access points uses the monotonic clock. A change of the
wall clock (an NTP correction, a VM that continues after a pause) must not expire a reservation
early.

1. Reserve an antenna for 600 s.
2. Stop NTP (`timedatectl set-ntp false`) and move the clock +2 h (`date -s "+2 hours"`).
3. Create an access point on the reservation.
4. Wait 70 s: more than one pass of the expiry loop and more than one check of the watchdog.
5. Move the clock back, start NTP again, and release the reservation.

## Result

**Passed.**

| Step | Answer of `GET /access-point/{reservation_id}` |
|---|---|
| Before the jump | `200`, `state: reserved` |
| After the create (wall clock 21:33:51) | `200`, `state: active` |
| After 70 s (wall clock 21:35:01) | `200`, `state: active` |

The create answered `200`. The reservation of 600 s did not expire, also with a wall clock 2 h
later. The journal has no warning. After the test, NTP synchronized the clock again.

The monotonic expiry is in [architecture.md](../../architecture.md).
