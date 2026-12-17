# Code Rules: `print` in the CLI, and Rules That No Check Enforces (RV-19)

**Priority:** 4.6.0  
**Status:** DECIDED by the user on 2026-12-17 (option A). Do it without other questions.  
**Estimated Effort:** ~2 hours  

**Severity:** Low · **Confidence:** Confirmed · **Files:** `main.py` (lines 78 to 129), `scripts/export_api_docs.py` (line 104), `Makefile` (`type-check`), `pyproject.toml`

## What the review found

- `main.py` uses `print` for the output of `--validate-config` and `--reload-drivers`.
  `scripts/export_api_docs.py` uses it one time. The rule of the project is "No `print`: use
  `logging`". For the output of a command-line tool, `print` is the usual solution.
- No lint rule and no test enforce the rule.
- `make type-check` does not examine `main.py` or `scripts/`. `mypy` has no
  `disallow_untyped_defs`. The review added the type hints that were missing (found with
  `ruff --select ANN`), but nothing prevents new functions without them.

## Why it is important

A rule that no check enforces decays. This review found about 35 functions without type hints.

## Options

| Option | Change | Effect |
|---|---|---|
| A | Write the exception for command-line output in the rules. Add the ruff rules `T20` (print) and `ANN` (type hints) with the necessary exceptions for each file. Add `main.py` and `scripts/` to `make type-check`. | The rules are enforced by `make lint`. |
| B | Replace `print` with `sys.stdout.write` and keep the rules as they are. | The rule is obeyed to the letter. No enforcement. |
| C | Keep all as it is. | No change. |

## Recommendation

Option A.

## Decision of the user (2026-12-17)

Option A: write the exception for command-line output in the rules, add the ruff rules `T20` and
`ANN` with the necessary exceptions, add `main.py` and `scripts/` to `make type-check`.
