# Web UI: Refactor (UI)

**Priority:** 5.0.0  
**Status:** TO DESIGN  
**Estimated Effort:** large  

## Description

The web UI is made again in 5.0.0. The design is not done. The ideas collected so far:

| File | Content |
|---|---|
| [frontend/new-application.md](frontend/new-application.md) | The new application. |
| [frontend/docker-container.md](frontend/docker-container.md) | The frontend in a container. |
| [frontend/accounts.md](frontend/accounts.md) | Accounts and roles. |
| [frontend/missing-functions.md](frontend/missing-functions.md) | Functions of the API that the web UI of today does not use. |
| [ui-polling.md](ui-polling.md) | Polling or events. |
| [ui-api.md](ui-api.md) | A separate API for the web UI only. |
| [usage-1-access-point-usage.md](usage-1-access-point-usage.md) | The usage statistics of each antenna (moved from the series 4). |

In the series 4, the web UI gets only small corrections. These web UI parts of activities of the
series 4 wait for the new web UI (moved on 2026-12-16):

| Activity | Web UI part | Data in the public API |
|---|---|---|
| TRAFFIC-1 ([../../4.x/activities/traffic-1-antenna-mac-and-traffic.md](../../4.x/activities/traffic-1-antenna-mac-and-traffic.md)) | The MAC address in the antenna card; a live counter of the traffic in the access point card. | 4.4.0 |
| CLIENT-STATS ([../../4.x/activities/client-statistics.md](../../4.x/activities/client-statistics.md)) | Part 3: the table of the clients, with generation, rates, signal, traffic and connected time. | 4.10.0 |
