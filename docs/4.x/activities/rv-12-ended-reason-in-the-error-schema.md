# RV-12: The Error Schema Has `ended_reason`

**Release:** 4.1.0  
**Type:** correction of the OpenAPI schema (found by the review of 2026-12-01)  

## What changed

The schema `ErrorDetail` in OpenAPI has the property `ended_reason` (`string` or `null`). Only
the answer `409 / 1014` (`idempotency_key_conflict`) has it.

The answers of the server do not change: `409 / 1014` already had `ended_reason`.

A test makes sure that each field of `detail` in an error example of Swagger is a property of
`ErrorDetail`.

## Why

The answer had the field, but the schema did not list it. Thus an API client that is generated
from OpenAPI did not get the field in its `ErrorDetail` type.

The property has no list of values (`enum`). A new reason of the end of a reservation does not
break a generated API client.

## Where the details are

- The values of `ended_reason`: [error-codes.md, code 1014](../../error-codes.md).
