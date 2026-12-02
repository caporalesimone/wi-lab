# QoS profiles

> **WARNING: QoS is experimental.** All of QoS will change in a future version: its API and its
> behavior. It is not tested. Do not use it in a stable test setup, and do not write API client
> logic that depends on it.

QoS simulates the conditions of a real network on the access point of one reservation. You can
start a **profile** from the catalogue, or you can send **inline QoS parameters** that stay
constant.

> **Prerequisite:** an access point must run on the reservation before you start a QoS profile.

---

## How it works

- A **profile** is a sequence of steps. Each step has a duration and network parameters: speed
  limits, a link quality, or advanced netem settings.
- The server applies the steps in sequence. The **playback mode** of the profile tells it what to
  do after the last step.
- **Static QoS** (inline parameters) is also a profile. The server makes a profile with one step
  and the mode `once-hold-last`.

---

## Operations

Each operation needs the header `Authorization: Bearer <auth_token>`, the catalogue included.
The full reference is in Swagger UI (`/docs`).

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v2/qos/profiles` | Read the catalogue (all profiles, with their steps). No reservation is necessary. |
| `POST` | `/api/v2/reservations/{reservation_id}/qos/profile` | Start a profile |
| `GET` | `/api/v2/reservations/{reservation_id}/qos/profile` | Read the state of the profile |
| `DELETE` | `/api/v2/reservations/{reservation_id}/qos/profile` | Stop the profile and remove the QoS |

---

## Limits that you must know

- **One profile at a time.** A reservation can have a maximum of one active profile. Stop it
  before you start a different one.
- **A start answers `200` before the server applies the first step.** The answer shows
  `active: true`. If the first `tc` command fails, the profile stops and the server removes the
  QoS. No error goes to the API client. Only a later `GET` shows the failure, as `active: false`.
  The same occurs if a later step fails.
- **A profile does not continue after a restart of the access point.** When an access point
  stops, the server stops the profile and removes the QoS. Thus the profile is lost when the API
  client stops the access point, and also when the watchdog restarts the access point.
  The watchdog does not start the profile again. Read the state with `GET` and start the profile
  again if `active` is `false`.
- **The QoS applies to the full access point**, not to one client. All the clients of the access
  point get the same simulated conditions.
- **The step timing is approximate.** The change to the next step can be some tens of
  milliseconds late.

---

## Profile catalogue

Wi-Lab has 10 built-in profiles. Each profile that simulates a real network limits the
bandwidth. The latency and the loss are moderate, as on a real mobile link, where the
retransmissions hide most of the radio loss.

| Profile ID | Mode | Steps | Scenario |
|---|---|---|---|
| `4g_urban_stationary` | loop | 4 | Urban 4G, stationary: 20–35 Mbit/s down, 30–50 ms added RTT, short dips |
| `4g_urban_moving` | loop | 7 | On foot in a city: bandwidth drops between buildings |
| `4g_highway` | loop | 7 | Vehicle at highway speed: variable bandwidth, handovers as 1 s outages |
| `4g_train_tunnel` | once-hold-last | 7 | Train in a tunnel: 30 s without connectivity, then 4G until stopped |
| `4g_rural` | loop | 6 | Weak rural 4G: 0.5–5 Mbit/s, 80–200 ms added RTT, a short drop |
| `4g_congested_stadium` | loop | 6 | Crowded cell: little bandwidth per user, high latency |
| `4g_to_3g_fallback` | once-hold-last | 6 | 4G lost, 3 s outage, 30 s on 3G, then 4G until stopped |
| `wifi_interference` | loop | 6 | Periodic interference: bandwidth cut, latency up, low loss |
| `satellite_link` | loop | 2 | Geostationary satellite: about 600 ms added RTT, periodic rain fade |
| `progressive_degradation` | once-hold-last | 8 | Stress test: worse every 15 s, down to no connectivity, held |

**The values are for each direction.**

- `delay_ms` and `packet_loss_percent` apply to the download (to the clients) and again to the
  upload. Thus the added RTT is two times `delay_ms`. `satellite_link` uses 300 ms for
  approximately 600 ms of RTT.
- An outage is a step with `"advanced": {"packet_loss_percent": 100}`.
- The duration of a step is a full number of seconds. A real handover (tens of milliseconds) is
  thus simulated as an outage of 1 s.
- The built-in profiles use no jitter. netem changes the order of the packets when a jitter is
  set, and this has a larger effect on TCP than a real link has.

### Read the catalogue

```bash
curl "$BASE/qos/profiles" \
  -H "Authorization: Bearer $TOKEN"
```

Each profile in the answer has a `source_file` field. It gives the JSON file that contains the
profile (for example, `"default.json"`).

### Custom profile files

To add your own profiles, put `.json` files in `wilab/data/qos-profiles/`. The server reads the
profiles only when the service starts. The sequence is:

1. The server reads `default.json` first. Wi-Lab supplies this file: do not change it.
2. The server reads all the other `*.json` files in alphabetical order.
3. The server does not read `profile.schema.json` as a profile file.
4. A file that is not valid JSON, or that is not an array with a minimum of one profile, is
   skipped with a warning in the log.
5. The server examines each profile of a file against `profile.schema.json`. It skips only the
   profile that is not valid, with a warning in the log. The valid profiles of the same file stay
   in the catalogue.
6. If the `id` of a profile is already in the catalogue, the server discards the second profile
   and writes a warning in the log.

Make a JSON file (for example, `custom.json`) with the same structure as `default.json`: a JSON
array of profiles. Each profile must have `id`, `description`, `mode` and `steps`.

```json
[
  {
    "id": "my_scenario",
    "description": "Description of the scenario.",
    "mode": "loop",
    "steps": [
      { "duration_sec": 10, "quality": 80, "dl_speed_kbit": 5000 },
      { "duration_sec": 5, "quality": 30, "dl_speed_kbit": 1000 }
    ]
  }
]
```

The custom profiles are in the catalogue. Use them as you use the built-in profiles.

---

## Playback modes

| Mode | Behaviour |
|------|-----------|
| `loop` | Continuous: after the last step, the profile starts again from step 0 |
| `bounce` | Forward, then backward: the direction changes at the first and the last step (these steps are not done two times) |
| `once` | One pass: the server removes the QoS after the last step, and the profile becomes not active |
| `once-hold-last` | One pass: the last step stays applied until you stop the profile |

---

## Step parameters

Each step of a profile has these fields:

| Field | Required | Description |
|---|---|---|
| `duration_sec` | Yes | Duration in seconds (integer, minimum 1) |
| `quality` | No | Link quality 0–100 (the same for download and upload) |
| `dl_speed_kbit` | No | Download speed limit in kbit/s (1–1000000) |
| `ul_speed_kbit` | No | Upload speed limit in kbit/s (1–1000000) |
| `advanced` | No | Advanced netem parameters (not together with `quality`) |

**Constraints:**

- A step cannot have `quality` and `advanced` together.
- A step must have a minimum of one of `quality`, `advanced`, `dl_speed_kbit`, `ul_speed_kbit`.
- Each step is **independent**. A parameter that a step does not set goes back to its baseline.
  It does not keep the value of the step before.

### Quality score

The server changes the quality score (0–100) into these impairments. The values are for each
direction, thus the added RTT is two times the delay.

| Quality | Packet loss | Delay | Jitter | Corruption | Effect |
|---------|-------------|-------|--------|------------|-----------|
| 100 | 0% | 0 ms | 0 ms | 0% | Perfect |
| 90 | 0.3% | 10 ms | 3 ms | ~0% | Almost perfect |
| 75 | 1.9% | 62 ms | 19 ms | 0.016% | Small degradation |
| 50 | 7.5% | 250 ms | 75 ms | 0.125% | Clear degradation |
| 25 | 16.9% | 562 ms | 169 ms | 0.42% | Poor |
| 0 | 30% | 1000 ms | 300 ms | 1% | Almost not usable |

A quality score always uses the `normal` delay distribution.

### Advanced parameters

Use `advanced` to set each impairment directly:

| Field | Type | Range | Default |
|-------|------|-------|---------|
| `packet_loss_percent` | float | 0–100 | 0 |
| `delay_ms` | int | 0–5000 | 0 |
| `jitter_ms` | int | 0–1000 | 0 |
| `corruption_percent` | float | 0–5 | 0 |
| `delay_distribution` | string | `normal`, `pareto`, `paretonormal` | `normal` |

Two parameters depend on other parameters:

- **`jitter_ms` has no effect when `delay_ms` is 0.** The server ignores it and gives no error.
- **`delay_distribution` has no effect when `jitter_ms` is 0** (or when `delay_ms` is 0). The
  server ignores it and gives no error.

---

## Examples

All the examples use these variables:

```
BASE=http://localhost:8080/api/v2
TOKEN=<your_auth_token>
RES=<reservation_id>
```

### 1. Start a profile from the catalogue

```bash
curl -X POST "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"profile_id": "4g_urban_moving", "download_speed_kbit": null, "upload_speed_kbit": null,
       "download_quality": null, "upload_quality": null, "advanced": null}'
```

Answer (`200`):

```json
{
  "interface": "wlan0",
  "active": true,
  "profile_id": "4g_urban_moving",
  "description": "Device on foot in a city on 4G: bandwidth drops between buildings and at crossings, latency rises, loss stays low. Delay and loss are per direction.",
  "source_file": "default.json",
  "mode": "loop",
  "steps": 7,
  "current_step": {
    "index": 0,
    "elapsed_sec": 0,
    "duration_sec": 15
  },
  "total_elapsed_sec": 0
}
```

This answer comes before the server applies the first step. To make sure that the profile runs,
read its state (example 4).

### 2. Apply static QoS (inline parameters)

```bash
curl -X POST "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "profile_id": null,
    "download_speed_kbit": 8000,
    "upload_speed_kbit": 3000,
    "download_quality": 80,
    "upload_quality": null,
    "advanced": null
  }'
```

The server makes a `once-hold-last` profile with one step. The configuration stays applied until
you stop the profile. In the state, its `profile_id` ends with `:generated_static` and its
`source_file` is `"generated"`.

One quality applies to the two directions:

- You can send `download_quality` alone, `upload_quality` alone, or the two with the same value.
- If the two values are different, the answer is `422`.
- If you send a quality together with `advanced`, the answer is `422`.

### 3. Apply inline QoS with advanced parameters

```bash
curl -X POST "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "profile_id": null,
    "download_speed_kbit": 15000,
    "upload_speed_kbit": 3000,
    "download_quality": null,
    "upload_quality": null,
    "advanced": {
      "packet_loss_percent": 0.5,
      "delay_ms": 600,
      "jitter_ms": 30,
      "corruption_percent": 0,
      "delay_distribution": "normal"
    }
  }'
```

The `advanced` parameters apply to the two directions.

### 4. Read the state of the profile

```bash
curl "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN"
```

Answer when a profile is active:

```json
{
  "interface": "wlan0",
  "active": true,
  "profile_id": "4g_highway",
  "description": "Device in a vehicle at highway speed on 4G: variable bandwidth and cell handovers. A handover is a 1 s outage here (real ones last tens of ms; steps are whole seconds). Delay and loss are per direction.",
  "source_file": "default.json",
  "mode": "loop",
  "steps": 7,
  "current_step": {
    "index": 2,
    "elapsed_sec": 5,
    "duration_sec": 8
  },
  "total_elapsed_sec": 14
}
```

Answer when no profile is active:

```json
{
  "interface": "wlan0",
  "active": false,
  "profile_id": null,
  "description": null,
  "source_file": null,
  "mode": null,
  "steps": null,
  "current_step": null,
  "total_elapsed_sec": null
}
```

`active: false` has three possible causes: no profile was started, a `once` profile is complete,
or a step failed.

### 5. Stop the active profile

```bash
curl -X DELETE "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN"
```

Answer:

```json
{
  "detail": "Profile '4g_urban_moving' deactivated correctly."
}
```

If no profile is active, the answer is `409` with `detail.code: 1011`
(`qos_profile_not_active`).

### 6. Change the profile

Stop the current profile before you start a new one:

```bash
# Stop current
curl -X DELETE "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN"

# Start new
curl -X POST "$BASE/reservations/$RES/qos/profile" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"profile_id": "satellite_link", "download_speed_kbit": null, "upload_speed_kbit": null,
       "download_quality": null, "upload_quality": null, "advanced": null}'
```

---

## Error answers

Each error body is `{"detail": {"code": ..., "reason": "...", "message": "..."}}`. Use the
status and `detail.code` for the control flow, not the message. The meaning of each code and what
to do are in [Error codes](error-codes.md).

| Status / `detail.code` | Operation | Cause | Example of `detail.message` |
|--------|-------|-------|----------------|
| 401 / 401 | all | The token is missing or wrong | `"Invalid token"` |
| 404 / 404 | start, read, stop | The reservation ID is not valid. `detail.reason` gives the cause (`reservation_released`, `reservation_expired`, `reservation_invalidated`, `reservation_not_found`) | `"Reservation released (by its owner or by release-all)"` |
| 409 / 1007 | start, read, stop | No access point runs on the reservation | `"No access point is active on wlan0"` |
| 409 / 1010 | start | A profile is already active | `"A profile is already active on this interface. Stop it first."` |
| 409 / 1011 | stop | No profile is active | `"No active profile on this interface"` |
| 409 / 1012 | start, read, stop | The stop of the access point did not complete. Repeat `DELETE /access-point/{reservation_id}` first | `"The stop of the access point on wlan0 did not complete: repeat DELETE /access-point/{reservation_id} first"` |
| 422 / 422 | start | The `profile_id` is not in the catalogue | `"profile_id: profile 'xyz' not found in catalogue"` |
| 422 / 422 | start | The body has `profile_id` and inline parameters together | `"Cannot specify both 'profile_id' and inline QoS parameters"` |
| 422 / 422 | start | The body is empty | `"Must specify either 'profile_id' or at least one QoS parameter"` |
| 503 / 1006 | start, read, stop | A different operation holds the antenna. Repeat the request after `Retry-After` (2 s) | `"Another operation on this antenna still runs; repeat after Retry-After"` |
