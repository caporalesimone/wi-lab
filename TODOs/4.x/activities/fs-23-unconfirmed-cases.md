# Reliability: Probable Cases, Not Confirmed (FS-23)

**Priority:** 4.2.0  
**Status:** HYPOTHESIS (reproduce each case first)  
**Estimated Effort:** ~1 day  

**Confidence:** Hypothesis. Reproduce each case before you change the code.

- **Block rules after a failed cleanup at the start** (`nat.py`: `remove_stale_rules` only writes a
  warning). A `wilab-block-<if>` rule that stays blocks a new access point with Internet on, because
  `unblock_internet` stops immediately for an access point that it does not track.
- **Host with IPv6 disabled** (`host_guard.py`, `precheck.py`). The guard uses `ip6tables`, and the
  precheck only examines that the command exists. With `ipv6.disable=1`, each create can fail at the
  stage `host_guard`.
- **Cleanup of old directories in `/tmp`** (`runtime_cleanup.py`). Root deletes inside `/tmp/wilab-*`
  after `is_dir()`, which follows symbolic links. Today only `fs.protected_symlinks=1` gives
  protection. Add `is_symlink()`, or remove the cleanup of old directories.
- **Commands of the precheck** (`precheck.py`): `sysctl` and `kill` are not in the list (procps;
  they are always on Ubuntu Server).
