# Installer: A Valid `config.yaml` Without `antennas` Stops the Installation (RV-05)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~1 hour  

**Severity:** Medium · **Confidence:** Confirmed · **Files:** `install/01-preconditions/05-network.sh` (lines 21 to 40), `wilab/config.py`, `config.example.yaml`

## What the review found

`05-network.sh` exits 1 with "No WiFi interface found in config.yaml" when the file has no
`- interface:` line. `wilab/config.py` and `config.example.yaml` tell that the `antennas` section
is optional: the discovery finds each antenna.

The stage also has these defects:

- It takes the first entry also when the entry has `disable: true`.
- It keeps a `# comment` at the end of the line in the interface name.
- Its message "(This is OK if it's in a namespace already)" is from an old design.

## Why it is important

A new user with the smallest valid configuration cannot install Wi-Lab.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Remove the stage. | The installer accepts each valid configuration. No check of the Wi-Fi hardware at the installation. |
| B | Make the check a warning only. | The installation continues. The message can still be wrong for a disabled entry. |
| C | Replace the check: use `iw dev` and `iw list` to examine that one antenna with AP mode exists. Warning only. | A useful check that does not depend on the configuration. |

## Recommendation

Option C.
