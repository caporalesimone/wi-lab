# Reliability: `hostapd -d` for the Full Life of the Access Point (HAP-7)

**Priority:** 5.0.0  
**Status:** HYPOTHESIS (do the test H-07 first)  
**Estimated Effort:** large (a new way to read the events)  
**Severity:** Low · **Confidence:** Hypothesis  

## Description

Wi-Lab starts hostapd with `-d` ([wilab/wifi/hostapd.py](../../../wilab/wifi/hostapd.py)). The debug
output is necessary only to classify the events of the start. After the start, each line wakes the
reader thread, for the full life of the access point, and changes the timing of hostapd a little. On
a fragile driver, each difference of timing is a possible cause of faults.

## How to reproduce it (test H-07)

For 24 hours, compare the stability of an access point with `-d` and one without `-d`, with the same
traffic. Compare `restarts.ap`. Use two identical long runs, with only the configuration changed.

## How to correct it

The control socket gives the same information without the debug output:
`hostapd_cli -p <dir> -i <if> -a <script>`, or a direct connection to the socket with the command
`ATTACH`, sends `AP-ENABLED`, `AP-DISABLED` and `AP-STA-CONNECTED`. This changes how Wi-Lab reads the
events. Do it only if the test shows a difference. Until then, keep `-d`.
