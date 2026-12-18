# RV-21b: `README.md` in ASD-STE100

**Release:** 4.2.0  
**Type:** correction of a document (found by the review of 2026-12-01; decision of the user
2026-12-18). The frontend documents are in [RV-21a](rv-21a-frontend-documents.md).  
**File:** [README.md](../../../README.md)

## What changed

The text of `README.md` obeys ASD-STE100 and the fixed terms of the project ("antenna", "access
point", "reservation", "client", "API client"). The structure and the sections did not change.

- **The first paragraph and the use cases** keep their tone of presentation (decision of the user).
  Only the terms changed: "antenna" and "access point" for "WiFi adapter", "WiFi interface" and
  "AP".
- **The other sections** have short sentences, the active voice, and lists or tables for the
  options. Examples: the values of `log_level` are a table; the exceptions to "each setting is
  necessary" are a list.
- **The comments in the code blocks** use the fixed terms. The commands, the configuration sample
  and the request bodies did not change.
- **Repeated content removed.** The paragraph about the discovery thread (scan intervals, removal
  of an antenna that goes away, effect of `config.yaml` changes) is now one sentence with a link
  to [architecture.md, Discovery service](../../architecture.md#discovery-service). The checks
  before a commit link [readme-dev.md](../../readme-dev.md#before-a-commit).
- **A wrong fact corrected.** "Troubleshooting" named the scripts of `diagnostics/troubleshooting/`.
  [FS-24](fs-24-outdated-tools.md) removed them.

## Why

The README is the first document that a new user reads. The rule of the project asks for STE in
each document. The review counted about 25 lines with wrong terms and sentences of 50 to more than
100 words.
