# API: The Mode of Internet Off, Refused or Silent (NET-OFF)

**Priority:** 4.3.0 (it changes operations that exist)  
**Status:** ACCEPTED BY THE USER (2026-12-18): the API accepts the mode of Internet off. The open
decisions are in the section "Decisions".  
**Estimated Effort:** ~1.5 days (code, tests, documents), and a test on the machine with a phone  

**Severity:** — (new function, request of the user) · **Files:**
[wilab/network/nat.py](../../../wilab/network/nat.py) (`block_internet`),
[wilab/api/routes/internet.py](../../../wilab/api/routes/internet.py),
[wilab/models.py](../../../wilab/models.py) (`InternetSettings`, `InternetInfo`),
[wilab/wifi/manager.py](../../../wilab/wifi/manager.py), [wilab/wifi/startup.py](../../../wilab/wifi/startup.py) (the restore)

## The case

The test teams use Internet off to see how an app operates when the Internet goes away. The two
most frequent real cases are a phone in hotspot mode that goes into a tunnel, and a weak signal.
In these cases the Wi-Fi stays connected, but the Internet does not answer: the packets go away
without an answer.

Internet off of today does not do this. It refuses the traffic:

| | Internet off of today (`REJECT`) | Phone in hotspot mode in a tunnel |
|---|---|---|
| Wi-Fi, DHCP | Stays connected. | Stays connected. |
| An open TCP connection | Gets a `tcp-reset` immediately. The app sees an error in a few milliseconds. | Gets no answer. TCP sends the packets again until a timeout of the app or of TCP: from seconds to minutes. |
| A new connection | Refused immediately (`tcp-reset`, or ICMP for UDP). | No answer: the connection waits until a timeout. |
| After the return of the Internet | The open connections are closed. The app must open new connections. | An open connection can continue, if its timeout did not occur. |

The refusal is a real case too (a firewall or a router without WAN that answers), and it is a good
test of the error message of an app. But it never runs the code of the app for the timeouts, the
repeats and the reconnection. In the apps for mobile devices, this code has many defects: a screen
that stops, a spinner without an end, a connection that does not come back.

The NET-14 test (2026-12-18, `docs/4.x/activities/net-14-firewall-client-test.md`) verified the
refusal with a phone: a speed test stopped immediately.

### Why the QoS of today is not sufficient

The QoS profiles (`4g_train_tunnel`, `"advanced": {"packet_loss_percent": 100}`) can already
simulate a tunnel. But:

- The `tc` rules apply to all the traffic of the antenna: also DHCP, the DNS of the gateway and the
  captive portal. A phone in a tunnel keeps its local network with the hotspot.
- The QoS is experimental, and the series 4 does not change it (decision of the user,
  2026-12-18). The gradual degradation is a part of QoS v2 in the series 5.

The silent mode of Internet off is the simple case: the Internet stops at one time, without an
answer, and the local network operates.

## The change

Internet off gets a mode:

| Mode | Rules in `FORWARD` | What the client sees |
|---|---|---|
| `reject` | The rules of today: `REJECT --reject-with tcp-reset` for TCP from the antenna, `REJECT` for the rest, `DROP` to the antenna. | The refusal. The behavior of today. |
| `drop` | `DROP` from the antenna and `DROP` to the antenna. | No answer. The open connections wait; after Internet on, they can continue. |

In both modes the rules go at the top of `FORWARD`, before the `ESTABLISHED` rules of Wi-Lab, with
the comment `wilab-block-<id>`. The cleanup at the start and the release do not change: they find
the rules by their comment.

### Contract (proposal)

1. `PUT /access-point/{reservation_id}/internet`: a new optional field `off_mode` in the body.
   - Values: `reject` (default) and `drop`.
   - With `enabled: true`, `off_mode` must be absent or `null`. Otherwise the answer is `422`.
   - Example: `{"enabled": false, "off_mode": "drop"}`.
   - A change from `reject` to `drop` (or the opposite) while Internet is off is permitted. The
     server replaces the rules. The same body on the same state is idempotent, as today.
2. The answer of `set_internet` and `internet` of `GET /access-point/{reservation_id}`: a new
   field `off_mode`: `reject` or `drop` when `enabled` is `false`, and `null` when `enabled` is
   `true`.
3. The create body: `internet.off_mode`, optional, default `reject`, with the same rules. Then an
   access point can start with the silent mode, without a second request.

A field with a default does not change the behavior of an API client of the previous version that does not send
it. But the answer gets a new field: an API client with a strict schema must accept it. For this
reason it goes in 4.3.0, with the other changes of the contract.

### The restore of the watchdog

The restore of an access point applies Internet off again (`startup.py`). It must apply the same
mode: the mode goes in the state of the access point, with `internet_enabled`.

## Decisions

| # | Decision | Recommendation |
|---|---|---|
| 1 | The name of the field: `off_mode`, `block_mode`, or a boolean `silent`. | `off_mode` with the values `reject` and `drop`. A value is clearer than a boolean, and a third mode can come later without a new field. |
| 2 | The DNS in the `drop` mode. Today the clients get the DNS answers from dnsmasq on the gateway also with Internet off: the names of the Internet resolve. In a tunnel, the DNS of the phone does not answer. | In the `drop` mode, dnsmasq does not answer the names that it must ask upstream: the request of the client gets no answer. DHCP, the captive portal and the names of the local network operate. Do a check of the effort: if it is large, keep the DNS as today and write the limit in the documents. |
| 3 | The field in the create body (point 3 of the contract). | Yes, for symmetry with `set_internet`. |

## Documents in the same commit

- `docs/api/<version>/api-<version>.md`: the inputs and the answers of `set_internet`, of the create and of
  the read.
- `docs/api/<version>/changelog-api.md`: a change of the contract (new field in the body and in the
  answer).
- `docs/api/<version>/api-client-guide-<version>.md`: when to use `reject` and when to use `drop`.
- Swagger: the description and the examples of `set_internet`, with every field.

## Tests

- Unit: the rules of each mode; the change of mode while Internet is off; the `422` of `off_mode`
  with `enabled: true`; the restore with the mode; the cleanup at the start finds the rules of each
  mode.
- E2E: the rules in `iptables -S FORWARD` for each mode.
- On the machine, with a phone (ask the user first): a speed test and an `ssh` session open.
  - `drop`: the speed test stops without an error message for some seconds; the `ssh` session
    stays open. After Internet on within 30 s, the `ssh` session continues.
  - `reject`: the speed test stops with an error immediately, as in NET-14.
