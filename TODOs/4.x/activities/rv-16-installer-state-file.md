# Installer: The State File in `/tmp` and Its Helpers That Nobody Calls (RV-16)

**Priority:** 4.6.0  
**Status:** DECIDED by the user on 2026-12-17 (option B). Do it without other questions.  
**Estimated Effort:** A: ~30 minutes. B: ~2 hours  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `install/common.sh` (lines 32, 75, 83 to 118), `docs/readme-dev.md` (chapter "Setup State Contract")

## What the review found

`install/common.sh` uses the fixed name `/tmp/wilab-setup-state.env`, with a temporary file
`....tmp.$$`. Root writes it. This is the pattern that `wilab/paths.py` refuses for the runtime
files (STAB-2).

On this host `fs.protected_symlinks=1` and `fs.protected_regular=2`: a local user can only make
the installer fail, not send the write to a different file.

Nothing reads the file. `state_get` and `state_has` (the second uses `eval`) have no caller.
`docs/readme-dev.md` documents the file as a contract for other programs.

## Why it is important

A root write to a fixed name in `/tmp`, for a file that nobody uses.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Move the file to `/run`, and remove `state_get` and `state_has`. | The safe location. The contract stays. |
| B | Remove the state mechanism (`state_set` in each stage) and its chapter in `readme-dev.md`. | Less code. The contract goes away: make sure that no external tool reads the file. |
| C | Only remove `state_get` and `state_has`. | The smallest change. |

## Recommendation

Option A, or option B if no external tool uses the file.

## Decision of the user (2026-12-17)

Option B: remove the state mechanism (`state_set` in each stage, `state_get`, `state_has`) and its
chapter in `docs/readme-dev.md`. No external tool reads the file: Wi-Lab installs on a clean
machine without other tools.
