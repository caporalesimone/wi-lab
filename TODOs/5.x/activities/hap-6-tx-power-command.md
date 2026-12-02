# Reliability: The TX Power Command After Each Start (HAP-6)

**Priority:** 5.0.0  
**Status:** HYPOTHESIS (do the test H-05 first)  
**Estimated Effort:** ~2 hours, plus the test  
**Severity:** Medium · **Confidence:** Hypothesis  

## Description

Wi-Lab runs `iw dev <if> set txpower fixed` immediately after the readiness, at each start
([wilab/wifi/txpower.py](../../../wilab/wifi/txpower.py), [wilab/wifi/startup.py](../../../wilab/wifi/startup.py)).
The MT7921U ignores the level in AP mode (measured on 2026-11-28). A command that does not work, sent
to a driver that is fragile, at each start, is a risk without a benefit when the level is 4 (the
maximum, and the default of the web UI).

## How to reproduce it (test H-05)

For 24 hours with the command, and for 24 hours without the command for the level 4: count the
faults of the watchdog and the `Message ... timeout` lines in `journalctl -k`. Use two identical
long runs, with only the configuration changed, and compare `404 reservation_invalidated` and
`restarts.ap`.

## How to correct it

1. Do not send the command when the level is 4 (the default of the driver). Or do not send it at all
   on the drivers that ignore it (an option for each driver, as the watchdog budgets).
2. Decide what to do with `radio.tx_power_level`.

**Warning:** if a previous access point on the same antenna set a lower power, the value can stay.
Thus `reset_interface` (STAB-4) must also run `iw dev <if> set txpower auto`, with the interface
down: this is the safest moment.

## Breaking Changes

- It can change a field of the create (`radio.tx_power_level`).
