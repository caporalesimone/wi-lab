# EXAMPLES: Complete Examples

**Release:** 4.1.0  
**Type:** documentation  

## What changed

Each request example in Swagger and in the documents shows every field, also the optional ones
(with `null` or the default value). Each response example shows every field that the server sends.

- A unit test (`test_swagger_examples_complete.py`) examines each example of the OpenAPI schema.
- The server keeps the `null` values in the request and response examples of Swagger (FastAPI
  removed them before).

## Why

When an example shows all the fields, the API client sees which data it can send.
