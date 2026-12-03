#!/bin/bash

################################################################################
# Preconditions Stage 05: Wi-Fi antennas
#
# The service finds the antennas itself (discovery): config.yaml does not need
# to list them. This stage only tells the user when the host has no antenna that
# can be an access point yet. It never stops the installation.
#
# Usage: bash install/01-preconditions/05-network.sh
################################################################################

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../common.sh"
install_common_vars

################################################################################
# Find the antennas with AP mode (the same rule as wilab/wifi/discovery.py)
################################################################################

ANTENNAS=()
phy=""
while read -r first second _; do
    case "$first" in
        phy#*) phy="phy${first#phy#}" ;;
        Interface)
            if [ -n "$phy" ] && iw phy "$phy" info 2>/dev/null \
                | awk '/Supported interface modes:/ {m=1; next} m && !/^[[:space:]]*\*/ {exit} m && /^[[:space:]]*\* AP$/ {f=1; exit} END {exit !f}'; then
                ANTENNAS+=("$second")
            fi
            ;;
    esac
done < <(iw dev 2>/dev/null)

state_set WIFI_ANTENNAS_FOUND "${#ANTENNAS[@]}"

if [ "${#ANTENNAS[@]}" -gt 0 ]; then
    log_success "Wi-Fi antennas with AP mode: ${ANTENNAS[*]}"
    exit 0
fi

################################################################################
# No antenna yet: tell the user and wait for a key
################################################################################

log_warning "This host has no Wi-Fi antenna with AP mode at the moment."
echo "    The installation can continue. The service finds each antenna by itself"
echo "    when you connect it. Until then, it cannot start an access point."
echo ""
echo -n "Press Enter to continue... "
read -r _ || true
echo ""
