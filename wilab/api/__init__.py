import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
)
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from .. import log, uptime
from ..config import AppConfig, load_config
from ..reservation import DeviceBusyError
from ..version import __version__
from ..wifi.manager import NetworkNotActive
from .context import AppContext
from .docs_page import swagger_ui_page
from .errors import (
    DEVICE_BUSY_RETRY_AFTER,
    ApiErrorCode,
    api_error_response,
    document_errors,
    domain_error,
)
from .routes import is_api_path
from .routes import router as api_router
from .routes.recovery_responses import device_busy_detail

logger = logging.getLogger(__name__)

# The reservation in a request path, for the log context (ARCH-10).
_RESERVATION_PATH = re.compile(r"^/api/v\d+/(?:reservations|access-point)/([0-9a-f]+)(?:/|$)")

API_DESCRIPTION = """
Wi-Lab creates Wi-Fi access points for tests on the antennas (the Wi-Fi adapters)
of a host. A client reserves an antenna, creates one access point on it, uses it,
and then releases the antenna.

## Quick start

1. `GET /api/v2/antennas`: see the antennas, how many are free, and the limits of a reservation.
2. `POST /api/v2/reservations` with the header `Idempotency-Key: <a new UUID>` and the body
   `{"duration_seconds": 600, "interface": null}`: keep the `reservation_id` of the answer.
3. `POST /api/v2/access-point/{reservation_id}` with the settings: the answer is `202`, the start runs in the background.
4. `GET /api/v2/access-point/{reservation_id}` every 1 s to 2 s, until `state` is not `starting`: `active` is a success, `start_failed` a failure (see `error`).
5. `DELETE /api/v2/reservations/{reservation_id}`: the server stops the access point and frees the antenna.

Each operation below gives its answers and the client action for each answer.

## Conventions

- **Base path:** `/api/v2`.
- **Authentication:** every operation needs the header `Authorization: Bearer <auth_token>`
  (`auth_token` of the server configuration). In this page, use **Authorize**. Without a
  correct token the answer is `401`.
- **Identifiers:** `interface` (for example `wlx7419f8176286`) identifies an antenna.
  `reservation_id` identifies a reservation. `GET /api/v2/antennas` shows it to every API client
  with the token. Use only the `reservation_id` of your reservations.
- **JSON types are strict:** a number sent as a string (`"6"`), `true` for a number, or a
  number for a boolean is a `422`. A field that the schema does not have is a `422` too.
- **Time:** timestamps are RFC 3339 strings in UTC with a `Z` suffix, in whole seconds
  (`2026-11-19T23:00:00Z`): always 20 characters, no fraction. A deadline (`expires_at`,
  `frees_at`, `next_available_at`) is rounded up, any other time down. Durations, `expires_in`, `next_available_in` and the
  `Retry-After` header are in seconds. An unlimited reservation has `expires_at: null`.
- **Answers without data** are `{"detail": "a sentence"}`. Do not parse the sentence.
- **Stability:** two items of the series 4 are not stable. They can change in any
  release. `radio.tx_power_level` and `radio.tx_power`: the MT7921U ignores the level in AP
  mode and `reported_dbm` is not a measurement.
- **QoS is experimental.** All of the **QoS Profiles** group will change in a future version:
  its API and its behavior. Do not use it in a stable test setup or in API client logic.

## Errors

Every error has the same body. Use the HTTP status, `detail.code` and `detail.reason` for
control flow. `detail.message` is for display only.

```json
{"detail": {"code": 1006, "reason": "device_busy", "message": "text for display"}}
```

**Domain codes**

| HTTP | `code` | `reason` | `Retry-After` | Operations | Client action |
|---|---|---|---|---|---|
| 503 | 1002 | `device_recovering` | 10 s | Reserve | Repeat the same request after `Retry-After`. |
| 503 | 1003 | `device_unavailable` | no | Reserve | No antenna is usable. Do not retry automatically; read `GET /status`. |
| 409 | 1005 | `no_device_available` | no | Reserve | All antennas are reserved. Repeat after `detail.next_available_in` (an estimate) or after a backoff. |
| 503 | 1006 | `device_busy` | 2 s | Access point (read, stop, Internet), QoS profile; create only in its `200` case; reserve only while a request with the same `Idempotency-Key` runs | Nothing was changed. Repeat the same request after `Retry-After`. |
| 409 | 1007 | `access_point_not_active` | no | Stop, Internet, QoS profile | The reservation is valid but no access point runs. Create one first. For a stop: nothing to do. |
| 409 | 1008 | `access_point_already_active` | no | Create | An access point with other settings runs or starts. Read it, or stop it first. |
| 409 | 1009 | `restoration_in_progress` | no | Create | The watchdog repairs the access point. Poll the access point until `state` is `active` or `reserved`. Create only if `state` is `reserved`. |
| 409 | 1010 | `qos_profile_already_active` | no | Start a QoS profile | Stop the profile first. |
| 409 | 1011 | `qos_profile_not_active` | no | Stop a QoS profile | Nothing to do. |
| 503 | 1012 | `stop_incomplete` | 5 s | Stop | The stop did not complete. Repeat the stop after `Retry-After`, until `200`. |
| 409 | 1012 | `stop_incomplete` | no | Create, Internet, QoS profile | The last stop did not complete. Repeat the stop until `200`, then send the request again. |
| (200) | 1013 | `startup_failed` | no | Read the access point: in `error`, with `state: start_failed` | The start failed and was rolled back; `error.stage` says where. The reservation is valid. Do not retry automatically. |
| 409 | 1014 | `idempotency_key_conflict` | no | Reserve | The `Idempotency-Key` was used with a different body, or its reservation ended (`detail.ended_reason`). Do not retry with this key; make a new key for a new reservation. |

**Generic codes** (`code` is the HTTP status)

| HTTP | `reason` | Meaning | Client action |
|---|---|---|---|
| 401 | `unauthorized` | The token is missing or wrong. | Correct the token. |
| 403 | `forbidden` | Maintenance: `X-Confirm-Password` is missing or wrong, or protected commands are disabled. | Correct the header. |
| 404 | `reservation_expired`, `reservation_invalidated` | The reservation ID is no longer valid: it expired, or its antenna was quarantined. | Reserve again. Do not release the old ID. |
| 404 | `reservation_released`, `reservation_not_found` | The reservation was released, or the ID was never valid (or ended more than one hour ago). | Nothing to release. |
| 404 | `not_found` | The antenna or the path does not exist. | Correct the request. |
| 405 | `method_not_allowed` | The path exists, but not with this method. | Correct the request. |
| 422 | `validation_error` | The request is not valid, or the antenna cannot do what is asked. The message starts with the path of the refused field (`radio.channel: ...`). | Correct the request. |
| 500 | `internal_server_error` | Unexpected server error. | Do not retry automatically. |
| 503 | `service_unavailable` | Antenna capabilities: the radio cannot be read now. | Repeat after some seconds. |

On a path with a `reservation_id`, a `404` always has one of the four `reservation_*`
reasons. These four values are stable.

## Retry rules

1. **Retry automatically only an answer that has a `Retry-After` header** (`503` with code
   1002, 1006 or 1012). Send the same request again after that number of seconds.
2. **`409 / 1005`** is ordinary contention: wait `detail.next_available_in`, or use a backoff.
3. **Do not retry** a `401`, `403`, `422`, `500`, `503 / 1003`, or another `409`: correct
   the request or the state first (see the tables above).
4. **The server retries radio failures itself** during a create (hostapd crash, radio
   timeout). The client never repeats a create because a start failed.
5. **Lost answer** (transport timeout, connection closed): this is not an answer of the
   server. What to do depends on the operation:

| Operation | After a lost answer |
|---|---|
| Any `GET` | Repeat it. |
| Reserve | Send the same body again, with the same `Idempotency-Key`. The same key never reserves a second antenna: the answer is the same reservation. |
| Create the access point | Send the same body again (`202` or `200`), or poll the access point. The same body never starts a second access point. |
| Stop the access point | Repeat it. `409 / 1007` means that the first request stopped it. |
| Release | Repeat it. `404` with `reservation_released` means that the first request released it. |
| Set the Internet access (`PUT`) | Repeat it: the operation is idempotent. |

6. **Polling:** the access point every 1 s to 2 s during a start or a repair; `GET /status`
   every 10 s to 30 s. `GET /status` and `GET /antennas` usually run no host command.
7. **HTTP timeout of the client:** 30 s. For the stop of the access point and for the release
   use 120 s: they wait for a start in progress to roll back (a maximum of 30 s), the stop
   repeats an incomplete stop for 15 s, and the release waits for an operation in progress on
   the antenna.
8. **Limits of the repeats:** repeat an answer with `Retry-After` until a time limit for the
   operation, not a number of times: 10 minutes for the reserve, 2 minutes for the other
   operations. Do not start a repeat that goes after the limit.

The full client procedure is in `docs/api/4.1.2/api-client-guide-4.1.2.md`. All codes are in
`docs/error-codes.md`.
"""

OPENAPI_TAGS = [
    {"name": "System", "description": (
        "Health of the service. Poll `GET /status`: `service.health` is `good` or `degraded`, and "
        "`service.degraded_reasons` gives each cause with a stable code."
    )},
    {"name": "Antennas", "description": (
        "The antennas that Wi-Lab manages. Their state and the reservation limits, one antenna with "
        "its repair health, and what an access point on it can use (encryptions, Wi-Fi generations, "
        "channel widths, channels). Only the token is necessary, not a reservation."
    )},
    {"name": "Reservation", "description": (
        "Reserve, read and release an antenna. The `reservation_id` of the answer is the path "
        "parameter of the access point operations. A reservation ends when it is released, when it "
        "expires, or when its antenna is quarantined; then every call with its ID answers `404` "
        "with a stable `detail.reason`."
    )},
    {"name": "Access point", "description": (
        "Create, read and stop the access point of a reservation, and set its Internet access. "
        "One reservation has a maximum of one access point. The create is asynchronous: poll "
        "`GET /access-point/{reservation_id}` for the result. A watchdog repairs an access point "
        "that fails (`state`), and `restarts` counts its repairs. `error` tells why the last create failed."
    )},
    {"name": "QoS Profiles", "description": (
        "**Experimental:** QoS will change in a future version, its API and its behavior. Do not "
        "use it in a stable test setup or in API client logic. It is not tested. Traffic shaping "
        "(bandwidth, delay, loss) on the access point of a reservation, as a sequence of steps. "
        "A profile is lost when the watchdog restarts the access point."
    )},
    {"name": "Maintenance", "description": (
        "Operator commands, not for clients; they can be removed in a future version. Each one needs "
        "the token and the header `X-Confirm-Password`, equal to `protected_commands_password` of the "
        "server configuration. Without that setting they are disabled (`403`)."
    )},
]


def _candidate_frontend_paths() -> list[Path]:
    project_root = Path(__file__).resolve().parents[2]
    return [
        project_root / "frontend" / "dist" / "wi-lab-frontend" / "browser",  # Docker build output
    ]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # The context was built with the app (no thread yet): start it in its fixed
    # order, and stop it at shutdown (ARCH-5).
    context: AppContext = app.state.context
    uptime.mark_started()
    context.start()
    yield
    context.stop()


def _keep_example_nulls(paths: dict, routes: list) -> None:
    """Put back the null values of the routes' own request and response examples.

    FastAPI builds the schema with exclude_none, which also drops every null
    from the examples: `service.restart_required: null` or `reservation: null` vanished
    from Swagger although the API always sends them, and `interface: null` vanished from
    the reservation body. The examples are the route's own, copied as written; nothing
    is added.
    """
    from fastapi import routing
    from fastapi.openapi.utils import _get_api_route_for_openapi

    # The same walk as FastAPI's get_openapi (routers are included lazily).
    for context in routing.iter_route_contexts(routes):
        route = _get_api_route_for_openapi(context)
        if route is None:
            continue
        for method in route.methods or ():
            operation = paths.get(route.path_format, {}).get(method.lower())
            if operation is None:
                continue
            body = operation.get("requestBody", {}).get("content", {}).get("application/json")
            for param in route.dependant.body_params:
                for name, entry in (getattr(param.field_info, "openapi_examples", None) or {}).items():
                    if body is not None and "value" in entry and name in body.get("examples", {}):
                        body["examples"][name]["value"] = entry["value"]
            for code, response in (route.responses or {}).items():
                media = response.get("content", {}).get("application/json", {})
                target = operation.get("responses", {}).get(str(code), {}).get("content", {}).get("application/json")
                if target is None:
                    continue
                if "example" in media:
                    target["example"] = media["example"]
                for name, entry in media.get("examples", {}).items():
                    if "value" in entry and name in target.get("examples", {}):
                        target["examples"][name]["value"] = entry["value"]


def create_app(config: AppConfig | None = None) -> FastAPI:
    """The application and its AppContext, built from *config* (default: load_config()).

    Nothing runs until the lifespan starts the context.
    """
    if config is None:
        config = load_config()
    app = FastAPI(
        title="Wi-Lab", version=__version__, lifespan=lifespan,
        description=API_DESCRIPTION, openapi_tags=OPENAPI_TAGS,
        docs_url=None,   # served below, with the token masked in the cURL box
    )

    @app.get("/docs", include_in_schema=False)
    def swagger_ui() -> HTMLResponse:
        return swagger_ui_page(app.openapi_url or "/openapi.json", app.title)
    app.state.context = AppContext.build(config)

    @app.exception_handler(StarletteHTTPException)
    async def api_http_exception(request: Request, exc: StarletteHTTPException) -> Response:
        path = request.url.path
        if not is_api_path(path) or exc.status_code < 400:
            return await http_exception_handler(request, exc)
        return api_error_response(request, exc.status_code, exc.detail, headers=exc.headers)

    @app.middleware("http")
    async def log_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Every record written for a request on a reservation carries it and its antenna (ARCH-10)."""
        match = _RESERVATION_PATH.match(request.url.path)
        if match is None:
            return await call_next(request)
        reservation_id = match[1]
        antenna = next((
            device for device, reservation in app.state.context.reservations.snapshot().items()
            if reservation.reservation_id == reservation_id
        ), None)
        with log.context(antenna=antenna, reservation=reservation_id):
            return await call_next(request)

    @app.middleware("http")
    async def answer_unexpected_errors(request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Answer an unexpected exception here, keeping the connection open.

        An `Exception` handler would run in Starlette's outermost middleware,
        which re-raises after answering: uvicorn then closes the connection, and
        the client's next keep-alive request on it fails with a transport error
        (seen as ReadError / RemoteProtocolError right after a 500).
        """
        try:
            return await call_next(request)
        except Exception:
            logger.exception("Unhandled error in %s %s", request.method, request.url.path)
            if is_api_path(request.url.path):
                return api_error_response(request, 500, None)
            return PlainTextResponse("Internal Server Error", status_code=500)

    @app.exception_handler(NetworkNotActive)
    async def access_point_not_active_handler(request: Request, exc: NetworkNotActive) -> JSONResponse:
        # API-2: one answer for "valid reservation, no network", distinct from 404.
        return api_error_response(
            request, 409, domain_error(ApiErrorCode.ACCESS_POINT_NOT_ACTIVE, str(exc)),
        )

    @app.exception_handler(DeviceBusyError)
    async def device_busy_exception_handler(request: Request, exc: DeviceBusyError) -> JSONResponse:
        # RACE-1: never park a request thread behind a slow operation on the same adapter.
        return api_error_response(
            request, 503, device_busy_detail(),
            headers={"Retry-After": str(DEVICE_BUSY_RETRY_AFTER)},
        )

    # Configure CORS if origins are specified in config
    if config.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["Retry-After"],
        )
        logger.info("CORS enabled for origins: %s", config.cors_origins)
    else:
        logger.info("CORS disabled (no cors_origins configured)")

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> Response:
        errors = exc.errors()
        if errors:
            first = errors[0]
            loc_parts = [str(part) for part in first.get("loc", []) if part not in ("body", "query", "path", "header")]
            # pydantic prefixes errors raised by validators with "Value error, ".
            msg = first.get("msg", "Request validation failed").removeprefix("Value error, ")
            # One format for every path: `radio.channel_width: ...`, like the
            # paths the create body adds to the rules that compare fields.
            detail = f"{'.'.join(loc_parts)}: {msg}" if loc_parts else msg
        else:
            detail = "Request validation failed"
        return api_error_response(request, 422, detail)

    # Include API router
    app.include_router(api_router)

    # /api/v1 was removed in 4.0.0 (the contract changed): 404 for every method,
    # not 405 from the frontend catch-all. Nothing of v1 is kept.
    @app.api_route(
        "/api/v1/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
        include_in_schema=False,
    )
    async def removed_api_v1(rest: str) -> None:
        raise StarletteHTTPException(status_code=404)

    # Serve static files (frontend) if directory exists
    frontend_candidates = _candidate_frontend_paths()
    frontend_path = next((path for path in frontend_candidates if path.is_dir()), None)

    if frontend_path:
        frontend_root = frontend_path.resolve()

        @app.get("/", include_in_schema=False)
        async def serve_index() -> Any:
            index_path = frontend_root / "index.html"
            if index_path.is_file():
                return FileResponse(index_path)
            return {"error": "Frontend index.html not found"}

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_frontend(full_path: str) -> Any:
            # Unknown API paths, including the removed /api/v1, and the paths of the
            # API documentation are never the frontend: a 404.
            if is_api_path("/" + full_path) or full_path.split("/", 1)[0] in {"docs", "redoc", "openapi.json"}:
                raise StarletteHTTPException(status_code=404)

            # Never serve anything outside the frontend directory (SEC-1): an absolute
            # path (`GET //etc/shadow`, no frontend URL starts with "//") or `..`
            # segments that leave it are a 404, not even the page.
            candidate = (frontend_root / full_path).resolve()
            if full_path.startswith("/") or not candidate.is_relative_to(frontend_root):
                raise StarletteHTTPException(status_code=404)
            if candidate.is_file():
                return FileResponse(candidate)

            index_path = frontend_root / "index.html"
            if index_path.is_file():
                return FileResponse(index_path)
            return {"error": "Frontend not found"}

        logger.info("Frontend static files served from %s", frontend_path)
    else:
        tried = ", ".join(str(path) for path in frontend_candidates)
        logger.warning("Frontend directory not found. Tried: %s. Skipping static file serving.", tried)

    # Inject examples for OpenAPI/Swagger documentation
    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        openapi_schema = get_openapi(
            title=app.title,
            version=app.version,
            routes=app.routes,
            description=app.description,
            tags=app.openapi_tags,
        )
        # Examples live next to their model or route (API-9); only the shared error
        # envelope is added here.
        document_errors(openapi_schema)
        _keep_example_nulls(openapi_schema["paths"], app.routes)
        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app
