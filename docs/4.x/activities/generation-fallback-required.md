# GEN-FALLBACK: `radio.enable_generation_fallback` Is Required

**Release:** 4.1.0  
**Type:** breaking change of the API  

## What changed

The create body of an access point (`POST /access-point/{reservation_id}`) requires
`radio.enable_generation_fallback`. A body without it answers `422` with the message
`radio.enable_generation_fallback: Field required`.

The web UI already sent the field.

## Why

Decision of the user: the API client must select this value explicitly. It changes which clients
can connect, thus a default that the API client does not see is not correct.

## Where the details are

- The field and its values: [api-4.1.0.md, `create_access_point`](../../api-4.1.0.md#create_access_point).
