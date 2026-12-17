# RV-19: `make lint` Enforces the Rules of `print` and of the Type Hints

**Release:** 4.2.0  
**Type:** cleanup (found by the review of 2026-12-01; option A, decision of the user 2026-12-17)  
**Files:** [pyproject.toml](../../../pyproject.toml), [Makefile](../../../Makefile), [CLAUDE.md](../../../CLAUDE.md), [docs/readme-dev.md](../../readme-dev.md)

## What changed

No check enforced the rules "no `print`: use `logging`" and "type hints on every function". The
review found about 35 functions without type hints.

| Item | Change |
|---|---|
| ruff | `T20` (no `print`) and `ANN` (type hints) are in `select`. `ANN401` (`Any`) is permitted. |
| Exceptions | `print` in `main.py` and `scripts/` (command-line output), and in the e2e and long-run tests (reports for the person who runs them with `-s`). The tests are not under `ANN`. `wilab/` has no exception. One function of `wilab/models.py` has `# noqa: ANN202`: pydantic would use its return annotation as the JSON schema. |
| mypy | `make type-check` also examines `main.py` and `scripts/` (a separate run: a unit test imports `scripts.export_api_docs`). |
| Rules | The exception for command-line output is in `CLAUDE.md` and in `docs/readme-dev.md`. |

## Tests

`tests/unit-tests/test_logging_rules.py`: `pyproject.toml` selects `T20` and `ANN`, `wilab/` has no
exception, and the Makefile examines `main.py` and `scripts/`.
