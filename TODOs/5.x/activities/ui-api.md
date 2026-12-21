# Web UI: A Separate API for the Web UI (UI-API)

**Priority:** 5.0.0, the first discussion of the series 5: before each other activity of the series 5, also before the CI  
**Status:** AGREED IN PRINCIPLE (user, 2026-12-16). The prefix and the details are to design.  
**Estimated Effort:** ~0.5 day for the base (router, tests, rules), then the operations of each view  

## Description

The API has two types of API client:

- **External tools** (the test teams, scripts, CI pipelines). A change of the API costs much:
  each team must change its code.
- **The web UI of Wi-Lab.** It is in the same repository and it has the same version as the
  backend. A change of the backend and the change of the web UI enter in the same commit.

Thus Wi-Lab gets two API surfaces:

| | Public API | UI API |
|---|---|---|
| URL | `/api/v2/...` (as today) | A separate prefix (to decide, for example `/api/ui/...`) |
| API client | External tools; also the web UI, if it is sufficient | The web UI of Wi-Lab only |
| Stability | The contract: changes only by the rules of the project | No guarantee: it changes when the web UI changes, in the same commit |
| Swagger, `docs/api-<version>.md`, API client guide, contract snapshot | Yes | No. The web UI is aligned with it during the development |
| Bearer token, error envelope, type hints, layers | Yes | Yes |

## Rules (proposed)

1. An operation goes in the UI API when it is only for display (for example statistics), and no
   external tool needs it. If you are not sure, it goes in the public API.
2. If an external tool needs data of the UI API, add an operation to the public API. A new
   operation of the public API is always accepted.
3. The public API never uses the UI API. The UI API can combine data that the public API already
   gives: the rule "data that is already in another API" does not apply to it.
4. The web UI can continue to use the public API. The UI API is for the new views.

## Implementation Tasks

- [ ] Decide the prefix.
- [ ] A router for the UI API, outside the schema of `/docs`.
- [ ] A test: no operation of the UI API is in the contract snapshot, in `docs/api-<version>.md`
      or in Swagger.
- [ ] Change `CLAUDE.md`: the two surfaces, and which rules apply to each one. Today the rules of
      `CLAUDE.md` ask for Swagger and `docs/api-<version>.md` for each API operation.
- [ ] The first operations: the statistics of [usage-1-access-point-usage.md](usage-1-access-point-usage.md),
      and the views that the design of the web UI needs.

## Open Decisions

- The prefix of the URL.
- A different token or role for the UI API, or the same Bearer token (today the web UI uses the
  same token as the API clients). See [frontend/accounts.md](frontend/accounts.md).
