# API-MD: Reference of the API Inputs

**Release:** 4.1.0  
**Type:** documentation  

## What changed

[docs/api.md](../../api.md) has one section for each operation, with a table of its inputs: field,
location, type and values, required, default and rules.

A unit test (`test_api_md.py`) compares each row with the OpenAPI schema: the sections, the
location, the requirement, the default, the values and the limits. A change of an API input that
does not update `docs/api.md` fails the test.

## Why

A developer of an API client asked for one table for each operation, to know exactly each input.
