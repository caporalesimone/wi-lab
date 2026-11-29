# Feature: Device Capabilities in the Reservation

**Priority:** 5.0.0 (changes the body of the reservation)  
**Status:** NOT STARTED in this branch. The branch `feature/device-capabilities` had an
implementation. This folder keeps its documents and tests **only as documentation**.  
**Estimated Effort:** to define  

> **STOP: do not implement this feature without a discussion first.**
>
> The owner of the project is not sure that this feature is a good choice. The idea of
> capabilities failed one time: the branch `feature/device-capabilities` implemented it, and that
> branch was abandoned and not merged.
>
> If a request asks to implement capabilities (also with different words, for example
> "reserve an antenna by band", "required_capabilities", "capability registry"), do not write
> code. First do these steps:
>
> 1. Tell the owner about this warning.
> 2. Discuss why the first implementation failed, and what is different now.
> 3. Discuss the alternatives that exist today: `interface` in `POST /api/v2/reservations`,
>    `GET /api/v2/antennas/{interface}/capabilities` and `antenna_selection`.
> 4. Start only after the owner gives an explicit decision, after the discussion.

## Description

On the branch `feature/device-capabilities`, each antenna in `config.yaml` declared its
capabilities (`2.4ghz`, `5ghz`). A reservation had to give `required_capabilities`. The server
gave the antenna with the fewest extra capabilities that obeyed the request, so that a dual-band
antenna stayed free for a request that needs both bands.

This branch does not have it. Today an API client selects an antenna with `interface` in
`POST /api/v2/reservations`, and `GET /api/v2/antennas/{interface}/capabilities` tells what the
antenna can use. The configuration selects the antenna for a reservation without `interface`
(`antenna_selection`).

The decision for 5.0.0 is in `Fable-Notes.md`, ARCH-11 D3.

## Files

The files are copied as-is from the last commit of the branch (`d794cfd`), with no change. Do
not change them: they record what the other branch did. They do not run: `pytest`, `ruff` and
`mypy` do not read `TODOs/`.

| File | Origin on the branch | Content |
|---|---|---|
| `design.md` | `TODOs/completed/device-capabilities.md` | The full design (2519 lines): problem, selection algorithm, configuration schema, configuration validator, API, frontend, tests, review log, implementation status. Read its §18 first. |
| `future-capabilities.md` | `TODOs/future-capabilities.md` | What to do when a capability other than a band is added, and the role of `kind`, `group` and `type`. |
| `tests/test_reservation_pool.py` | `tests/test_reservation_pool.py` | The selection rule on a pool of ten antennas (four dual-band, three 2.4 GHz only, three 5 GHz only), with random sequences checked against a brute-force statement of the rule. |
| `tests/test_reservation_capabilities.py` | `tests/test_reservation_capabilities.py` | The API of the reservation with capabilities: validation, selection, `409` and its estimate. |

## Differences from This Branch

If 5.0.0 uses this design, these points changed after the branch:

- The API prefix is `/api/v2` and the paths changed (`/reservations`, `/access-point/{reservation_id}`, `/antennas`).
- The `dual` band does not exist. A network uses one band.
- `POST /api/v2/reservations` accepts `interface`. The branch removed the selection of one given antenna.
- The configuration section `networks` is now `antennas`, and the discovery finds the antennas.
- The error envelope is `{"detail": {"code", "reason", "message"}}`.
