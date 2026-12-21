# API-MD: Reference of the API Inputs and Answers

**Release:** 4.1.0  
**Type:** documentation  

## What changed

[docs/api/4.1.1/api-4.1.1.md](../../api/4.1.1/api-4.1.1.md) has one section for each operation, with two tables:

- The inputs: field, location, type and values, required, default and rules.
- The fields of the successful answer (`200` or `202`): field, type and values, and meaning. If two
  operations give the same object, the second section links the first one.

A unit test (`test_api_md.py`) compares the two tables with the OpenAPI schema. For an input: the
sections, the location, the requirement, the default, the values and the limits. For an answer:
each field, the type, the values, the limits and `null`. A change of an input or of a field of an
answer that does not update `docs/api/4.1.1/api-4.1.1.md` fails the test.

## Why

A developer of an API client asked for one table for each operation, to know exactly each input.
Then the answers were only in Swagger: an operation without inputs, such as `get_status`, had an
empty section. Now the document shows each operation completely.
