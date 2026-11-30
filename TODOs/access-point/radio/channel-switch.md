# Feature: Channel Switch on a Running AP

**Priority:** 8  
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

## Implementation Tasks

- [ ] Endpoint `POST /access-point/{reservation_id}/channel-switch` with channel and width
- [ ] `hostapd_cli chan_switch <count> <freq> ...`; validate the target like a create
- [ ] Update the network's channel, subnet rules unchanged; the watchdog must not take the switch for a fault
- [ ] Report clients that did not follow (gone after the switch)

## API Proposal

### `POST /api/v2/access-point/{reservation_id}/channel-switch`

Move the running access point with a channel switch announcement.

Request:

```json
{
  "channel": 44,
  "channel_width": 40,
  "beacons_before_switch": 5
}
```

Response `200`:

```json
{
  "channel": 44,
  "channel_width": 40,
  "clients_before": 2,
  "clients_after": 2
}
```

Errors: `409 / 1007 access_point_not_active` without a running access point; `503 / 1006 device_busy` while another operation holds the antenna; `422 validation_error` with the field path (the target is validated like a create).

## Testing

- [ ] Unit tests with a mocked control socket
- [ ] Real radio, on a test network only: a phone stays connected after the switch

## Benefits

- **Testing:** Client behaviour on channel changes and radar-driven moves

## Breaking Changes

- None (new endpoint)

## Success Criteria

- ✅ A running AP moves channel and a phone follows it
- ✅ The watchdog does not restart the AP during the switch
