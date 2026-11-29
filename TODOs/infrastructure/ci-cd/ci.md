# Feature: CI and Release Workflows

**Priority:** 5.0.0 (preparatory work, to define again)  
**Status:** NOT STARTED  
**Estimated Effort:** to define  

## Description

The repository has no CI. Until 2026-11-28, `.github/workflows/ci.yml` ran the backend checks and
the frontend build. It used Python 3.12, while the server uses Python 3.14. The file was first
commented out, then removed, because GitHub still started a run for it.

Define the CI again in 5.0.0, before the other work of that version. The release plan is in
`Fable-Notes.md` (row "CI" of the 5.0.0 table). The proposals collected so far are block B and C2
of ARCH-11 in `Fable-Notes.md`. Their files are in this folder (see below).

Until then, do the checks by hand before each commit:

```bash
make test-local-quick && make lint && make type-check
```

## Known Problems of the Old Workflow

- It uses Python 3.12. The server and every local check use Python 3.14.
- The frontend specs (`make frontend-test`) do not run.
- There is no release workflow. The releases do not attach the API documentation.

## Tasks

- [ ] Select the Python version of the server (3.14) and the Node version of the frontend.
- [ ] Run `make test-local`, `make lint`, `make type-check` and the check of `config.example.yaml`.
- [ ] Run the frontend specs (`make frontend-test`) and the production build.
- [ ] Attach the offline API documentation (`scripts/export_api_docs.py`) to each GitHub release.
- [ ] Add a unit test that makes sure the workflow runs the same checks as `CLAUDE.md`.

## Files from the Branch `feature/device-capabilities`

The branch `feature/device-capabilities` had more CI work than this branch. Its files are in this
folder **only as documentation**. They are copied as-is from the last commit of that branch
(`d794cfd`), with no change. They do not run:

- GitHub runs only the workflows in `.github/workflows/`.
- `pytest`, `ruff` and `mypy` do not read `TODOs/`.

Do not change these files: they record what the other branch did. If 5.0.0 uses one of them,
copy it to its real place and adapt the copy. ARCH-11 in `Fable-Notes.md` gives the decision on
each item.

| File | Real place | What it does | ARCH-11 |
|---|---|---|---|
| `workflows/ci.yml` | `.github/workflows/ci.yml` | The CI of the other branch: backend job (tests with `--junitxml`, coverage, API docs artifact), frontend job, and a job that removes old runs of each pull request. | B1, B2, B4 |
| `workflows/release-docs.yml` | `.github/workflows/release-docs.yml` | When a GitHub release is published, it attaches `wi-lab-api-docs-<version>.zip` (`openapi.json`, `swagger.html`, `redoc.html`). You can also start it by hand. | B3 |
| `scripts/ci_summary.py` | `scripts/ci_summary.py` | It writes the test results (JUnit XML) and the coverage as Markdown in the summary page of the run. | B1 |
| `scripts/cleanup_pr_runs.py` | `scripts/cleanup_pr_runs.py` | It keeps the 3 most recent runs of each pull request and deletes the older runs with their artifacts. It never deletes runs of `main`, of releases, or manual runs. It needs `gh` with `actions: write`. | B2 |
| `scripts/export_api_docs.py` | replaces `scripts/export_api_docs.py` | The version of the other branch. It writes a `swagger.html` that opens without a server: the schema references are already resolved. | C2 |
| `tests/test_ci_summary.py`, `tests/test_cleanup_pr_runs.py`, `tests/test_export_api_docs.py` | `tests/unit-tests/` | The tests of the three scripts. They find the scripts in `../scripts`: change that path when you move them. | B1, B2, C2 |

**Changes that a copy needs in 5.0.0** (the files in this folder stay as they are):

1. Use Python 3.14 (the files use 3.12) and the Node version of the frontend build.
2. The frontend specs now run with the Node test runner (`make frontend-test`), not with Karma.
   The commands `ci_summary.py karma ...` and `ci_summary.py coverage ...` of the frontend job do
   not apply. Make the Node test runner write JUnit XML (`--test-reporter=junit`), then use
   `ci_summary.py junit`.
3. The API paths and the error envelope changed in 4.0.0. Run `scripts/export_api_docs.py` of
   this folder against the current application, then compare its output with the current
   script.
4. The tests of the other branch were in `tests/`. Here the unit tests are in
   `tests/unit-tests/`.

## Example: the Old Workflow

This is the old `.github/workflows/ci.yml` of this branch, as a starting point. Do not copy it without the changes
above.

```yaml
name: CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  backend:
    name: Backend tests, types and API documentation
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: requirements-dev.txt
      - name: Install development dependencies
        run: |
          python -m venv .venv
          .venv/bin/python -m pip install -r requirements-dev.txt
      - name: Validate example configuration
        run: .venv/bin/python main.py --validate-config --config config.example.yaml
      - name: Lint
        run: make lint
      - name: Type check
        run: make type-check
      - name: Test backend (with coverage)
        run: make test-local
      - name: Build offline API documentation
        run: .venv/bin/python scripts/export_api_docs.py --out api-docs
      - name: Upload API documentation
        uses: actions/upload-artifact@v4
        with:
          name: wi-lab-api-docs-${{ github.sha }}
          path: api-docs/wi-lab-api-docs-*.zip
          if-no-files-found: error

  frontend:
    name: Frontend production build
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npm run build:prod
```
