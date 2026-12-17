# Tools: Tools That Are Not Up to Date (FS-24)

**Priority:** 4.7.0  
**Status:** DECIDED by the user on 2026-12-17. Do it without other questions.  
**Estimated Effort:** ~half a day  

**Confidence:** Confirmed

The parts that need no decision are in [FS-24a](../../../docs/4.x/activities/fs-24a-tool-cleanup.md) (4.1.0).

- `diagnostics/diagnose-ap.py` reads `networks[].net_id` from `config.yaml`, which now has
  `antennas:`. It fails. **Decision:** write it again, or remove it.
- `diagnostics/troubleshooting/issue_txpower_diagnosis.sh` has a fixed interface
  (`wlx782051245264`). On the MT7921U it shows a wrong `iw` value (always 3 dBm). **Decision:** give
  the interface as an argument and keep the script, or remove it.

## Decision of the user (2026-12-17)

The diagnostic scripts are old and nobody uses them. Remove `diagnostics/diagnose-ap.py` and
`diagnostics/troubleshooting/issue_txpower_diagnosis.sh`, and each other file of `diagnostics/`
that is useless or obsolete. Keep only what Wi-Lab or its documents still need (make sure that no
document, Makefile target or test refers to a removed file, or update the reference).
