# Installer: Test of the Branches That Disable NetworkManager (NM-1)

**Priority:** 4.7.0  
**Status:** CODE DONE; UNIT TESTS DONE IN 4.2.0; THE TEST ON A VM IS MISSING  
**Estimated Effort:** ~2 hours, plus a VM  

The code is done. Since 4.2.0, `tests/unit-tests/test_installer_network_manager.py` examines each
branch of the two stages and step 4 of `uninstall.sh`, with stubs of `systemctl`, `nmcli`, `ip`,
`netplan`, `networkctl` and `ping`. **Missing:** the test with a real NetworkManager. This machine
cannot do it, because NetworkManager is not installed. The unit tests do not examine the branch of
`07-wpa-supplicant.sh` that finds the default route on a Wi-Fi interface.

This test needs a VM with Ubuntu Server, NetworkManager active and a Wi-Fi adapter. Or, on this
machine and only with the confirmation of the user: `apt-get install network-manager` and
`systemctl unmask wpa_supplicant` before the test, and the cleanup after it. Then:

1. Run the stage `06-network-manager.sh` from an SSH session, and answer `y`. The session must stay
   open, `systemctl is-enabled NetworkManager` must give `masked`, and the default route must not
   change. Answer `n`: the warning "NetworkManager left active", and the installation continues.
2. Run the stage `07-wpa-supplicant.sh`, and answer `y`. `systemctl is-enabled wpa_supplicant` must
   give `masked`, and `/run/wpa_supplicant/` must have no sockets of the radios.
3. With NetworkManager active, restart Wi-Lab. The journal must have the `WARNING` of the precheck,
   and the service must work.
4. Run `uninstall.sh`. It must ask to enable the two masked services again, and do it in the correct
   sequence.
