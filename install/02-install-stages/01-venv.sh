#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../common.sh"
install_common_vars

# A second run of the installer is an upgrade (RV-17): an existing venv always gets the packages
# of requirements.lock. A venv without a working pip (a failed earlier run) is made again.
if [ -d "$VENV_PATH" ] && ! "$VENV_PATH/bin/pip" --version &> /dev/null; then
    log_warning "The virtual environment at $VENV_PATH is broken (no working pip): it is made again"
    rm -rf "$VENV_PATH"
elif [ -d "$VENV_PATH" ]; then
    log_warning "Virtual environment already exists at $VENV_PATH"
    read -p "Recreate it? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "Removing old venv..."
        rm -rf "$VENV_PATH"
    fi
fi

if [ ! -d "$VENV_PATH" ]; then
    log_info "Creating venv at $VENV_PATH..."
    python3 -m venv "$VENV_PATH"
    log_success "Virtual environment created"
    "$VENV_PATH/bin/pip" install --upgrade pip setuptools wheel
fi

log_info "Installing the Python dependencies of requirements.lock..."
# Exact versions (STAB-7): a reinstall or an upgrade gets what was tested.
if ! "$VENV_PATH/bin/pip" install --no-cache-dir -r "$WILAB_DIR/requirements.lock"; then
    log_error "Cannot install the Python dependencies"
    exit 1
fi
log_success "Dependencies installed"

log_success "Python environment stage completed"
