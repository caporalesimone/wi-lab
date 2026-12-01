# FS-25: A Timeout of `ip route` During a Create Is Repeated, With `stage: subnet`

**Release:** 4.1.0  
**Type:** correction (reliability) and one new value of `error.stage`  

## What occurred

In the long run of 2026-12-01, 2 of 796 creates of `test_chaos` ended in `start_failed`
(`1013`, `stage: null`) with the message `Cannot check AP subnet against host IPv4 routes:
Command timed out: ip -j -4 route show table all`.

At the same time the firmware of the antennas did not answer (`mt7921u ... Message ... timeout`,
`rtw89 ... ret -110`), and a hostapd stayed in the kernel after `SIGKILL`. A driver that waits for
its firmware can hold the kernel network lock (RTNL). `ip route` waits for the same lock, and
Wi-Lab stopped it after 5 s. The create failed at once, without a retry and without a stage.

## What changed

1. **The read is repeated (option A).** `host_ipv4_networks()` (`wilab/network/subnet.py`) gives
   `HostRoutesUnavailable` when `ip route` fails or times out. `NetworkManager._select_subnet`
   repeats the selection of the subnet: a maximum of 3 reads, 2 s apart (`SUBNET_ATTEMPTS`,
   `SUBNET_RETRY_DELAY` in `wilab/wifi/startup.py`). Only the first start of a create repeats the
   read: the later rounds read one time. Thus a create on a channel that is not DFS stays inside
   the 120 s that the API client guide recommends (worst case approximately 100 s). A cancel or the
   end of the reservation stops the repetition. An output that cannot be read is not repeated.
2. **The failure has a stage (option C).** If no subnet can be selected (the routes after the
   last read, or no free `/24`), the start ends in `start_failed` with `stage: subnet` and the
   message `Failed to select the subnet: ...`. It is not a radio failure: no quarantine.

The new value of `error.stage` is in [api-4.1.0.md](../../api-4.1.0.md),
[error-codes.md](../../error-codes.md) and Swagger. The step is in
[architecture.md](../../architecture.md). What the API client does is in
[api-client-guide-4.1.0.md](../../api-client-guide-4.1.0.md): no change of its rules, a start can
take approximately 20 s more, and `error.stage` can be `null`.

`test_wifi.py` and `test_subnet.py` check the repetition, the stage, the cancel and the output that
cannot be read.

## Why

A short block of the host is not a fault of the request. The create must not fail at once for it,
and the API client must know where the start stopped.

## Not verified

The long run did not run again after the correction.
