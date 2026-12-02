# CI and Releases: Proposals (ARCH-11 B and C2)

**Priority:** 5.0.0 (with [ci.md](ci.md))  
**Status:** PROPOSED (examine each item again: do not copy them as they are)  
**Estimated Effort:** small for each item  

## Description

A deleted branch had these proposals for the CI and the releases. The files are examples in this
folder (see [ci.md](ci.md)). Decide each item one at a time, when the CI is defined again.

The old `ci.yml` (removed on 2026-11-28, now an example in [ci.md](ci.md)) had two jobs, on each pull
request and on `main`:

- **backend** (Python 3.12, `requirements-dev.txt`, which includes `requirements.lock`): validation
  of `config.example.yaml`, `make lint`, `make type-check`, `make test-local` (with the coverage
  report in the log), and the export of the API documentation (`scripts/export_api_docs.py`) as the
  artifact `wi-lab-api-docs-<sha>` (kept 90 days, the GitHub default).
- **frontend** (Node 20): `npm ci` and `npm run build:prod`. The specs (`make frontend-test`) did
  not run.

There were no release workflows.

## Proposals

| # | Proposal | What changes | Cost and dependencies |
|---|---|---|---|
| B1 | **Summary of the run** (`scripts/ci_summary.py`, with its tests): passed and failed tests (from `--junitxml`) and the coverage, in Markdown, on the page of the run (`$GITHUB_STEP_SUMMARY`), not in the log only. | Backend job: `pytest --junitxml=junit.xml`, then `ci_summary.py junit` and `coverage report --format=markdown`. Frontend job: the same for the specs. | Small. Move the script with its tests. For the frontend, the specs must first write a results file (today Node `--test` writes TAP: use `--test-reporter=junit`). |
| B2 | **Cleanup of the pull request runs** (`scripts/cleanup_pr_runs.py`): at each run of a pull request, it keeps the 3 most recent runs of that pull request and deletes the others with their artifacts. Never the runs of `main`, of the releases, or manual runs. No cron. | A new job `cleanup-runs` after the others, only on `pull_request` of the same repository, with `permissions: actions: write`. | Small. Necessary only if the pull requests collect many runs (artifact space). |
| B3 | **API documentation in the releases** (`release-docs.yml`): when a GitHub release is published, it attaches `wi-lab-api-docs-<version>.zip` (`openapi.json`, `swagger.html`, `redoc.html`, which open without a server). It can also start by hand (`workflow_dispatch`). In the CI, the artifact gets the version in its name. | A new workflow with `permissions: contents: write`. In the CI, only the name of the artifact changes. | Small. Do it with C2 if `swagger.html` must open without the server. |
| B4 | **Frontend in the CI:** specs and the build of the container. | Frontend job: `make frontend-test` (today only the build). With the new frontend ([../frontend/docker-container.md](../frontend/docker-container.md)): build the image on each pull request, publish it on `ghcr.io` at each tag. | The specs immediately (some minutes of Docker more). The image needs the container of the new frontend. |
| C2 | **`swagger.html` that opens without a server:** the export resolves the schema references. | `scripts/export_api_docs.py` is replaced by the version of the other branch. | Small. |
