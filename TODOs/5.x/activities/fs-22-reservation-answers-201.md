# API: `POST /reservations` Answers `201`, Not `200` (FS-22)

**Priority:** 5.0.0  
**Status:** NOT STARTED  
**Estimated Effort:** ~1 hour, plus the migration chapter  
**Severity:** Low · **Confidence:** Confirmed  

## Description

`POST /reservations` ([wilab/api/routes/reservation.py](../../../wilab/api/routes/reservation.py))
makes a resource and answers `200`. The create of the access point answers `202`. In the series 4
the answer stays `200`: the documents, the web UI and the tests use it.

## How to correct it

In 5.0.0, answer `201`. Write the change in the migration chapter.

## Breaking Changes

- Yes: a status code changes.
