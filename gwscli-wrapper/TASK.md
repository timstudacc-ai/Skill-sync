# GWSCLI Wrapper Skill: Task Brief

## Long-term goal

Create a skill backed by a Python wrapper that lets an agent safely read and write Google Workspace data without needing to know `gwscli` command syntax. Develop these capabilities in separate stages:

1. Read Google Docs and Sheets and convert their content to Markdown without reproducing visual formatting.
2. Read Google Docs and Sheets while preserving formatting where the user needs it. The representation and parser design for this mode are still open.
3. Write Google Docs with strict, user-specified formatting requirements.

## Current stage

Implement the first read-only capability in increments. The current increment supports Google Docs and Google Sheets: accept a resource ID, invoke the corresponding read-only `gwscli` command from Python, parse its JSON response, and return useful Markdown while ignoring visual styling. Do not invoke write operations or design the formatting-aware reader/writer beyond recording them as future stages.

## Acceptance criteria for this stage

- Provide Python APIs and a CLI for reading Google Docs and Sheets by ID, using an argument array and `shell=False`; dispatch the parser with `--document-type`.
- Parse current tabbed Docs responses and legacy body responses, preserving paragraph order, lists, and tables while ignoring style metadata.
- Parse ranged Sheets values and full-grid spreadsheet responses, preserving tab/row order and emitting Markdown tables while ignoring formatting metadata.
- Report missing CLI, command failures, authentication/access errors, timeouts, invalid JSON, and unsupported response shapes clearly; never start authentication automatically.
- Validate parser behavior with offline tests and read-only live smoke tests using the supplied Docs and Sheets IDs when available.
- Keep all write and formatting-aware capabilities out of this increment.

The first-stage Docs and Sheets capability is implemented in separate parser modules, with the CLI acting as the dispatcher.

## References supplied by the user

- Google Doc: `AL: Report_(Vert)`
- Google Sheet: `AL: Tymofij Frolov_MQTT weather station test results_23 Oct 2026`

The Doc title is not unique in Drive; select the intended copy by file ID or other distinguishing context before relying on its contents. The Sheet title resolved to one matching spreadsheet during this investigation.

## Later stages

- Define and implement a formatting-aware Docs/Sheets reader as a separately scoped capability.
- Define and implement Google Docs writing with strict formatting rules, including explicit confirmation and validation behavior.
- Add skill evaluation prompts and review outputs when the first skill draft and its expected behavior are agreed.
