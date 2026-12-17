# Documents: `README.md` and the Frontend Documents Are Not Up to Date and Not in STE (RV-21)

**Priority:** 4.8.0 (the `README.md` part)  
**Status:** Frontend part done in 4.2.0 (2026-12-17). The rewrite of `README.md` in STE stays open: the user did not decide yet which parts to keep.  
**Estimated Effort:** README: ~4 hours. Frontend documents: ~2 hours  

**Severity:** Medium · **Confidence:** Confirmed · **Files:** `README.md`, `frontend/README.md`, `frontend/SETUP.md`

## What the review found

**`README.md`.** The review corrected its facts (the configuration sample, Docker, the list of
make targets). The text is not in ASD-STE100: about 25 lines use "adapter", "device", "AP",
"network" and "radio" for the antenna and the access point. The worst sentences: line 3 (58
words, "spin up"), lines 32 to 36 (50 words), line 130 (more than 100 words, "has been gone"),
"is running", "will autostart". The paragraph about the discovery repeats `architecture.md`.

**`frontend/README.md`.**

- Lines 45 to 52 and 92 to 94: the example has `apiUrl: 'http://localhost:8080/api/v1'` and
  `authToken`. The real file has `apiUrl: '/api/v2'` and no token: the login dialog keeps the
  token in `localStorage`.
- Lines 23 to 25: "`409 / 1001` ... the dashboard automatically retries". The code 1001 is not
  answered since 4.0.0.
- Lines 26 to 32: "`500 / 1003`" is wrong: 1003 is a `503`, and an invalidated reservation is a
  `404`.
- Lines 13 to 16 and 71 to 88: the build with Node 18, a global Angular CLI and nginx is not the
  real one (Docker `node:20-alpine`, `make build-frontend`, FastAPI serves the files).

**`frontend/SETUP.md`** is in Italian and has the same old build. The rule of the project:
everything in the repository is in English.

## Why it is important

The README is the first document that a new user reads. The frontend documents give wrong instructions.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Write `README.md` again in STE: keep the structure, link `architecture.md` for the discovery. Reduce `frontend/README.md` to what is true (the real `environment` file, `make build-frontend`) with links to the API client guide. Remove `frontend/SETUP.md` or translate it. | All the documents obey the rules. |
| B | Correct only the wrong facts of the frontend documents; leave the README text. | Less work. The README stays out of STE. |

## Recommendation

Option A. Tell which parts of the README you want to keep as they are (for example the first paragraph).

## Decision of the user (2026-12-17)

For the frontend documents: correct the wrong facts of `frontend/README.md` (the real `environment`
file, `make build-frontend`, links to the API client guide) and remove `frontend/SETUP.md`. The
part of `README.md` (rewrite in STE) is not decided yet.
