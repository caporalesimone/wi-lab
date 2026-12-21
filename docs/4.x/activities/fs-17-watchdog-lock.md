# FS-17: The Watchdog Gets the Lock While API Clients Poll

**Release:** 4.1.0  
**Type:** correction (reliability)  

## What changed

`GET /access-point/{reservation_id}` holds the lock of the antenna while it runs up to three `iw`
commands: the list of the clients, the channel width and the TX power. With a driver that hangs,
each command can take up to 10 s. An API client polls each 1 s to 2 s, thus the lock was free
only for a moment between two requests. The watchdog tried the lock without a wait, one time each
5 s: it did not check the antenna that needed a restore.

A unit test with a thread that polls reproduced it: 0 checks in 5 attempts.

Now:

1. The watchdog waits for the lock for a maximum of 1.5 s (`LOCK_WAIT` in
   `wilab/wifi/watchdog.py`).
2. The channel width and the TX power of the status are kept for 1.5 s, as the list of the clients
   is. Two reads in 1.5 s of the same antenna run `iw` one time. The stop of the access point
   removes the kept values.

The lock rules are in [architecture.md](../../architecture.md). The meaning of
`radio.channel_width.reported` and `radio.tx_power.reported_dbm` is in
[api-4.1.1.md](../../api/4.1.1/api-4.1.1.md). `test_watchdog.py` checks both changes.

## Why

If a driver hangs, the antenna that needs a repair is the one where `iw` is slow. The API
client polls that access point, and the repair did not start.

## Not verified

A test with a hung driver on the machine did not run.
