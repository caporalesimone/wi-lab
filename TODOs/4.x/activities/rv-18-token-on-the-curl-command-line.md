# Installer: The Token Is on the `curl` Command Line (RV-18)

**Priority:** 4.6.0  
**Status:** DECIDED by the user on 2026-12-17 (option A). Do it without other questions.  
**Estimated Effort:** ~30 minutes  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `install/03-tests/03-api-health.sh` (line 41)

## What the review found

The stage runs `curl ... -H "Authorization: Bearer $TOKEN" ...`. Each user of the host can read
the arguments of a process with `ps` while it runs (some seconds, repeated).

The review already removed the print of the token in `04-verify.sh`.

## Why it is important

The rule of the project is "never print a token". On a host with one administrator the risk is small.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Give the header to `curl` from a file or from standard input (`-H @file`, or `--config -`). | The token is not in the arguments. |
| B | Keep the code. | No change. |

## Recommendation

Option A.

## Decision of the user (2026-12-17)

Option A. The installation is on a machine that is not exposed, in a controlled test network: there
is no real security risk. Do it because the work is small.
