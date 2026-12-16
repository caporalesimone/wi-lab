# AP-START: The Time Limits of an Access Point Start in `config.yaml`, for Each Driver

**Release:** 4.1.1  
**Type:** change of the configuration (found on a test bench on 2026-12-08)  

## What changed

The time limits of an access point start are settings of `config.yaml`. Before, they were
constants in the code: 10 s, and 75 s on a DFS channel.

- The section `access_point_start` is required. It has `ready_seconds` and
  `dfs_ready_seconds`. If the section is missing, the service does not start.
- The optional `drivers` gives the limits of a kernel driver. If `drivers` is present, it must
  contain at least one driver, and each driver must give both limits.
- The server uses the limits of the antenna for these operations:
  - the start of an access point;
  - the retries of a create: a pause occurs only if the reservation has time for one more start;
  - the probe of a USB recovery;
  - the radar check after a radar event, which the watchdog follows.
- The journal shows the limits of each antenna when discovery adds it.

The values and their ranges are in `config.example.yaml`. The rules are in
[architecture, 5.2](../../architecture.md#52-hostapd-start-and-readiness). The effect on the
times of a create is in
[API client guide, 8.4](../../api/4.1.1/api-client-guide-4.1.1.md#84-the-start-in-the-background).
The API did not change.

The recommended limit for the poll of a start in the API client guide changed from 120 s to
180 s: with a limit of 30 s for a driver, the worst case of a create is approximately 3 minutes.
Refer to [API client guide, 14](../../api/4.1.1/api-client-guide-4.1.1.md#14-times-and-timeouts).

## Why

An `rtw88_8822bu` antenna on a USB 2.0 port of a VMware guest needs about 14 s to set the
beacon. With version 3.0.0 the antenna started, because the limit of that version had been
changed on the host by hand. From the update to 4.1.0, each start of that antenna ended at the
limit of 10 s. Then the antenna stayed `unavailable`, and the tests that use two access points
at the same time could not run. A limit of 30 s for the driver corrected it.

A higher limit for all the antennas was not selected: a real failure of a fast antenna then
shows later, and a create makes up to 5 starts.

The tests are in `tests/unit-tests/test_access_point_start.py`.
