# DFS-1: DFS Channels Only With the Radar Check of the Driver

**Release:** 4.1.0  
**Type:** correction (found by the e2e run of 2026-12-02)  

## What changed

- A DFS channel (5 GHz, 52 to 144) is offered only when two conditions are true:
  1. The antenna has `enable_dfs_channels: true` in `config.yaml`.
  2. The driver can do the radar check of an access point. Wi-Lab reads this from
     `iw phy <phy> info`, and offers the channel only at the widths that the driver gives.
- `antennas[].show_dfs_channels` is renamed `customize_antennas[].enable_dfs_channels` (the section
  `antennas` is renamed `customize_antennas` in the same release). It is optional, and the
  default is `false`. This default also applies to an antenna that is not in `config.yaml`.
  The server does not start with the old name, and the error message gives the new name.
- If the kernel refuses the radar check, the message of `start_failed` says so. The server does
  not repeat the start, because each attempt gets the same answer.
- The message of a `422` on a DFS channel tells which condition is false.

## Why

In the e2e run of 2026-12-02, a create on channel 52 of the antenna `wls16` ended in
`start_failed`. The kernel refused the radar check with `-16` (EBUSY). A manual test on the
three antennas of the lab (`rtw89_8852be` and two `mt7921u`) gave the same refusal on channel 52.
The three antennas started an access point on channel 36.

The flag `radar detection` in the channel list of the driver only says that the regulations
require a radar check on the channel. A station can use the channel without a check. Thus the
driver lists the channel also when it cannot do the check. Wi-Lab used this list. `wls16` was
not in `config.yaml`, thus it had the old default `true` and offered the DFS channels. Each
create on these channels failed.

No e2e test found the problem before: the e2e run of 2026-12-01 got a USB antenna, which had
`show_dfs_channels: false`, and the long run does not use DFS channels.

With the new default, DFS is a choice of the operator, and only a driver that can do the check
gets it.

## Where the details are

- The rule and how Wi-Lab reads the driver: [architecture, DFS channels](../../architecture.md#dfs-channels).
- The channel list of an antenna: [API reference, `get_antenna_capabilities`](../../api/4.1.1/api-4.1.1.md#get_antenna_capabilities).
- What an API client must know: [API client guide, 8.1 Read what the antenna can use](../../api/4.1.1/api-client-guide-4.1.1.md#81-read-what-the-antenna-can-use).
- The configuration field: `config.example.yaml`, section `customize_antennas`.
