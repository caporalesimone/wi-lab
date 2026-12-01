# Reliability: Precheck Commands and Cleanup of `/tmp` (FS-23a)

**Priority:** 4.1.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour  

**Confidence:** Confirmed (examined in the code on 2026-12-01)

This activity has the parts of [FS-23](fs-23-unconfirmed-cases.md) that need no test on the machine
and no decision of the user.

| # | Problem | Correction |
|---|---|---|
| 1 | The precheck (`wilab/precheck.py`) does not examine the commands `sysctl` and `kill` (procps). They are always on Ubuntu Server, but the service uses them. | Add `sysctl` and `kill` to the list of the necessary commands. |
| 2 | `_remove_files` in `wilab/runtime_cleanup.py` examines `is_symlink()` for each item in a runtime directory, but not for the runtime directory. `is_dir()` follows a symbolic link, and root deletes the items of the target. | If the runtime directory is a symbolic link, do not delete its items, and write a warning. Add a unit test. |
