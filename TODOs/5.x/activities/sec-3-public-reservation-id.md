# Security: Public `reservation_id` (SEC-3)

**Priority:** 5.0.0  
**Status:** TO DECIDE  
**Estimated Effort:** to define (it depends on the solution)  

## Description

Since 4.0.0, `GET /antennas` shows the `reservation_id` of each reserved antenna to each API client
that has the token. Thus each API client can read, change or stop the access point of a different
API client. The web UI uses this to show, read only, the antennas that other users reserved.

This is accepted for the series 4 (decision of 2026-11-29). In 5.0.0, decide the behavior.

## Possible solutions

1. **Two identifiers:** a public ID, for reading only, and a secret for the commands. The API client
   gets the secret only in the answer of `POST /reservations`.
2. **Accounts and roles:** see [frontend/accounts.md](frontend/accounts.md).

## Breaking Changes

- Yes: the identifiers of the API change.
