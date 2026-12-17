# Reliability: A Short USB Disconnection Under an Active Access Point Is Not Detected (USB-1)

**Priority:** 4.5.0  
**Status:** PROPOSED (2026-12-14). Found in the journal of the test bench of a team (Wi-Lab 4.1.1, VMware, MT7921U).  
**Estimated Effort:** ~1 day (point 1), ~2 hours (point 2), ~1 hour (point 3)  

**Severity:** High (point 1), Low (points 2 and 3) · **Confidence:** Probable (the code and the journal; no test on the machine) · **Files:** `wilab/wifi/watchdog.py`, `wilab/wifi/manager.py` (`verify`, `quarantine_radio`), `wilab/wifi/interface.py`, `wilab/network/dhcp.py`

## What occurred (journal of 2026-12-14, times in UTC)

An access point ran on `wlx7419f8176501` (MT7921U, USB port 2-4.1) with an associated client.
Somebody disconnected the antenna two times, for about 2 s each time, from VMware or by hand.

| Time | Event |
|---|---|
| 16:50:38 | `usb 2-4.1: USB disconnect`. dnsmasq: `error binding DHCP socket`. |
| 16:50:40 | The antenna comes again with the same name, as a new radio (`phy2` → `phy4`). |
| 16:50:51 | Second `USB disconnect`. The watchdog: `lost gateway address; repaired in place`. Wi-Lab logs `dnsmasq started` and `DHCP server started`, but dnsmasq logs `error binding DHCP socket`. |
| 16:51:08 | The antenna comes again (`phy5`). |
| 16:51:12 | `Control connection to hostapd ... lost: request failed; reconnecting`. |
| 16:51:14–17 | `mt7921u: Message ... timeout`, `failed to set key (1, ff:ff:ff:ff:ff:ff) to hardware (-110)`, `vendor request ... timed out, marking bus hung`, `queueing device reset`. |
| 16:51:21 | `GET /access-point` answers `503 / 1006`. `iw` is stuck in the kernel. |
| 16:51:23 | Power-off of the VM. 16:51:46: `soft lockup - CPU#1 stuck for 21s` in `__usb_queue_reset_device`. |

Wi-Lab did not quarantine the antenna and did not invalidate the reservation. For Wi-Lab, the
access point was still alive.

The same firmware timeout and stall of the VM occurred on 2026-11-23 on the development VM (QEMU),
when an antenna came again under an active access point.

## What the code must do

When an antenna disappears under an active access point:

1. The watchdog sees hostapd stopped or not enabled, and starts a restore (`_restore_ap`).
2. The restore fails because the interface is not there: a radio fault. `quarantine_radio`
   invalidates the reservation (`reservation_invalidated`) and starts the USB recovery.
3. The antenna is `recovering`, then `unavailable` if the recovery fails. Discovery retires it
   only after 4 scans without the interface (about 2 minutes) and when nothing holds it. If the
   antenna comes again, the recovery examines it and it becomes `free`.

## Point 1: a new radio with the same name is not a device loss (High)

The watchdog uses two signals: the interface name is present (`interface_present`) and hostapd
answers. After a short disconnection, both are true:

- The interface name is the same: `wlx<MAC>` comes from the MAC address.
- hostapd did not stop. It continued on the new radio and tried to set the keys again. This
  made the firmware time out.

The only check that saw a change was the check of the gateway address (WD-7). It repaired the
address and restarted DHCP "in place", as if the radio was the same.

**Proposal:**

- At the start of the access point, keep the identity of the radio: the `phy` index
  (`/sys/class/net/<interface>/phy80211/index`) and the `ifindex`
  (`/sys/class/net/<interface>/ifindex`).
- At each tick, the watchdog compares them. If one changed, it is a radio fault: stop the
  access point, invalidate the reservation (`quarantine_radio`, `radio_fault=True`), start the
  USB recovery.
- The check must come **before** the repairs in place of `verify`: a repair on a new radio is
  never correct.
- Stop hostapd as soon as possible. A hostapd that continues on the new radio can stall the
  firmware and the host.

**Open questions:**

- Is the read of the `phy` index sufficient, or can a driver reset keep the same `phy` with a
  new state? Do a test with a driver reload (`modprobe -r`, `modprobe`) without a USB event.
- Can the hostapd control monitor (`hostapd_ctrl`) see the event earlier? In the journal it saw
  the lost connection at 16:51:12, 34 s after the first disconnection.

## Point 2: a DHCP repair is logged as a success when dnsmasq cannot bind (Low)

**Done in 4.2.0** (branch `release/4.2.0`): `DhcpServer._check_bound` with `ss`; the repair of the gateway
address logs a DHCP start that fails, and the DHCP repair follows.

At 16:50:51 dnsmasq logged `error binding DHCP socket to device wlx7419f8176501`, but Wi-Lab
logged `dnsmasq started` and `DHCP server started`. The start of dnsmasq checks that the process
runs, not that it bound its socket.

**Proposal:** after the start, make sure that dnsmasq bound its socket (the process is alive
after a short time, and no bind error in its output), else the start fails. Examine also the
repair of the watchdog: a failed DHCP start must count as a failed repair. With point 1, the
repair does not run on a new radio. But the same false success is possible for other causes.

## Point 3: NetworkManager on the host of the team (Low, installation)

**Examined in 4.2.0 (2026-12-17): the warning already exists.** Since 4.0.0, the start of the service
writes `WARNING ... Startup precheck network_manager` when NetworkManager is active
(`wilab/precheck.py`, `_check_network_manager`; `docs/troubleshooting.md`, Issue 1b). Thus the journal
of the team must show it at each start. No change of the code. The part of the installer is NM-1
(4.6.0). To tell the team that the host is not a supported installation is for the user.

Wi-Lab supports only systemd-networkd and keeps the antennas away from it with a rule in
`/run/systemd/network`. It does not support NetworkManager and never talks to it.

On the VM of the team, NetworkManager runs. After each new enumeration of the antenna it logs
`state change: unmanaged -> unavailable (reason 'managed', managed-type: 'external')` and tries
to start `wpa_supplicant` on the antenna. Only the masked `wpa_supplicant.service` stopped it.
ModemManager also examines the antenna.

**Proposal:**

- `GET /status` or the start of the service: give a warning if NetworkManager is active.
- Make sure that the installer disables NetworkManager or makes the antennas unmanaged in it.
  See [nm-1-installer-networkmanager.md](nm-1-installer-networkmanager.md) (4.6.0).
- Tell the team that the host is not a supported installation.

## Tests

- [ ] Unit test: a change of the `phy` index or of the `ifindex` under an active access point quarantines the antenna, invalidates the reservation and does not run the repairs in place.
- [ ] Unit test: a dnsmasq that cannot bind makes the DHCP start fail.
- [ ] Machine test, only with the agreement of the user: a short USB disconnection under an active access point. **Danger:** on 2026-11-23 and on 2026-12-14 this stalled the VM. Do it on a disposable VM, with a way to attach the antenna again from the hypervisor.
