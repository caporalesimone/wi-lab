# FS-24: The Obsolete Diagnostic Scripts Are Removed

**Release:** 4.2.0  
**Type:** cleanup (decision of the user, 2026-12-17)  
**Files:** `diagnostics/` (removed), [docs/troubleshooting.md](../../troubleshooting.md)

The parts that needed no decision are in [fs-24a-tool-cleanup.md](fs-24a-tool-cleanup.md) (4.1.0).

## What changed

The 17 files of `diagnostics/` were old, and nobody used them. Some were wrong:

- `diagnose-ap.py` read `networks[].net_id` from `config.yaml`, which now has `antennas:`. It failed.
- `issue_txpower_diagnosis.sh` had a fixed interface and showed a wrong `iw` value on the MT7921U.
- `issue_manual_network_recovery.sh` flushed the `FORWARD`, `INPUT` and `POSTROUTING` chains of the
  host. Wi-Lab never flushes a chain of the host.
- Others had a fixed path of another machine, or repeated one command.

All are removed. `docs/troubleshooting.md` gives the few commands that each problem needs, in the
place of each script. The manual recovery is now: stop the service (it removes its rules), then
examine the rules that stay.

## Why

The user decided to remove each tool that is useless or obsolete. A wrong script in the repository
is a risk for the person who runs it.
