# Documents: The Swagger Texts and Some Documents Are Not in STE (RV-22)

**Priority:** 4.8.0  
**Status:** DECISION OF THE USER (found by the review of 2026-12-01). Done in 4.2.0 (2026-12-17), without a decision: the example of `GET /status` in the API client guide shows each field of `checks`, and the example of `tx_power` shows `reported_dbm: 3.0`.  
**Estimated Effort:** Swagger: ~1 day. Other documents: ~3 hours  

**Severity:** Low · **Confidence:** Confirmed (counts from searches, not from a read of each sentence) · **Files:** `wilab/api/routes/*.py` (docstrings, descriptions), `wilab/models.py` (Field descriptions), `docs/e2e-testing.md`, `docs/readme-dev.md`, `docs/unit-testing.md`, `docs/networking.md`

## What the review found

The guide, the API reference and `error-codes.md` are near STE. The Swagger texts are not.
Approximate counts in the Swagger sources (they include some code comments):

| Problem | Lines |
|---|---|
| "AP" | 60 |
| "network" for the access point | 40 |
| "client" for the API client (also each column "Client action") | 31 |
| "may", "should", "would" | 21 |
| Passive forms | 37 |
| "adapter" | 8 |

The worst texts: the docstring of `GET /status` (`routes/status.py` lines 150 to 211), of the
create (`routes/network.py` lines 406 to 490), of the release-all
(`routes/reservation.py` lines 297 to 304), and of the three antenna operations
(`routes/antennas.py`).

Other documents:

- `docs/api/4.2.0/api-client-guide-4.2.0.md`: 17 sentences with more than 25 words (the worst: lines near
  1391, 1205 and 532); "client logic" and "generated client" for the API client; the two wrong
  examples (`checks`, `reported_dbm`) are corrected.
- `docs/e2e-testing.md`: about 25 problems (the passive with a known agent, "radio" for the
  antenna, table cells of 60 to 90 words).
- `docs/readme-dev.md`: about 10 (headings with "-ing", "(Phase 1)" in a heading, "USB devices").
- `docs/unit-testing.md`: about 8. `docs/networking.md`: about 6, all in code comments.
- `docs/error-codes.md`: the column "Client action", 3 long sentences.

## Why it is important

The rule of the project asks for STE in each document and in the texts of the API. The Swagger texts are what an API client developer reads first.

## Options

| Option | Change | Effect |
|---|---|---|
| A | One pass on the Swagger texts, operation by operation, with the contract snapshot as the guard (texts do not count in it). Then one pass on each document. | All the texts obey the rule. A large diff of texts. |
| B | Correct only the wrong terms (AP, network, adapter, client) with a careful search; leave the sentence structure. | The fixed terms are obeyed. Long and passive sentences stay. |
| C | Do it together with the Swagger rewrite of a later release. | No work now. |

## Recommendation

Option A for Swagger, in 2 or 3 commits (one for each group of operations).
