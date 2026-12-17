#!/bin/bash

################################################################################
# Test Stage 01: Service Startup
#
# Starts the wi-lab service, or restarts it if it runs, and waits for initialization.
# A restart loads the new code (RV-17): without it, the tests of the installer examine
# the old service.
#
# Usage: bash install/03-tests/01-service-start.sh
################################################################################

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../common.sh"
install_common_vars

require_root

HOSTAPD_RUNTIME_DIR="${HOSTAPD_RUNTIME_DIR:-/run/wilab/hostapd}"

if systemctl is-active --quiet wi-lab.service; then
    # Each access point has a directory here while it runs.
    if [ -n "$(ls -A "$HOSTAPD_RUNTIME_DIR" 2>/dev/null)" ]; then
        log_warning "Access points run now: a restart stops them, and their reservations end"
        read -p "Restart the service now to load the new code? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            log_warning "The service is not restarted: it runs the old code until 'systemctl restart wi-lab'"
            log_warning "The next tests examine the old code"
            exit 0
        fi
    fi
    log_info "Restarting wi-lab service (it runs)..."
    if systemctl restart wi-lab.service; then
        log_success "Service restarted"
    else
        log_error "Failed to restart service"
        exit 1
    fi
else
    log_info "Starting wi-lab service..."
    if systemctl start wi-lab.service; then
        log_success "Service started"
    else
        log_error "Failed to start service"
        exit 1
    fi
fi

log_info "Waiting for service to initialize..."
sleep 3

log_success "Service startup test passed"
