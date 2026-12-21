#!/usr/bin/env bash
set -euo pipefail

# Run from anywhere: the repository is the parent of scripts/ (ARCH-11 A4).
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VERSION_FILE="$REPO_DIR/VERSION"
PACKAGE_JSON="$REPO_DIR/frontend/package.json"
PACKAGE_LOCK="$REPO_DIR/frontend/package-lock.json"

usage() {
    cat <<'EOF'
Usage: scripts/update_version.sh [--bump-to X.Y.Z]

Options:
  --bump-to X.Y.Z   Set the next version non-interactively
  -h, --help        Show this help message

If --bump-to is not provided, the script prompts for the new version.
EOF
}

next=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --bump-to)
            if [[ $# -lt 2 ]]; then
                echo "Error: --bump-to requires a version argument" >&2
                usage
                exit 1
            fi
            next="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: unknown argument '$1'" >&2
            usage
            exit 1
            ;;
    esac
done

# Read current version
current=$(cat "$VERSION_FILE" | tr -d '[:space:]')
echo "Current version: $current"

# Prompt for next version when not provided via CLI
if [[ -z "$next" ]]; then
    read -rp "Enter new version: " next
fi

# Validate format a.b.c
if ! [[ "$next" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Error: '$next' is not a valid semantic version (expected format: a.b.c)" >&2
    exit 1
fi

# Compare versions: split into components
IFS='.' read -r cur_major cur_minor cur_patch <<< "$current"
IFS='.' read -r new_major new_minor new_patch <<< "$next"

is_greater=false
if   (( new_major > cur_major )); then
    is_greater=true
elif (( new_major == cur_major && new_minor > cur_minor )); then
    is_greater=true
elif (( new_major == cur_major && new_minor == cur_minor && new_patch > cur_patch )); then
    is_greater=true
fi

if ! $is_greater; then
    echo "Error: new version '$next' must be greater than current version '$current'" >&2
    exit 1
fi

# Before any write: each file must hold the current version. A check after the writes left a
# bump half done (VERSION written, documents renamed), and a second run was refused.
lock_before=$(python3 -c 'import json, sys; lock = json.load(open(sys.argv[1])); print(lock.get("version"), lock["packages"][""].get("version"))' "$PACKAGE_LOCK")
json_before=$(sed -n 's/.*"version": "\([^"]*\)".*/\1/p' "$PACKAGE_JSON" | head -n 1)
ready=true
[[ "$json_before" == "$current" ]] || { echo "Error: $PACKAGE_JSON has '$json_before', not '$current'" >&2; ready=false; }
[[ "$lock_before" == "$current $current" ]] || { echo "Error: $PACKAGE_LOCK has '$lock_before', not '$current $current'" >&2; ready=false; }
[[ ! -e "$REPO_DIR/docs/api/${next}" ]] || { echo "Error: docs/api/${next} exists already" >&2; ready=false; }
if ! $ready; then
    echo "Nothing was changed. Align the files with VERSION ($current), then run the script again." >&2
    exit 1
fi

# Update VERSION
echo "$next" > "$VERSION_FILE"

# Update version in frontend/package.json
sed -i "s/\"version\": \"${current}\"/\"version\": \"${next}\"/" "$PACKAGE_JSON"

# Update the version of the root package in frontend/package-lock.json: the top field and
# packages[""]. The versions of the dependencies do not change, also if they are equal to $current.
python3 - "$PACKAGE_LOCK" "$current" "$next" <<'PY'
import json
import sys

path, current, next_version = sys.argv[1:]
with open(path, encoding="utf-8") as handle:
    text = handle.read()
lock = json.loads(text)
old = f'"version": "{current}"'
new = f'"version": "{next_version}"'
# npm writes the two root fields first: the top "version", then the one in packages[""].
roots = [lock.get("version"), lock.get("packages", {}).get("", {}).get("version")]
text = text.replace(old, new, roots.count(current))
with open(path, "w", encoding="utf-8") as handle:
    handle.write(text)
PY

# The API documents of each version are in docs/api/<version>/ (tests/unit-tests/test_docs_version.py).
# The folder of the current version stays as it is: it documents the released version. The new
# folder gets a copy of the two documents with the new version in their names, and a
# changelog-api.md to fill during the development. Then each reference names the new folder.
# CHANGELOG.md and docs/<N>.x/ are not changed: they name the documents of their time.
src="docs/api/${current}"
dst="docs/api/${next}"
if [[ -d "$REPO_DIR/$src" ]]; then
    mkdir -p "$REPO_DIR/$dst"
    for doc in api api-client-guide; do
        cp "$REPO_DIR/$src/${doc}-${current}.md" "$REPO_DIR/$dst/${doc}-${next}.md"
    done
fi
current_re="${current//./\\.}"
replace_refs() {
    sed -i -E \
        -e "s#(^|[^[:alnum:]_-])api/${current_re}/#\1api/${next}/#g" \
        -e "s/(^|[^[:alnum:]_-])(api|api-client-guide)-${current_re}\.md/\1\2-${next}.md/g" \
        "$1"
}
# `|| true`: with pipefail, a grep that finds no reference must not end the script.
{ git -C "$REPO_DIR" grep -lE "(api/${current_re}/|(api|api-client-guide)-${current_re}\.md)" \
    -- ':!CHANGELOG.md' ':!docs/api/' ':(exclude,glob)docs/*.x/**' || true; } \
    | while read -r file; do replace_refs "$REPO_DIR/$file"; done
if [[ -d "$REPO_DIR/$dst" ]]; then
    for doc in api api-client-guide; do
        replace_refs "$REPO_DIR/$dst/${doc}-${next}.md"
    done
    # The title of the guide names its version.
    sed -i -E "1s/^# API client guide \(.*\)$/# API client guide (${next})/" \
        "$REPO_DIR/$dst/api-client-guide-${next}.md"
    cat > "$REPO_DIR/$dst/changelog-api.md" <<EOF
# Changes of the API in ${next}

This document is for the developers of the API clients. It tells each difference of the API
between ${current} and ${next}: what changes, the effect on an API client, and what to do. Read it
first. Then read the sections of the [API reference](api-${next}.md) and of the
[API client guide](api-client-guide-${next}.md) that it links.

The documents of ${current} are in [../${current}/](../${current}/).

## 1. Summary

No change of the API.

## 2. Changes of the contract

None.

## 3. Changes of the behavior

None.

## 4. What to do in an API client

Nothing.
EOF
    git -C "$REPO_DIR" add "$dst"
fi

version_file_value=$(tr -d '[:space:]' < "$VERSION_FILE")
frontend_version=$(sed -n 's/.*"version": "\([^"]*\)".*/\1/p' "$PACKAGE_JSON" | head -n 1)
lock_versions=$(python3 -c 'import json, sys; lock = json.load(open(sys.argv[1])); print(lock.get("version"), lock["packages"][""].get("version"))' "$PACKAGE_LOCK")

# Stop if a file does not have the new version: "Aligned versions" must be true.
failed=false
[[ "$version_file_value" == "$next" ]] || { echo "Error: VERSION has '$version_file_value', not '$next'" >&2; failed=true; }
[[ "$frontend_version" == "$next" ]] || { echo "Error: $PACKAGE_JSON has '$frontend_version', not '$next'" >&2; failed=true; }
[[ "$lock_versions" == "$next $next" ]] || { echo "Error: $PACKAGE_LOCK has '$lock_versions', not '$next $next'" >&2; failed=true; }
if $failed; then
    exit 1
fi

echo ""
echo "Version updated: $current → $next"
echo "  - $VERSION_FILE"
echo "  - $PACKAGE_JSON"
echo "  - $PACKAGE_LOCK"
echo ""
echo "Aligned versions:"
echo "  VERSION: $version_file_value"
echo "  frontend/package.json: $frontend_version"
echo "  frontend/package-lock.json: ${lock_versions%% *}"
echo ""
echo "Remember to update CHANGELOG.md before committing!"
