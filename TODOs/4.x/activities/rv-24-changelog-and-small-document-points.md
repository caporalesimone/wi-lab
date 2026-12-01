# Documents: Small Points of the CHANGELOG and of the README (RV-24)

**Priority:** 4.1.1  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01)  
**Estimated Effort:** ~30 minutes  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `CHANGELOG.md` (lines near 18, 62, 206, 253), `README.md` (line near 240), `docs/4.x/activities/fs-25-route-check-timeout.md`, `docs/4.x/activities/api-11-idempotency-key.md`

## What the review found

- `CHANGELOG.md`, sections of 4.0.1 and 4.0.0: three links go to the document of the creation
  procedure in `docs/`, which 4.1.0 removed (the guide replaced it). `test_docs_version.py` permits old names in the released sections (they
  tell history), but the links are broken.
- `CHANGELOG.md`, section 4.1.0, the line of the breaking change: "A body without it answers
  `422`." The rule of the changelog tells: no API details there.
- `README.md`: "Planned features and ideas are tracked in the `TODOs/` folder." The rule tells:
  never refer to a file in `TODOs/`. This sentence names the folder, not a file.
- `docs/4.x/activities/fs-25-route-check-timeout.md` has a chapter "What occurred", which the
  other activity files do not have.
- `docs/4.x/activities/api-11-idempotency-key.md` lines 19 to 20 tell about a defect of the old
  documents.

## Why it is important

Each point is small. They are here because the correct answer depends on how strict you want the rules.

## Options

| Option | Change | Effect |
|---|---|---|
| A | CHANGELOG: change the three links to code text (no link). Remove the `422` sentence. README: remove the sentence about `TODOs/`. Activities: keep "What occurred" (it is the context of the correction). | The rules are obeyed to the letter. |
| B | Keep all. | No change. |

## Recommendation

Option A.
