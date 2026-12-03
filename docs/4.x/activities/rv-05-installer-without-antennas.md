# RV-05: The Installer Accepts a Host and a `config.yaml` Without Antennas

**Release:** 4.1.1  
**Type:** correction of the installer (found by the review of 2026-12-01)  

## What changed

The stage `install/01-preconditions/05-network.sh` does not read `config.yaml`. It uses `iw dev`
and `iw phy <phy> info` to find the antennas with AP mode. This is the same rule as the
discovery of the service (`wilab/wifi/discovery.py`).

- If the stage finds one or more antennas, it shows their names.
- If the stage finds no antenna, it shows a warning. Then it waits until the user pushes Enter.
  The installation continues.

The stage never stops the installation.

## Why

Before, the stage stopped the installation with "No WiFi interface found in config.yaml" if
`config.yaml` had no `- interface:` line. The section `customize_antennas` is optional: the
service finds each antenna by itself. Thus a new user with the smallest valid configuration
could not install Wi-Lab.

The old stage had also these defects:

- It used the first entry also when the entry had `disable: true`.
- It kept a `# comment` at the end of the line in the interface name.

The tests are in `tests/unit-tests/test_installer_antennas.py`.
