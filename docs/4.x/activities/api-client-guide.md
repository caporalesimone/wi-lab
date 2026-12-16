# API-GUIDE: One API Client Guide, with the Version in the File Name

**Release:** 4.1.0  
**Type:** documentation  

## What changed

- [The API client guide](../../api/4.1.1/api-client-guide-4.1.1.md) replaces two documents:
  `docs/ap-creation-procedure.md` and `docs/api-getting-started-4.0.1.md`. Part A is the simple
  path for a simple API client. Part B has all the rules. Each answer table, each rule for a lost
  answer and each table of times is in the guide one time only.
- The API reference is [`docs/api/4.1.1/api-4.1.1.md`](../../api/4.1.1/api-4.1.1.md). It is new in 4.1.0.
- The file names of the two documents contain the version of the file `VERSION`.
  `scripts/update_version.sh` renames the two files and updates each reference to them.
  `test_docs_version.py` makes sure that the files exist for the current version only, and that
  each reference names the current version.
- Section 8.10 of the guide tells how an API client moves one time to a different antenna after
  `start_failed`: it reserves the second antenna before it releases the first, and only for the
  `error.stage` values that can depend on the antenna.

## Why

The procedure and the getting started guide had the same answer tables, the same rules for a lost
answer and the same times. A change of a retry rule had to be made in two documents. The version in
the file name tells the reader to which release the API documents apply.
