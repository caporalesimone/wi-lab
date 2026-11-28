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
of ARCH-11 in `Fable-Notes.md`.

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

## Example: the Old Workflow

This is the old `.github/workflows/ci.yml`, as a starting point. Do not copy it without the changes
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
