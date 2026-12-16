# RV-24: Small Points of the CHANGELOG and of the README

**Release:** 4.1.0  
**Type:** correction of the documents (found by the review of 2026-12-01)  

## What changed

- `CHANGELOG.md`, sections of 4.0.1 and 4.0.0: three links went to
  `docs/ap-creation-procedure.md`. The release 4.1.0 removed that document, because the API client
  guide replaced it. The three names are now code text, not links.
- `CHANGELOG.md`, section of 4.1.0: the line of `radio.enable_generation_fallback` does not tell
  the error code. The details of the API are in [the API reference](../../api/4.1.1/api-4.1.1.md).
- `README.md`: the sentence about the folder of the open work is removed.

The code does not change.

## Why

- A link to a removed document is a broken link. The released sections keep the old name, because
  they tell the history.
- The CHANGELOG does not contain the details of the API.
- The documents do not refer to the folder of the open work: its files can change or disappear at
  any time.
