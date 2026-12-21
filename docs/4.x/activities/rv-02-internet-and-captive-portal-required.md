# RV-02: `internet` and `captive_portal` Are Required in the Create Body

**Release:** 4.1.0  
**Type:** breaking change of the API (found by the review of 2026-12-01)  

## What changed

The create body of an access point (`POST /access-point/{reservation_id}`) requires these four
fields:

| Field | Values |
|---|---|
| `internet` | an object |
| `internet.enabled` | `true` or `false` |
| `captive_portal` | an object |
| `captive_portal.enabled` | `true` or `false` |

A body without one of them answers `422`. The answer is also `422` if one of them is `null`.
The message starts with the path of the field, for example `internet: Field required`.

The server setting `internet_enabled_by_default` is removed from `config.yaml`. The server
ignores the key if it is still in the file.

The web UI already sent the two fields with `true` or `false`.

## Why

The API reference told that `null` was the default of the two objects, but the server refused
`null`. Thus an API client that obeyed the documents got `422`.

The API client must select the two values explicitly. They change what the clients of the access
point can reach. A default that the API client does not see is not correct, and a default that
comes from the server configuration is different on each server.

## Where the details are

- The fields and their values: [api-4.1.1.md, `create_access_point`](../../api/4.1.1/api-4.1.1.md#create_access_point).
