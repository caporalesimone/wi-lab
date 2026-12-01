# Discovery: Ask a Client to Move to a Different Access Point (802.11v)

**Priority:** 4.2.0 (discovery only; the implementation is not planned)  
**Status:** RESEARCH (study the behaviour before a decision)  
**Estimated Effort:** ~4 hours of study, plus the tests on the machine  

## Description

An access point can ask a connected client to move to a different access point: a BSS Transition
Management request (802.11v, `bss_tm_req` in hostapd). With two antennas, Wi-Lab can make two access
points with the same SSID and test the roaming behaviour of a client.

This file is a discovery: collect the facts and answer the open questions. No API and no decision.
The full roaming feature (802.11r, 802.11k and 802.11v) is a different TODO:
[../../access-point/roaming/fast-roaming.md](../../access-point/roaming/fast-roaming.md).

## Context

Runtime commands on an active access point have stopped the lab VM two times (2026-11-23 and
2026-11-28) and disconnected the MT7921U from the VM. Do the first tests on a test access point,
with the lab owner present.

## What is known (to verify)

- hostapd needs `bss_transition=1` in the configuration. The access point then announces the
  capability in its beacons, and the client tells in its association request if it supports it.
- The request: `hostapd_cli -i <interface> bss_tm_req <client MAC> [disassoc_imminent=1]
  [disassoc_timer=<n>] [valid_int=<n>] [pref=1] [neighbor=<BSSID>,<info>,<op class>,<channel>,<phy>]`.
- The neighbor list tells the client which access point to use. With `rrm_neighbor_report=1`
  (802.11k), the client can also ask the list.
- The client answers with a BSS Transition Management response: it accepts or refuses.
  hostapd shows the answer on the control interface (event `BSS-TM-RESP`).
- The request is only a suggestion. With `disassoc_imminent=1` and a timer, the access point tells
  that it will disconnect the client.

## Open questions

1. Does the `mt7921u` firmware support `bss_transition` in AP mode? Does `wls16` (`rtw89`)?
2. Do two Wi-Lab access points with the same SSID and the same password work at the same time on
   two antennas? Today each access point has its own subnet: a client that moves gets a new
   address. Is that acceptable for the test, or is a common subnet necessary?
3. Which clients accept the request: Android, iOS, Windows, Linux (`wpa_supplicant`), embedded
   devices? Which answer codes do they send?
4. How long does the move take, and does the client lose packets?
5. Does the watchdog or the client list of Wi-Lab see the move as a fault?
6. Which data does a test need from Wi-Lab: the answer of the client, the time of the move, the
   access point where the client arrives?

## Result of the discovery

A short report in this file: the answers to the open questions, the tested clients, and a
recommendation (implement it, and in which release, or not).
