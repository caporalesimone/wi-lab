# FS-23a: Precheck Commands and Cleanup of `/tmp`

**Release:** 4.1.0  
**Type:** correction (reliability)  

## What changed

| # | Before | Now |
|---|---|---|
| 1 | The precheck and the installer did not examine `sysctl` and `kill`. The service uses them. | `REQUIRED_COMMANDS` in `wilab/precheck.py` and `REQUIRED_CMDS` in `install/01-preconditions/04-tools.sh` have `sysctl` and `kill` (package `procps`). A test finds each command that `wilab/` runs and examines that the precheck has it. |
| 2 | At the start, `_remove_files` in `wilab/runtime_cleanup.py` examined `is_symlink()` for each item in a runtime directory, but not for the directory. `is_dir()` follows a symbolic link. | If a runtime directory is a symbolic link, the cleanup does not empty its target, removes the link and writes a warning. |

The precheck findings and the cleanup at the start are in
[architecture.md](../../architecture.md).

## Why

1. A missing command must stop the service at the start, with a clear message, not fail later
   during a create.
2. The old directories `/tmp/wilab-*` are in `/tmp`, where each user can write. A link there
   could make root delete the files of a different directory.
