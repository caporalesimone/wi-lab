#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Initialize common variables used across installation stages
install_common_vars() {
    WILAB_DIR="${WILAB_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
    VENV_PATH="${VENV_PATH:-/opt/wilab-venv}"
}

# Ensure script is run as root
require_root() {
    if [[ $EUID -ne 0 ]]; then
        local script_name
        script_name="${ROOT_HINT_SCRIPT:-$(basename "$0")}"
        log_error "This script must be run as root (use: sudo bash ${script_name})"
        exit 1
    fi
}

# Extract local IP of the machine (used for URL display)
get_gateway_ip() {
    local ip=$(hostname -I | awk '{print $1}')
    echo "${ip:-localhost}"
}

# Extract API port from config (fallback to 8080)
get_api_port() {
    install_common_vars
    local port=""
    if [ -f "$WILAB_DIR/config.yaml" ]; then
        # The value only: no quotes, no trailing comment.
        port=$(sed -n -E "s/^api_port:[[:space:]]*[\"']?([0-9]+).*/\1/p" "$WILAB_DIR/config.yaml" | head -1)
    fi
    echo "${port:-8080}"
}

# Display a formatted header
log_header() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo -e "${CYAN}$1${NC}"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
}
