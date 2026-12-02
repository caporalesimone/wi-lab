# Installer: Test of the Branches That Disable NetworkManager (NM-1)

**Priority:** 4.3.0  
**Status:** CODE DONE; THE TEST IS MISSING  
**Estimated Effort:** ~2 hours, plus a VM  

The code is done and tested on this machine. **Missing:** the test of the branches "ask and
disable". This machine cannot test them, because NetworkManager is not installed.

This test needs a VM with Ubuntu Server, NetworkManager active and a Wi-Fi adapter. Or, on this
machine and only with the confirmation of the user: `apt-get install network-manager` and
`systemctl unmask wpa_supplicant` before the test, and the cleanup after it. Then:

1. Run the stage `06-network-manager.sh` from an SSH session, and answer `y`. The session must stay
   open, `systemctl is-enabled NetworkManager` must give `masked`, and the default route must not
   change. Answer `n`: `NM_STATE "active_declined"`, and the installation continues.
2. Run the stage `07-wpa-supplicant.sh`, and answer `y`. `systemctl is-enabled wpa_supplicant` must
   give `masked`, and `/run/wpa_supplicant/` must have no sockets of the radios.
3. With NetworkManager active, restart Wi-Lab. The journal must have the `WARNING` of the precheck,
   and the service must work.
4. Run `uninstall.sh`. It must ask to enable the two masked services again, and do it in the correct
   sequence.
