# KEEPALIVE: The Server Keeps an Idle Connection for 60 s

**Release:** 4.1.0  
**Type:** correction (API server)  

## What changed

The server closes an HTTP connection that is idle for 60 s (`KEEP_ALIVE_SECONDS` in `main.py`,
the `timeout_keep_alive` of uvicorn). Before, it used the default of uvicorn: 5 s.

The value is longer than the longest polling interval that the
[API client guide](../../api/4.1.1/api-client-guide-4.1.1.md#14-times-and-timeouts) recommends (30 s). The
guide also tells the API client to keep an idle connection for less time, and to send a `GET`
again after a network error. `test_keep_alive.py` checks the value and that uvicorn gets it.

## Why

In a long run of an API client on 2026-12-01 (17:54 to 18:50 UTC), 4 requests failed with a
network error, approximately each 5 minutes. The journal of the server had no error at those
times. The API client polled each 5 s exactly, on the same connection. When a request started at
the moment the server closed the idle connection, the request failed.

## Not verified

A long run of an API client did not run again after the correction.
