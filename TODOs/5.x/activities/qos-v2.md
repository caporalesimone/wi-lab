# Feature: QoS v2

**Priority:** 4  
**Status:** PROPOSED  
**Estimated Effort:** ~3 days (API and engine), ~1 day (frontend), ~1 day (tests on real radio)  

## Description

QoS is experimental in 4.0: it works, but it is untested on real radios, its API
still follows the 4.0 style and some of its numbers do not mean what the
documentation says. This proposal lists every change worth making before QoS
leaves the experimental state. It is a breaking change of the QoS endpoints only;
everything else stays as it is.

How QoS works today:

- `wilab/network/qos.py` (`QosManager`): on the AP interface, an HTB root
  (`1:`) with one class (`1:10`) shapes the download (traffic towards the
  clients). An `ingress` qdisc redirects everything the clients send to an IFB
  device (`wilab-ifbN`), which has the same HTB tree for the upload. A `netem`
  qdisc under `1:10` adds loss, delay, jitter and corruption.
- `wilab/network/qos_profile.py` (`QosProfileManager`): loads the catalogue
  (`wilab/data/qos-profiles/*.json`, checked against `profile.schema.json`
  first and then against the Pydantic models), and runs one profile per
  interface in a thread that applies one step after another.
- `wilab/api/routes/qos_profile.py`: `GET /api/v2/qos/profiles`, and `POST`,
  `GET` and `DELETE /api/v2/reservations/{reservation_id}/qos/profile`.
  Inline parameters become a one-step `once-hold-last` profile.
- The stop of the access point (and so every watchdog AP restart) stops the
  profile and removes the `tc` rules. The frontend has no QoS controls.

## Already Done in 4.0

- **Catalogue rewritten** (`wilab/data/qos-profiles/default.json`, same ids):
  every profile that imitates a real network limits the bandwidth; latency and
  loss are moderate and per direction (`satellite_link` 300 ms each way, about
  600 ms of RTT); outages are `"advanced": {"packet_loss_percent": 100}`; no
  jitter (point 3) and no corruption; `4g_train_tunnel`, `4g_to_3g_fallback`
  and `progressive_degradation` are `once-hold-last`, so they no longer end on
  the unshaped Wi-Fi.
- **Bug fixed:** a step or inline request with only `advanced` (no speed, no
  quality) was torn down right after being applied, because
  `_InterfaceQosState.active` ignored `advanced`. The outage steps depend on it.
- `docs/qos.md`: catalogue table and a note that values are per direction.
- 2026-11-28: `GET /api/v2/qos/profiles` needs the Bearer token, like every other operation.
  The OpenAPI texts of the QoS operations list `1010`, `1011`, `1007` and `1012` with examples,
  and an unknown `profile_id` as `422` (point 23, except `200` instead of `201`).
- 2026-11-28: `docs/qos.md` rewritten in ASD-STE100. It now lists `409 / 1012` (point 32), the
  units and limits of the fields (point 35), that jitter needs a delay (point 7), and the limits
  of 4.0: success before the first step, a silent end after a failed step, a profile lost at a
  watchdog restart.

The catalogue is still limited by the engine; the tasks under "Catalogue v2"
below lift those limits.

## Problems Found

### Wrong or misleading numbers

1. **The delay counts twice in the round trip.** The same netem settings go on
   the download (AP interface) and on the upload (IFB). `delay_ms: 600` gives
   about 1200 ms of RTT. The quality table in `docs/qos.md` still lists one
   direction only: quality 50 is 500 ms of RTT, not 250 ms. (The catalogue now
   uses one-way values and `docs/qos.md` says so.)
2. **Loss also counts twice.** 30% loss in each direction loses about 51% of the
   request and answer pairs (1 − 0.7²). A ping test reads "50% loss" at quality 0.
3. **Jitter reorders packets.** netem with jitter and no `rate` sends packets in
   the order of their random delay, so TCP sees heavy reordering and its
   throughput collapses far more than on a real mobile link, where jitter does
   not reorder. Every catalogue profile using `quality` has jitter.
4. **Random loss, not bursts.** The loss is independent per packet. Radio loss
   comes in bursts (fading, handovers); netem supports this with
   `loss gemodel` (Gilbert-Elliott) or `loss state`.
5. **Quality 0 is not "no signal".** It is 30% loss and 1 s of delay. (The
   catalogue no longer uses quality; its tunnels and drops are 100% loss.)
   The quality curve is also too steep: quality 50 is already 7.5% loss per
   direction, a network TCP can hardly use, while on a real mobile link
   retransmissions keep the IP loss under about 1% and the bandwidth drops
   instead.
   - **Steps last whole seconds.** `duration_sec` is an integer of at least 1, so
     a cell handover (30–60 ms of interruption) can only be a 1 s outage.
   - **One value for both directions.** `advanced` applies the same delay and
     loss to download and upload; on 4G the upload usually has more of both.
6. **netem queue limit.** netem keeps 1000 packets by default. With high delay
   and high rate (1 s at 100 Mbit/s is about 8300 packets) it drops packets that
   no setting asked to drop.
7. **Jitter without delay is ignored without a message.** `_build_netem_args`
   uses jitter and `delay_distribution` only when `delay_ms > 0`; the request
   answers `200` and the response does not show it.

### Scope of the impairment

8. **Everything on the interface is impaired**, including the services of the
   AP itself: DHCP, DNS, the captive portal page. At quality 0 a phone can fail
   to get an address and look "disconnected" instead of "slow", which is a
   different test. Traffic from client to client is impaired too.
9. **EAPOL (the WPA handshake) is probably not impaired** (hostapd sends it over
   nl80211 on recent kernels), but nobody checked. To verify on the real radio,
   because a reconnection during a bad step depends on it.
10. **One profile for the whole network.** Per-client shaping is a separate
    proposal ([Per-client rate limit](../../clients/rate-limit.md)) and must share
    the same `tc` tree.

### API

11. **Path out of line with v2.** Everything else of a running network is under
    `/api/v2/access-point/{reservation_id}`; QoS is still under
    `/reservations/{reservation_id}/qos/profile`.
12. **Two names for the same field.** The inline body uses
    `download_speed_kbit`/`upload_speed_kbit`, the profile steps use
    `dl_speed_kbit`/`ul_speed_kbit`.
13. **`download_quality` and `upload_quality` must be equal**, so two fields
    describe one value. Either one field (`quality`) or two that really work
    on their own (an uplink worse than the downlink is a common real case).
14. **`steps` is a number in the state and a list in the catalogue.**
15. **No way to switch profile in one call.** `POST` with a running profile is
    `409 / 1010`; the client must `DELETE` first, which leaves a moment with no
    impairment.
16. **The state does not say what is applied.** `NetemParams` exists ("returned
    in QoS status responses") but no response uses it. The client cannot see
    the rate, loss and delay of the current step.
17. **`DELETE` answers `{"detail": "Profile '...' deactivated correctly."}`**:
    `detail` is the error field everywhere else, and the message is the only
    content. A failed stop is a `500` with a plain string.
18. **The inactive state is a list of nulls.** The other v2 answers leave unset
    fields out.
19. **A finished `once` profile looks like no profile.** `active: false` with
    no trace of what ran, when it ended or whether the thread failed (an
    exception is only logged, and the shaping is removed without a word).
20. **Inline profiles show nonsense.** The id is `a1b2c3d4:generated_static`,
    `source_file` is `"generated"`, the step has `duration_sec: 1` and
    `elapsed_sec` grows past it.
21. **`source_file` is an internal detail** exposed in the catalogue and the state.
22. **The catalogue has no single-profile `GET`**, and the client cannot send
    its own profile (steps) in the request: custom profiles need a file on the
    server and a service restart.
23. **OpenAPI descriptions are wrong:** `404 "Reservation or profile not found"`
    (an unknown profile is `422`), `404 "no active profile"` on `DELETE` (it is
    `409 / 1011`). `POST` answers `200`, not `201`.
24. **Speed from 1 kbit/s.** HTB with a minimum burst of 15000 bytes does not
    shape 1 kbit/s in any useful way; a lower limit around 64 kbit/s is honest.

### Engine

25. **The profile thread runs `tc` without the antenna lock.** An Internet
    toggle or a stop can run at the same moment as a step change. The stop
    joins the thread first, which helps, but the other calls do not.
26. **The partial-update logic of `QosManager.apply_qos`** (`_SENTINEL`,
    separate download and upload qualities in the state) is not used: every
    step sets all fields. It is complexity without a caller.
27. **Two validations of the catalogue.** `profile.schema.json` and the Pydantic
    models say the same thing in two places and can drift. The schema can be
    generated from the model (`QosProfile.model_json_schema()`).
28. **Custom profiles live in the package directory**
    (`wilab/data/qos-profiles/`), which an update or reinstall replaces.
29. **A watchdog AP restart removes the profile** and the client must notice it
    from `restarts.ap` and apply it again. Wi-Lab knows what was running and can
    apply it again itself.
30. **`_ensure_ifb` adds the redirect filter again** when the `ingress` qdisc is
    already there, which can leave duplicate filters after an error.

### Documentation (`docs/qos.md`)

31. The delay and loss tables do not say that they apply to each direction
    (points 1 and 2), nor which direction is "download" (towards the client).
32. The error table still says "Network not active" for `1007` (now
    `access_point_not_active`) and does not list `409 / 1012 stop_incomplete`,
    which the endpoints answer.
33. "QoS is cleared automatically when the network is stopped" and "Profiles do
    not survive a network restart" say the same thing; a watchdog AP restart,
    the case a tester does not trigger, is missing.
34. The quality formula is not written; only six sample rows are.
35. The units are not stated (`kbit` = 1000 bit/s), nor the limits of the
    fields (`delay_ms` up to 5000, `corruption_percent` up to 5).
36. "Custom profile files" asks to write in the package directory (point 28).

## Current Defects (4.0)

These defects are in the 4.0 code (IDs NET-12, NET-13, RACE-3, WD-8, FS-15).

Release plan ([../../4.x/4.x-roadmap.md](../../4.x/4.x-roadmap.md) and [../5.x-roadmap.md](../5.x-roadmap.md)):

- **QoS ready for release** ([qos-release.md](qos-release.md)) makes the QoS of today releasable
  and usable as it is: it corrects these defects and probably revises the QoS routes. It is not
  QoS v2. It was 4.9.0; since 2026-12-18 it is in the series 5: no change of QoS in the series 4.
- **5.x.0** is the full refactor of QoS (this proposal).

The last column of the table is the guarantee that the code must give after the correction,
in "QoS ready for release" and in the refactor.

| ID | Severity | Defect | Guarantee after the correction |
|---|---|---|---|
| [WD-8](#wd-8) | Medium | A watchdog AP restart removes the profile (same as point 29). | The running profile, also an inline one, is applied again after a restore. |
| [FS-15](#fs-15) | Medium | A start answers `200 active: true` before the first step is applied (part of point 19). | A start answers success only after the first step is applied. |
| [NET-13](#net-13) | Low | The stop of a profile can make the stop of the access point fail. | The stop of the access point never depends on the QoS thread. |
| [NET-12](#net-12) | Low | A race at the end of a `once` profile can remove the rules of the next profile. | The end of a profile and the start of a new one cannot interleave. |
| [RACE-3](#race-3) | Low | The state of `QosManager` has no lock (same cause as point 25). | All `tc` changes on one interface are serialized. |
| — | Low | netem has no `limit` (point 6). | The netem queue is sized from the delay and the rate. |
| — | Low | `jitter_ms` with `delay_ms: 0` is ignored (point 7). | The API refuses it (`422`). |

Machine tests that are planned for these defects:

- Access point with a running profile, then `kill -9` of hostapd: `restoring_ap`, then the
  access point runs with the profile active again (WD-8).
- `kill -9` of the service with access points and QoS active: after the restart, no `tc` rule,
  IFB device or file of Wi-Lab stays (part of H-06).

<a id="wd-8"></a>
### WD-8 - A restored access point loses its QoS profile

**Files:** `wilab/wifi/watchdog.py` (`_restore_ap`), `wilab/wifi/manager.py` (`_stop_network`)

**Problem.** A restore is a stop and a start. The stop clears QoS; the start does not apply it
again. A client that runs a "4G urban" profile for a long test gets a perfect link after a
restore, and the profile state says "not active". The loss of the captive portal sign-ins is
documented; the loss of QoS is documented only in `docs/qos.md`.

**How to reproduce.** Unit test: an access point with a running profile, simulate the death of
hostapd, let the watchdog restore it. `qos_profile_manager.is_active(interface)` is `False`.

**Note for the correction.** Keep the full `QosProfile` object of the running profile, not only its
ID: the inline profiles (`<id>:generated_static`) are not in the catalogue. Document whether
the profile starts again from its first step.

<a id="fs-15"></a>
### FS-15 - The start answers `200 active: true` before it applies anything

**Files:** `wilab/network/qos_profile.py`, `wilab/api/routes/qos_profile.py`

**Problem.** `start_profile` only starts the thread. If the first `tc` command fails (module
`sch_netem` or `ifb` missing, interface gone, timeout), the thread logs an `ERROR`, sets
`active = False` and clears the rules. The client already has the `200` and sees the failure only
with a later `GET`. For an inline profile, the first step is the full profile. A failed later
step also ends the profile and removes the shaping, with no message to the client.

**Note for the correction.** Apply step 0 synchronously in the request, and answer an error if it
fails. Report a failed later step in the state (point 19).

<a id="net-13"></a>
### NET-13 - The stop of the profile can make the stop of the access point fail

**Files:** `wilab/network/qos_profile.py` (`stop_profile`), `wilab/wifi/manager.py` (`_stop_network`)

**Problem.** `stop_profile` waits 5 s for the thread. A thread that is in a slow `tc` command
(a step runs several commands) makes it raise `RuntimeError`, and `_stop_network` reports a failed
stop. The next attempt succeeds, but through the `503 / 1012` path.

**How to reproduce.** Unit test: a fake `execute_tc` that sleeps 6 s; start a profile, then call
`stop_network` at once.

**Note for the correction.** `clear_qos` removes the rules in all cases: the stop of the access point
must not wait for the thread. The thread must check its stop event after each step, so that it
never applies a step after the cleanup.

<a id="net-12"></a>
### NET-12 - Race at the end of a `once` profile

**Files:** `wilab/network/qos_profile.py` (`_run_profile`, the `finally` block)

**Problem.** When a `once` profile ends, the thread first sets itself not active, and **then**
clears the rules. A new profile that starts in that window is accepted (the old one is not
active) and the old thread can remove its rules: the state says "profile active" and `tc` is
empty.

**How to reproduce.** Unit test: a fake `clear_qos` that waits on an `Event`; let a `once` profile
end, start another one while `clear_qos` waits, then release it.

**Note for the correction.** Clear first, then set not active, under the same lock that the start
takes.

<a id="race-3"></a>
### RACE-3 - The state of `QosManager` has no lock

**Files:** `wilab/network/qos.py`

**Problem.** The profile thread and the stop path both write `_state`. `stop_profile` waits for
the thread before the cleanup, which covers the usual case; NET-12 and NET-13 are the two gaps.
The profile thread also runs `tc` without the antenna lock (point 25).

**Note for the correction.** One lock for each interface, taken by every operation that changes the
`tc` rules of that interface.

## Implementation Tasks

### API

- [ ] Move the endpoints to `/api/v2/access-point/{reservation_id}/qos`
- [ ] `PUT .../qos` starts or replaces what runs, in one call and without a gap (point 15); `GET` reads; `DELETE` stops
- [ ] One body: `profile_id`, **or** `profile` (a whole profile sent by the client), **or** `static` (one step held until stopped)
- [ ] One step format everywhere: `download_kbit`, `upload_kbit`, `quality`, `impairment`; the same names in the catalogue, the inline step and the state
- [ ] `quality` and `impairment` can be given for each direction (`download`, `upload`) or once for both
- [ ] The state shows the applied values of the current step (`applied.download`, `applied.upload`), with the RTT that results
- [ ] The state keeps the last run: `state: running | finished | failed | stopped`, `ended_at`, `error`
- [ ] Unset fields left out of the answer, as in the other v2 answers
- [ ] `DELETE` answers the final state (`state: stopped`), not a message in `detail`
- [ ] `GET /api/v2/qos/profiles/{profile_id}`; `source_file` removed
- [ ] Optional `apply_again_after_restart` (default true): after a watchdog AP restart the profile starts again from step 0, and `restarts.ap` still counts it
- [ ] Error codes: `409 / 1010` and `409 / 1011` are no longer needed with `PUT` and the idempotent `DELETE`; `404` only for the reservation, `422` for an unknown profile

### Engine

- [ ] Delay and loss mean **one direction** everywhere: the state shows `rtt_added_ms`, the quality table in the documentation shows the RTT (the catalogue is already corrected)
- [ ] No reordering: netem with `rate` or a `pfifo` child, so jitter does not reorder (check on the kernel in use)
- [ ] `loss_model: random | bursty` (Gilbert-Elliott via `loss gemodel`), `duplicate_percent`, `reorder_percent` as explicit options
- [ ] A step `outage: true` (100% loss) for tunnels and drops; `4g_train_tunnel` and `4g_rural` use it
- [ ] netem `limit` computed from rate and delay
- [ ] `jitter_ms` without `delay_ms` refused with `422`
- [ ] `scope: all | internet` (default `internet`): with `internet`, `tc` filters leave DHCP, DNS and traffic to the AP address unimpaired
- [ ] Step changes under the antenna lock, like every other operation
- [ ] `QosManager` simplified: one `apply(step)` that builds the whole tree, no partial updates
- [ ] One validation: `profile.schema.json` generated from the Pydantic model (or removed)
- [ ] Custom profiles in a configurable directory (`qos_profiles_dir` in `config.yaml`, default `/etc/wilab/qos-profiles`), loaded at startup
- [ ] `_ensure_ifb` checks for the filter before adding it
- [ ] The same `tc` tree hosts per-client classes ([rate limit](../../clients/rate-limit.md)): the shared class `1:10` becomes the default class, and client classes are added beside it

### Catalogue v2

- [ ] Step durations in milliseconds (`duration_ms`, with `duration_sec` still accepted in files): handovers become 50 ms outages in `4g_highway`
- [ ] Jitter back in the profiles (5–20 ms on 4G, more on satellite) once netem no longer reorders
- [ ] Bursty loss (`loss_model: bursty`) in the mobile profiles instead of random loss
- [ ] Separate download and upload values where real networks differ (4G upload: more delay and loss)
- [ ] Softer `quality` curve: loss up to about 2–3% at quality 10, bandwidth reduced with the quality, quality 0 an outage; the table in `docs/qos.md` updated
- [ ] Optional random variation of each step (`variation_percent`) so that loops do not repeat exactly
- [ ] Check every profile with iperf3 and ping through the AP against reference measurements of real 4G, 3G and satellite links; adjust the numbers
- [ ] New profiles: 5G (urban, mmWave drops), 3G only, EDGE, hotel Wi-Fi with captive-portal-like congestion, DSL, bufferbloat (deep queue under load)
- [ ] During an outage DHCP and DNS of the AP are cut too; with `scope: internet` only the Internet traffic is

### Frontend

- [ ] On the antenna card with a running access point: profile picker from the catalogue, static form (download, upload, quality), stop button
- [ ] Current step and applied values, refreshed with the card
- [ ] Load a JSON file of profiles from the user's computer, in the same format as the catalogue files (an array of profiles, as `default.json`):
  - [ ] Read in the browser, no upload to the server: the profiles join the picker for the session, marked "from file"
  - [ ] Checked in the browser against the step rules (the JSON schema generated from the model, served by the API), with the error and the profile id shown for each invalid profile
  - [ ] The chosen profile is sent whole in the `profile` field of `PUT .../qos`, so the server needs no file and no restart
  - [ ] The file name and the profiles loaded are kept in the browser storage, so a reload keeps them
  - [ ] Export: download the running profile, or a catalogue one, as a JSON file to edit and load again

### Documentation

- [ ] `docs/qos.md` rewritten for v2: directions, one-way values, the RTT, units and limits, the formula, the error table with `1007` and `1012`, the restart behaviour, the custom profile directory
- [ ] Migration chapter in the CHANGELOG for the moved and renamed fields

## API Proposal

### `GET /api/v2/qos/profiles`

List the catalogue. No authentication.

Request: no body.

Response `200`:

```json
[
  {
    "id": "satellite_link",
    "description": "Geostationary satellite: high latency, stable bandwidth.",
    "mode": "loop",
    "steps": [
      {
        "duration_sec": 60,
        "download_kbit": 15000,
        "upload_kbit": 3000,
        "impairment": {
          "delay_ms": 300,
          "jitter_ms": 15,
          "loss_percent": 0.5,
          "loss_model": "random"
        }
      }
    ]
  }
]
```

### `GET /api/v2/qos/profiles/{profile_id}`

One profile of the catalogue, in the same format as an item of the list.

Errors: `404 not_found` for an unknown id.

### `GET /api/v2/qos/profile-schema`

The JSON schema of a profile file (an array of profiles), generated from the
Pydantic model. The frontend uses it to check a file the user loads before
sending a profile. No authentication.

Request: no body.

Response `200`: a JSON schema (draft 2020-12), the same rules as the server.

### `PUT /api/v2/access-point/{reservation_id}/qos`

Start a profile, or replace the one that runs, in one call. Exactly one of
`profile_id`, `profile`, `static`.

Request (from the catalogue):

```json
{
  "profile_id": "4g_urban_moving",
  "scope": "internet",
  "apply_again_after_restart": true
}
```

Request (a profile sent by the client):

```json
{
  "profile": {
    "mode": "once",
    "steps": [
      { "duration_sec": 20, "quality": 85 },
      { "duration_sec": 10, "outage": true },
      { "duration_sec": 20, "quality": { "download": 80, "upload": 60 } }
    ]
  }
}
```

Request (static, held until stopped):

```json
{
  "static": {
    "download_kbit": 8000,
    "upload_kbit": 3000,
    "impairment": { "delay_ms": 40, "jitter_ms": 10, "loss_percent": 1, "loss_model": "bursty" }
  }
}
```

Response `200`:

```json
{
  "interface": "wlx00c0caabcdef",
  "state": "running",
  "profile_id": "4g_urban_moving",
  "mode": "loop",
  "scope": "internet",
  "apply_again_after_restart": true,
  "started_at": "2026-11-28T10:15:00Z",
  "step": { "index": 0, "count": 7, "elapsed_sec": 0, "duration_sec": 15 },
  "applied": {
    "download": { "rate_kbit": null, "delay_ms": 22, "jitter_ms": 7, "loss_percent": 0.7 },
    "upload": { "rate_kbit": null, "delay_ms": 22, "jitter_ms": 7, "loss_percent": 0.7 },
    "rtt_added_ms": 44
  }
}
```

For a client profile `profile_id` is absent; for `static` the answer has
`"mode": "static"` and no `step`.

Errors: `409 / 1007 access_point_not_active`; `409 / 1012 stop_incomplete`;
`503 / 1006 device_busy` with `Retry-After`; `422 validation_error` with the
field path (`profile_id: not in the catalogue`, `static.impairment.jitter_ms:
needs delay_ms`, `body: exactly one of profile_id, profile, static`).

### `GET /api/v2/access-point/{reservation_id}/qos`

The state, in the format of the `PUT` answer. With nothing ever started:

```json
{
  "interface": "wlx00c0caabcdef",
  "state": "none"
}
```

After a `once` profile ended, or a failure:

```json
{
  "interface": "wlx00c0caabcdef",
  "state": "failed",
  "profile_id": "4g_train_tunnel",
  "started_at": "2026-11-28T10:15:00Z",
  "ended_at": "2026-11-28T10:16:02Z",
  "error": "tc: RTNETLINK answers: No such device"
}
```

Errors: `409 / 1007`, `409 / 1012`, `503 / 1006`.

### `DELETE /api/v2/access-point/{reservation_id}/qos`

Stop and remove every rule. Idempotent: with nothing running it answers the
same `200`.

Request: no body.

Response `200`:

```json
{
  "interface": "wlx00c0caabcdef",
  "state": "stopped",
  "profile_id": "4g_urban_moving",
  "ended_at": "2026-11-28T10:20:00Z"
}
```

Errors: `409 / 1007`, `409 / 1012`, `503 / 1006`.

## Testing

- [ ] Unit tests: the `tc` commands of each step, the one-way values, the `limit`, the `scope` filters, the state transitions (`running`, `finished`, `failed`, `stopped`), `PUT` replacing without a gap
- [ ] Real radio: ping and iperf3 through the AP, check that the measured RTT and loss match the profile (one direction each), that jitter does not reorder (`iperf3 -u` out-of-order count), that DHCP works at quality 0 with `scope: internet`
- [ ] Real radio: a phone reconnects during a bad step (EAPOL not impaired)
- [ ] E2E: watchdog AP restart with `apply_again_after_restart` true, the profile runs again

## Benefits

- **Correct numbers:** a profile that says 600 ms of RTT gives 600 ms
- **Realistic links:** bursty loss, outages, no artificial reordering
- **Simpler client code:** one `PUT`, a state that says what happens and what happened
- **Custom scenarios** without files on the server or a restart

## Breaking Changes

- QoS endpoints move from `/reservations/{reservation_id}/qos/profile` to `/access-point/{reservation_id}/qos`; `POST` becomes `PUT`
- Fields renamed: `dl_speed_kbit` / `download_speed_kbit` → `download_kbit`, `advanced` → `impairment`, `packet_loss_percent` → `loss_percent`, `download_quality` / `upload_quality` → `quality`
- State: `active` → `state`, `current_step` + `steps` → `step`, `total_elapsed_sec` → `started_at`, `source_file` removed
- Delay and loss values of the catalogue profiles change meaning (one direction)
- Error codes `1010` and `1011` no longer answered

## Success Criteria

- ✅ Measured RTT and loss match the profile within 10%
- ✅ Switching profile never leaves a moment without impairment
- ✅ A tester sees from `GET` what is applied now and how the last run ended
- ✅ DHCP and DNS keep working at the worst quality with `scope: internet`
- ✅ The frontend starts and stops a profile
- ✅ A JSON file of profiles loaded in the frontend runs on the access point without touching the server's files
