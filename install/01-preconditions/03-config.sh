#!/bin/bash

################################################################################
# Preconditions Stage 03: Configuration Files
# 
# Checks:
# - config.yaml exists and is valid YAML (indentation and syntax only: the
#   service checks each field when it starts)
# - requirements.txt exists
# - main.py exists
#
# Usage: bash install/01-preconditions/03-config.sh
################################################################################

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../common.sh"
install_common_vars
state_set CONFIG_WILAB_DIR "$WILAB_DIR"

################################################################################
# Verify config file exists
################################################################################

if [ ! -f "$WILAB_DIR/config.yaml" ]; then
    state_set CONFIG_PRESENT "0"
    log_error "config.yaml not found in $WILAB_DIR"
    exit 1
fi
state_set CONFIG_PRESENT "1"
state_set CONFIG_PATH "$WILAB_DIR/config.yaml"
log_success "config.yaml found"

################################################################################
# Verify config file is valid YAML (python3-yaml is part of Ubuntu Server:
# netplan.io depends on it). Only the position and the problem are shown: the
# text of the line can contain a token or a password.
################################################################################

yaml_check=$(python3 - "$WILAB_DIR/config.yaml" <<'PY' 2>&1
import sys
try:
    import yaml
except ImportError:
    print("SKIP")
    sys.exit(0)
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        data = yaml.safe_load(f)
except yaml.MarkedYAMLError as exc:
    mark = exc.problem_mark
    where = f"line {mark.line + 1}, column {mark.column + 1}: " if mark else ""
    print(f"{where}{exc.problem or 'syntax error'}")
    sys.exit(1)
except (yaml.YAMLError, UnicodeError) as exc:
    print(type(exc).__name__)
    sys.exit(1)
if not isinstance(data, dict):
    print("the file must be a YAML mapping (key: value lines)")
    sys.exit(1)
PY
) && yaml_rc=0 || yaml_rc=$?

if [ "$yaml_rc" -ne 0 ]; then
    state_set CONFIG_YAML_VALID "0"
    log_error "config.yaml is not valid YAML: $yaml_check"
    echo "    Correct the indentation or the syntax, then run the installer again."
    exit 1
fi
if [ "$yaml_check" = "SKIP" ]; then
    state_set CONFIG_YAML_VALID ""
    log_warning "python3-yaml is not installed: the YAML syntax of config.yaml is not checked"
else
    state_set CONFIG_YAML_VALID "1"
    log_success "config.yaml is valid YAML"
fi

################################################################################
# Verify requirements file exists
################################################################################

if [ ! -f "$WILAB_DIR/requirements.txt" ]; then
    state_set CONFIG_REQUIREMENTS_PRESENT "0"
    log_error "requirements.txt not found in $WILAB_DIR"
    exit 1
fi
state_set CONFIG_REQUIREMENTS_PRESENT "1"
log_success "requirements.txt found"

################################################################################
# Verify main application file exists
################################################################################

if [ ! -f "$WILAB_DIR/main.py" ]; then
    state_set CONFIG_MAIN_PY_PRESENT "0"
    log_error "main.py not found in $WILAB_DIR"
    exit 1
fi
state_set CONFIG_MAIN_PY_PRESENT "1"
log_success "main.py found"

log_success "Configuration files satisfied"
