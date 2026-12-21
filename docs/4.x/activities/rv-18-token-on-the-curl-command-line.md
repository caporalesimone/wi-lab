# RV-18: The Token Is Not on the `curl` Command Line

**Release:** 4.2.0  
**Type:** cleanup (found by the review of 2026-12-01; option A, decision of the user 2026-12-17)  
**File:** [install/03-tests/03-api-health.sh](../../../install/03-tests/03-api-health.sh)

## What changed

The API test of the installer ran `curl ... -H "Authorization: Bearer $TOKEN" ...`. Each user of
the host can read the arguments of a process with `ps` while it runs.

Now the shell builtin `printf` writes the header to the standard input of `curl`, and `curl` reads
it with `-H @-`. No process has the token in its arguments.

## Why

The rule of the project is "never print a token". The machine is not exposed and is in a controlled
test network, thus the risk was small. The user decided to do it because the work is small.

## Tests

`tests/unit-tests/test_installer_api_health.py`: a wrapper of `curl` records its arguments; the
token is not in them, and the server still gets it. The test fails on the code of 4.1.1.
