# Wi-Lab: project rules

Wi-Lab is a FastAPI service that creates Wi-Fi access points for tests (hostapd, dnsmasq,
iptables, tc) on USB Wi-Fi adapters. It runs as root under systemd on Ubuntu Server.

## Documentation: ASD-STE100 (Simplified Technical English)

Write every document in ASD-STE100 Simplified Technical English. This applies to `docs/`,
`README.md`, `CHANGELOG.md`, `TODOs/`, and the texts of the API that Swagger shows
(descriptions, summaries, examples, error messages).

The rules that matter most:

- **Short sentences.** A maximum of 20 words in a procedure (an instruction), and 25 words in a
  description. One topic for each sentence.
- **One instruction for each sentence**, in the imperative: "Repeat the request." Not "The
  request should be repeated."
- **Active voice.** Use the passive only when the agent is not known or not important.
- **Simple verb tenses:** present, past, future, imperative. No "-ing" forms as verbs
  ("is running" → "runs"), no "has been", no "would", "should", "might". Use "must" for an
  obligation and "can" for a possibility.
- **One word, one meaning. One meaning, one word.** Select one term for each thing and use only
  that term. In Wi-Lab: "antenna" (not "adapter", "device", "dongle", "radio" for the same
  thing), "access point" (not "network" or "AP" for the same thing), "reservation",
  "client" (the Wi-Fi station) and "API client" (the program that calls the API).
- **Approved words.** Prefer the common STE words: "do", "make sure", "start", "stop", "show",
  "use", "obey", "necessary", "sufficient". Do not use "utilize", "perform", "ensure",
  "leverage", "in order to", "via", "e.g.", "i.e.", "etc.".
- **Technical names** (API paths, field names, commands, product names such as hostapd) are
  permitted as they are. Put them in backticks. Do not use a technical name as a verb.
- **Articles and nouns.** Keep the articles ("the", "a"). No noun clusters of more than three
  words: "the stop of the access point", not "access point stop failure state".
- **Warnings and conditions first.** Put the condition before the instruction: "If the answer
  is `503`, repeat the request."
- **Lists and tables** for steps, options and values. Number the steps of a procedure.
- **No contractions**, no idioms, no humour.

## Documentation: content

- A document must agree with the code. Change the document in the same commit as the code.
- Do not repeat content. Each fact has one home document; other documents link to it:
  - API client procedure and retry rules: `docs/api-client-guide-<version>.md`
  - Error codes: `docs/error-codes.md`
  - API reference: Swagger (`/docs`), generated from the code in `wilab/api/`
  - What entered each release, one file for each activity: `docs/4.x/` (later `docs/5.x/`).
  - Inputs of each operation (field, requirement, default, values, rules) and the fields of each
    successful answer (type, values, meaning): `docs/api-<version>.md`. `test_api_md.py` checks it
    against the schema. Other documents link to it.
- **Version in the file name.** `<version>` is the content of `VERSION` (`X.Y.Z`). The API
  reference and the API client guide have it in their file names. `scripts/update_version.sh`
  renames the two files and updates each reference. `test_docs_version.py` checks the names and
  the references.
- Everything in the repository is in English.
- **Never refer to a file in `TODOs/`** from the code, the tests, `docs/`, `README.md`,
  `CHANGELOG.md` or this file: no link, no path, no test that reads it. The files in `TODOs/` are
  volatile: they can change or disappear at any time. A fact that other documents need goes in
  `docs/`. Files in `TODOs/` can refer to each other.
- The open work is in `TODOs/`. Each release series has a folder: a roadmap (a table of the
  releases, then one chapter for each release) and `activities/`, with one file for each activity
  (a subfolder if an activity has more files). The roadmap links each file of `activities/`. A TODO
  that no release plans stays in its folder.
- **A completed activity is not deleted: it moves to `docs/`.** `docs/` has the same structure for
  each series (`docs/4.x/`, later `docs/5.x/`): `<series>-implemented.md` (for example
  `docs/4.x/4.x-implemented.md`) with a table of the releases and one chapter for each release,
  and `activities/` with one file for each activity. It contains only the activities that really
  entered a release, thus it is a structured and documented changelog. In
  the same commit as the code:
  1. Move the file from `TODOs/<series>/activities/` to `docs/<series>/activities/`.
  2. Rewrite it for what entered: what changed and why. Remove the proposals, the open decisions and
     the alternatives that were not selected. Link the home document of each fact (for example
     `docs/api-<version>.md`, `docs/error-codes.md`); do not repeat its content.
  3. Remove its row from the roadmap in `TODOs/`, and add a row to the chapter of its release in
     `docs/<series>/<series>-implemented.md`.
- **Show every field.** Each request body example, in Swagger and in the documents, contains
  every field, also the optional ones (with `null` or the default). Each response example
  contains every field that the server sends. `test_swagger_examples_complete.py` checks
  Swagger. The table of every field of each operation is in `docs/api-<version>.md`.

## Code

- Layers: API routes (`wilab/api/`) → managers (`wilab/wifi/`, `wilab/network/`) → host
  commands. No `subprocess` outside `wilab/network/commands.py`.
- Type hints on every function. No `print`: use `logging`, with `%s` arguments, not f-strings.
- A change is clean: no compatibility aliases for old names.
- Every API operation needs the Bearer token, has an explicit `operation_id`, a `summary`, a
  response schema, and documents each status it can answer. Every error uses the envelope
  `{"detail": {"code", "reason", "message"}}` (`wilab/api/errors.py`).
- **API changes: agree them first.** The API of the series 4 is being stabilized. Before you
  change the API contract (a path, a field, a type, a code, a required input), stop. Tell the user
  what changes and why, and get an explicit agreement. Keep each change small.
- **Strong rule: data that is already in another API.** If the user asks to add data to an API
  operation, and another operation already gives the same data, stop. Tell the user where the
  data is, and get an explicit confirmation before you make a change.
- Every new error code goes in `ApiErrorCode`, in `docs/error-codes.md` and in the error table
  of the Swagger introduction (`API_DESCRIPTION` in `wilab/api/__init__.py`).
- **Strong rule: keep `docs/api-<version>.md` up to date.** Each change to an API input (a new, changed or
  removed operation, parameter, header or body field, or a change of its requirement, default,
  values or rules) updates `docs/api-<version>.md` in the same commit. Each change to a field of a successful
  answer (a new, changed or removed field, or a change of its type, values or meaning) does the
  same. Update the Rules and Meaning columns too: `test_api_md.py` checks the structure, not the
  text.

## Checks

- After each change: `make test-local-quick`, `make lint`, `make type-check`. All must be clean.
  There is no CI until 5.0.0: nothing does these checks for you.
- Add tests for each change.
- **E2E tests** (`tests/e2e-tests`, `tests/long-run`): ask the user first, each time. Run them
  only when the system is idle. They reserve antennas and can disconnect USB devices.
- The service runs from this directory. A change is active only after
  `systemctl restart wi-lab`. Restart only when the journal shows no API activity.

## Changelog and commits

- The open version of `CHANGELOG.md` shows the differences from the last released version
  only. Each fix of a defect that the released version has adds one short line, in the same
  commit. A defect made and corrected during development
  gets no line. Keep each line short and clear. Do not write the details of
  an API change there: they go in Swagger and in `docs/api-client-guide-<version>.md`.
- Use `scripts/update_version.sh` to change the version.
- Never commit `copilot.md`, `config.yaml`, tokens or passwords. Never print a token or a
  password.

## When a task ends

Say what is done, what is not done, and what was not verified.
