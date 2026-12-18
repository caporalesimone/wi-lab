# RV-21a: The Frontend Documents Tell the Real Web UI

**Release:** 4.2.0  
**Type:** correction of documents (found by the review of 2026-12-01; decision of the user
2026-12-17). The rewrite of `README.md` in STE is [RV-21b](rv-21b-readme-in-ste.md).  
**Files:** [frontend/README.md](../../../frontend/README.md), `frontend/SETUP.md` (removed)

## What changed

`frontend/README.md` had wrong facts:

- The example of `environment.ts` had `apiUrl: 'http://localhost:8080/api/v1'` and an
  `authToken`. The real files have `apiUrl: '/api/v2'` and no token: the login dialog keeps the
  token in `localStorage`.
- It told about `409 / 1001` and `500 / 1003`. The server does not answer `1001` since 4.0.0, `1003`
  is a `503`, and an invalidated reservation is a `404`.
- The build with Node 18, a global Angular CLI and nginx was not the real one.

The new `frontend/README.md` tells what the code does: the configuration, the answers of the API in
the web UI (read from `recovery-response.ts` and `app.component.ts`), and the build in Docker
(`make build-frontend`, `make frontend-check`, `make frontend-test`). It links the API client
guide for the rules.

`frontend/SETUP.md` was in Italian, with the same old build: it is removed.
