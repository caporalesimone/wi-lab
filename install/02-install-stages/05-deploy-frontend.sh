#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/../common.sh"
install_common_vars

FRONTEND_DIR="$WILAB_DIR/frontend"
DEPLOY_SCRIPT="$FRONTEND_DIR/deploy_frontend.sh"

# Check if frontend directory exists
if [ ! -d "$FRONTEND_DIR" ]; then
    log_error "Frontend directory not found at $FRONTEND_DIR"
    exit 1
fi

# Check if deploy script exists
if [ ! -f "$DEPLOY_SCRIPT" ]; then
    log_error "Deploy script not found at $DEPLOY_SCRIPT"
    exit 1
fi

# Make sure the script is executable
chmod +x "$DEPLOY_SCRIPT"

# Run the frontend build script
log_info "Running frontend build (this may take a few minutes)..."
cd "$FRONTEND_DIR"
bash "$DEPLOY_SCRIPT"

# Verify build output exists
BUILD_OUTPUT="$FRONTEND_DIR/dist/wi-lab-frontend/browser"
if [ ! -d "$BUILD_OUTPUT" ]; then
    log_error "Build output not found at $BUILD_OUTPUT"
    exit 1
fi

log_success "Frontend built successfully"
log_info "Frontend files available at: $BUILD_OUTPUT"

echo ""
log_info "FastAPI will serve these files from: $BUILD_OUTPUT"
log_info "Access the frontend at: http://localhost:$(get_api_port)/"

log_success "Frontend deployment completed"
