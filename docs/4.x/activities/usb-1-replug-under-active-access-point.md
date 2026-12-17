# USB-1: A Short USB Disconnection Under an Active Access Point

**Release:** 4.2.0  
**Type:** correction of a defect (journal of the test bench of a team, 2026-12-14, Wi-Lab 4.1.1,
VMware, MT7921U)  
**Files:** [wilab/wifi/watchdog.py](../../../wilab/wifi/watchdog.py), [wilab/wifi/interface.py](../../../wilab/wifi/interface.py), [wilab/network/dhcp.py](../../../wilab/network/dhcp.py), [wilab/wifi/manager.py](../../../wilab/wifi/manager.py)

## What occurred

An access point ran on an MT7921U antenna with a client. The antenna disconnected two times for
about 2 s, and came again each time with the same name, as a new radio (`phy2` → `phy4` → `phy5`).

- hostapd continued on the new radio and set its keys again. The firmware timed out
  (`marking bus hung`), and the VM stalled (`soft lockup` in `__usb_queue_reset_device`).
- The watchdog saw only the lost gateway address. It repaired it "in place", and logged
  `DHCP server started` while dnsmasq logged `error binding DHCP socket to device`.
- Wi-Lab did not quarantine the antenna and did not invalidate the reservation.

The same firmware timeout and stall occurred on 2026-11-23 on the development VM.

## Point 1: a new radio with the same name is a radio fault

The name of a USB antenna (`wlx<MAC>`) comes from its MAC address: it does not change. The kernel
gives the new radio a new `ifindex` and a new `phy` index.

- At the start of an access point, `ActiveNetwork.radio_identity` keeps the `ifindex` and the
  `phy` index (`radio_identity()`, from `/sys/class/net/<interface>/`).
- At each tick (5 s), before the probe of hostapd and before the repairs, the watchdog compares
  them (`_radio_replaced`). If one changed: it stops the access point at once, and quarantines
  the antenna with a radio fault (reservation invalidated, USB recovery).
- If the name is gone, the checks of a lost antenna operate as before. If the identity was not
  readable at the start, there is no check.

## Point 2: dnsmasq must bind its DHCP socket

dnsmasq does not stop when it cannot bind its DHCP socket to the interface (`SO_BINDTODEVICE`). It
writes the error to syslog only. Wi-Lab saw a process that runs, and told a success.

- After the start, `DhcpServer._check_bound` waits up to 2 s for a UDP socket on port 67 of the
  process, bound to the interface (`ss`: `0.0.0.0%<interface>:67`). Else it stops dnsmasq and the
  start fails. If `ss` cannot answer, the check does not block the start.
- After the repair of the gateway address, a DHCP start that fails is logged. At the next tick the
  DHCP repair of the watchdog (with its budget) follows, because dnsmasq does not run.
- `ss` is now a required command (precheck and installer).

## Point 3: NetworkManager on the host

No change. Since 4.0.0 the start of the service writes `WARNING ... Startup precheck
network_manager` when NetworkManager is active
([troubleshooting.md, Issue 1b](../../troubleshooting.md#issue-1b-warning--startup-precheck-network_manager-or--wpa_supplicant)).

## Where the facts are

- The effect on an API client: [changelog-api.md of 4.2.0, 3.6 and 3.9](../../api/4.2.0/changelog-api.md#39-usb-1-point-1-an-antenna-that-comes-again-as-a-new-radio).
- The faults of the watchdog: [architecture.md](../../architecture.md), the table of the faults of an access point that runs.

## Tests

- `tests/unit-tests/test_watchdog.py`: a new radio is a radio fault with no probe and no repair; the
  same radio, a missing name and an unknown identity are not; the read of the identity.
- `tests/unit-tests/test_dhcp.py`: the socket of the process, bound to the interface; a dnsmasq
  without its socket fails the start and is stopped; a socket that comes late.
- `tests/unit-tests/test_network_verify.py`: a DHCP start that fails after the repair of the gateway
  address.
- On the machine: the identity of the three antennas is readable (`wlx7419f8176286` (5, 1),
  `wlx7419f817651c` (6, 2), `wls16` (3, 0)).
- Not verified on the machine: a new radio under an access point. In the test with an active access
  point (2026-12-17), the VM lost the antenna and it did not come back. See
  [test-06-full-campaign-4-2-0.md](test-06-full-campaign-4-2-0.md).
