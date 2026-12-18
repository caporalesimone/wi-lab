# Feature: Change the Settings of an Active Access Point (Channel Switch First)

**Priority:** 4.6.0 (study only; the implementation is not planned)  
**Status:** RESEARCH (study the behaviour before a decision)  
**Estimated Effort:** ~4 hours  

## Description

Move a running AP to another channel with a channel switch announcement (CSA),
to test whether clients follow it, as they must after a radar detection.

## Context

Runtime commands on a running AP (power change, channel switch, reload) have hung the lab VM twice (2026-11-23 and 2026-11-28) and detached the MT7921U from the VM. Try this on a test network first, with the lab owner's consent.

## Research Notes

**Status of this section:** study material. No decision is made. Study the behaviour before
you select what to implement and how.

### Facts verified on the lab host (2026-11-30, read-only checks)

| Item | Value |
|------|-------|
| hostapd version | `hostapd v2.11` |
| `phy0` (`wlx7419f8176286`) | driver `mt7921u`, `iw list` shows the `channel_switch` command |
| `phy2` (`wlx7419f817651c`) | driver `mt7921u`, `iw list` shows the `channel_switch` command |
| `phy1` (`wls16`) | driver `rtw89_8852be` (not a Wi-Lab antenna), shows `channel_switch` |

The `channel_switch` command in `iw list` tells that the driver accepts the request. It does
not prove that the `mt7921u` firmware does the switch correctly in AP mode. Do a real test.

### Can the access point change channel while it is active?

Yes, the 802.11 standard has a procedure for this, and hostapd supports it:

```
hostapd_cli -i <interface> chan_switch <cs_count> <freq> \
    [sec_channel_offset=<n>] [center_freq1=<MHz>] [center_freq2=<MHz>] \
    [bandwidth=<MHz>] [blocktx] [ht|vht|he|eht]
```

- `cs_count`: the number of beacons before the switch. `0` or `1` switches almost immediately.
- `freq`: the frequency of the new primary channel, in MHz.
- `blocktx`: the clients must stop their transmissions until the switch is complete.
- hostapd does not write the new channel into its configuration file. After a restart, hostapd
  uses the old channel. Wi-Lab must keep its own state.

### Is there a message from the access point to the clients?

Yes. The access point announces the switch before it occurs:

| Element | ID | Content |
|---------|----|---------|
| Channel Switch Announcement (CSA) | 37 | switch mode, new channel number, count |
| Extended Channel Switch Announcement (ECSA) | 60 | the same data and the new operating class |
| Wide Bandwidth Channel Switch (in the Channel Switch Wrapper, ID 196) | 194 | the new channel width for VHT and HE |

- The access point puts these elements in the beacons and in the probe responses.
- The count decreases by one at each beacon. At `0`, the access point moves to the new channel.
- Switch mode `1` (`blocktx`) tells the clients to stop their transmissions until the switch.
- The standard also has a Channel Switch Announcement action frame. To verify: does hostapd
  with `mac80211` send this frame, or only the beacon elements?
- hostapd shows these events on the control interface: `CTRL-EVENT-STARTED-CHANNEL-SWITCH`
  and `AP-CSA-FINISHED`. Wi-Lab can use them to know the end of the switch.

### What does the client do?

- A client that supports spectrum management (802.11h) must follow the announcement.
- In the association request, a client can send the Supported Channels element and the
  Supported Operating Classes element. These elements tell which channels the client can use.
- Some clients do not follow. They disconnect and scan again, or they stay on the old channel
  and lose the connection. This difference is the useful test result.

### Open questions to study

1. Does the `mt7921u` firmware in AP mode survive a `chan_switch`? Runtime commands hung the
   VM before (see Context). Do the first test with the lab owner present.
2. Does hostapd 2.11 accept a switch to another band (2.4 GHz to 5 GHz)? Wi-Lab sets
   `hw_mode` in the configuration. If not, the API must refuse a change of band.
3. A switch to a DFS channel: is a CAC necessary after the switch? If yes, the access point
   stops transmitting for 60 seconds or more.
4. Does a change of channel width work (20 to 40 or 80 MHz), or only a change of channel?
5. What do the real clients do: Android, iOS, Windows, Linux (`wpa_supplicant`), embedded
   devices? Capture the beacons with a monitor interface and examine the CSA elements.
6. Does the Wi-Lab watchdog see the switch as a fault? The access point stops beacons for a
   short time.
7. What does Wi-Lab do with clients that do not follow? Show them as gone after the switch?

## API Proposal

**Status:** proposal of the user (2026-12-01), to study with the research notes above. No decision
is made, and an API change must be agreed before the work.

### `PATCH /api/v2/access-point/{reservation_id}`

Change some settings of the active access point with one request. The channel is the first
setting, but the same operation can change other settings. With one request, the API client
changes all the settings that it needs.

Rules of the proposal:

1. **Partial body.** The body has the same sections as the create (`radio`, `wifi`). It
   contains only the fields to change. A field that is not in the body does
   not change.
2. **Validation as a create.** The server applies the changes to the settings of today, then
   validates the result as a create body (the same rules, the same `422` with the field path,
   also the capabilities of the antenna).
3. **All or nothing.** If one change fails, the server restores the changes that it already did,
   and the access point keeps the settings of before.
4. **Safe to repeat.** The body has the new values, not differences. The same body two times gives
   the same result. Thus the API client can repeat it after a lost answer.
5. **The answer** is the access point, as `GET /access-point/{reservation_id}`, with the new
   settings.

Request (change the channel and the width):

```json
{
  "radio": {"channel": 44, "channel_width": 40}
}
```

Response `200`: the access point, as `GET /access-point/{reservation_id}`.

Errors: `409 / 1007 access_point_not_active` without an active access point; `503 / 1006
device_busy` while another operation holds the antenna; `422 validation_error` with the field path
(the result is validated as a create); `422` for a field that disconnects the clients (see the
decision below).

### Decision: only changes that keep the clients connected

**Decision of the user (2026-12-01):** the PATCH accepts only changes that do not disconnect the
Wi-Fi clients. A change that disconnects all the clients has no value: a stop and a new create with
the same SSID and password do the same. The PATCH refuses such a field with `422`, and the message
tells to stop the access point and create it again.

The channel switch stays in the PATCH. The access point announces the switch (CSA) and does not
disconnect the clients. A client that does not follow the announcement loses the connection: that
is the behaviour of the client, and the useful test result.

### Fields that the PATCH can accept

Each method keeps the clients connected, if the tests on the machine confirm it.

| Field | Method on the host | To verify |
|---|---|---|
| `radio.channel`, `radio.channel_width` | `hostapd_cli chan_switch` (CSA). | The open questions of the research notes. |
| `wifi.hidden` | `hostapd_cli set ignore_broadcast_ssid <0 or 1>`, then `hostapd_cli update_beacon`: hostapd sends the new beacon to the driver, without a reload. | In theory the connected clients stay connected: they use the BSSID, not the SSID of the beacon. To verify: the MT7921U firmware accepts a new beacon on an active access point (it had "Failed to set beacon" at some starts), and the behaviour of real clients. |
| Maximum number of clients (new field) | `hostapd_cli set max_num_sta`. | It applies only to new connections. |
| Inactivity before a disconnection (new field) | `hostapd_cli set ap_max_inactivity`. | It applies immediately. |
| DHCP options: DNS server, lease time (new fields) | The dnsmasq configuration and a reload. | The clients get the values only when they renew the lease. |

### Fields that the PATCH refuses (`422`)

| Field | Why |
|---|---|
| `wifi.ssid`, `wifi.security` (encryption, password) | A hostapd reload: all the clients disconnect. |
| `radio.band`, `radio.wifi_generation`, `radio.enable_generation_fallback`, `radio.enable_ht_vht_capab` | A full restart of the access point: all the clients disconnect. |
| `radio.tx_power_level` | A change on an active access point stopped the VM (2026-11-28). |
| `internet.enabled` | **Decision of the user (2026-12-01):** not in the PATCH. `PUT /access-point/{reservation_id}/internet` already does it. |
| `captive_portal.enabled` | **Decision of the user (2026-12-01):** not in the PATCH. The captive portal is set only at the create. |

### Open decisions

1. **The first version:** only `radio.channel` and `radio.channel_width`, or more fields of the
   table immediately?
2. **New fields** (maximum number of clients, inactivity, DHCP options): they are not in the create
   today. Add them to the create first, so that the PATCH changes only fields that the create has?
3. **The number of beacons before the switch** (`cs_count`): a fixed value of the server, or an
   optional field of the PATCH (for example `radio.channel_switch_beacons`)?
4. **The clients that did not follow** the switch: show them in the answer (for example
   `clients_before`, `clients_after`), or only in `GET /access-point/{reservation_id}`?
5. **The watchdog:** it must not take the switch for a fault.

## Implementation Tasks

- [ ] Decide the open questions of the research notes and the open decisions of the API proposal
- [ ] Tests on the machine for the methods of the table (channel switch first, with the lab owner present)
- [ ] `PATCH /api/v2/access-point/{reservation_id}`: partial body, validation as a create, all or nothing
- [ ] Wi-Lab keeps the new settings: hostapd does not write a channel switch into its file
- [ ] The watchdog does not take a switch for a fault
- [ ] Swagger, `docs/api/4.2.0/api-4.2.0.md`, `docs/api/4.2.0/api-client-guide-4.2.0.md`

## Testing

- [ ] Unit tests with a mocked control socket, one for each accepted field, and the `422` for each refused field
- [ ] Real radio, on a test network only: a phone stays connected after the switch
- [ ] A change that fails restores the settings of before

## Benefits

- **Testing:** Client behaviour on channel changes and radar-driven moves
- **API client:** one request changes all the settings that it needs

## Breaking Changes

- None (new operation).

## Success Criteria

- ✅ A running AP moves channel and a phone follows it
- ✅ The watchdog does not restart the AP during the switch
- ✅ No accepted change disconnects the clients
