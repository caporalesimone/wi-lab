# Wi-Lab Frontend

The web UI of Wi-Lab (Angular). The Wi-Lab service serves it at `http://<host>:8080/`, from
`frontend/dist/wi-lab-frontend/browser`. The same service gives the API (`/api/v2`).

The web UI will be made again in 5.0.0, with its own API. Until then it gets only small corrections.

## What the web UI does

- It shows the antennas and the access points, and reads them again each 5 s.
- It reserves an antenna, starts and stops an access point, and enables or disables the Internet
  access.
- It keeps the reservations of the browser in `localStorage`, and validates them against the API
  when the page opens.

## Configuration

`src/environments/environment.ts` (development) and `src/environments/environment.prod.ts`
(production build):

```typescript
export const environment = {
  production: true,
  apiUrl: '/api/v2',        // the API of the same service
  pollingInterval: 5000     // milliseconds
};
```

The web UI has no token in its files. The login dialog asks for the token (`auth_token` of
`config.yaml`) and keeps it in `localStorage` of the browser.

## Answers of the API in the web UI

The rules for each answer are in the
[API client guide](../docs/api/4.2.0/api-client-guide-4.2.0.md). The web UI:

| Answer | What the web UI does |
|---|---|
| `503 / 1006` (antenna busy) | It repeats the request after `Retry-After`. |
| `503 / 1002` on a reservation (antenna in recovery) | It waits for `Retry-After`, then reserves again. |
| `503 / 1003` on a reservation (antenna quarantined) | It tells the person to select another antenna, or to reserve without an antenna. |
| `409 / 1005` (no antenna free) | It shows when the next antenna becomes free (`next_available_in`). |
| `404` on a reservation | It shows the reason (`reservation_released`, `reservation_not_found`, `reservation_expired`, `reservation_invalidated`) and removes the reservation from the browser. |
| `409 / 1007`, `1008`, `1009`, `1012` | It shows a sentence that tells what to do. |
| Another error | It shows the HTTP status and the body of the answer. |

## Build and checks

The build runs in Docker (`node:20-alpine`): Node.js is not necessary on the host.

```bash
make build-frontend    # production build; reload the page to get it
make frontend-check    # compile only, publish nothing
make frontend-test     # the specs of the frontend (Node test runner in Docker)
```

`install.sh` also builds the frontend. If the folder of the build did not exist when the service
started, restart the service: it looks for the folder only at its start.
