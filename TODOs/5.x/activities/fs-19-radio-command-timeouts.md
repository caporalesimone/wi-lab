# Reliability: Timeouts of Radio Commands Are Configuration Errors (FS-19)

**Priority:** 5.0.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~2 hours  
**Severity:** Low · **Confidence:** Confirmed  

## Description

`validate_interface_exists` ([wilab/wifi/interface.py](../../../wilab/wifi/interface.py)) changes each
`CommandError` (also `CommandTimeout` and `CommandStuck` of `ip link show`) into "Interface X does
not exist". The result is `start_failed`, stage `interface`, with a wrong message. A timeout of
`ip addr add` (stage `gateway`, [wilab/wifi/startup.py](../../../wilab/wifi/startup.py)) is also a
configuration error. But the same hang of the driver three lines later, inside `hostapd.start`, is a
radio fault, with retries and quarantine.

## How to correct it

Treat `CommandTimeout` and `CommandStuck` of a command on the radio interface as `TRANSIENT_RADIO`,
in the two places.

## Breaking Changes

- The API client sees a different result for the same fault: retries of the server and, if all
  fail, `404 reservation_invalidated`, not `start_failed`. For this reason the change is in 5.0.0.
