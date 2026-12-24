# Adding New Functionality to gwscli-wrapper

Use this workflow when you add a new Docs or Sheets read or write capability
(for example, reading comments from a document or writing code blocks). The
wrapper mirrors the Google Docs JSON returned by `gwscli`; capture the real
payload before designing classes or changing the SKILL contract.

## 1. Capture a real document payload

Start with a concrete document that contains the block you want to support:

- For reading features, create or use a document with the relevant data (for
  example comments or suggestions). Read it with the matching read-only
  command and flag, such as `gwscli docs read_doc --documentId ID
  --commentsIncluded`. Check `gwscli docs read_doc --help` for the exact flag
  rather than guessing.
- For writing features, use a document that already contains the block you
  want to generate (for example a code block). Read it with `gwscli docs
  read_doc --documentId ID` so the response shows how that block is represented
  inside `content.tabs[].documentTab.body.content[]` (or the legacy
  `content.body.content[]`).
- Save the raw JSON response locally for analysis and fixtures. Keep document
  prose private: use placeholders in references and tests instead of real text.
- Confirm that the response actually contains the new structure. If the block is
  absent, the flag is unavailable, or the shape does not match the feature you
  expect, stop and report the gap instead of inventing fields.

## 2. Document the JSON shape

Update `references/gwscli-json-payload.md` with the observed structure of the
new block or annotation data:

- Record the exact keys, nesting, and UTF-16 `startIndex`/`endIndex` spans.
- Note which fields are optional, inherited, or only present when a flag or
  view mode is enabled.
- For writing features, record the corresponding Docs `batchUpdate` request
  types and their `fields` masks.
- State the provenance (date, command, and document ID or an anonymized
  placeholder). Never paste real document prose.

This reference is the contract future agents map from, so keep it faithful to
the captured payload rather than to the Docs API documentation alone.

## 3. Implement the feature in the right layer

### Reading feature (Docs/Sheets JSON to Python or Markdown)

- Add the parser to `src/gwscli_wrapper/reading_docs/`. `documents.py` owns Docs
  body parsing, `sheets.py` owns spreadsheet parsing, and substantial helpers
  such as annotation parsing belong in their own module alongside them.
  Invocation belongs in `reading_docs/common.py` (`GwscliError`,
  `run_gwscli_json`).
- Expose opt-in flags through both the Python API (`read_document`,
  `parse_document`, or the Sheets equivalents) and the CLI in `__main__.py`.
  Output without the new flag must stay unchanged.
- Keep the reading path strictly read-only: invoke only `gwscli docs read_doc`
  or spreadsheet read commands and never add update, create, reply, or resolve
  operations.
- Validate the payload types. When the feature is enabled but its required
  arrays or objects are missing, raise `GwscliError` instead of silently
  returning empty output.
- Preserve source ordering and structure; render only content present in the
  response.

### Writing feature (Python block to Docs batchUpdate requests)

- Add a builder in `src/gwscli_wrapper/building_docs/` (for example
  `code_block_builder.py`) that validates inputs and stores a block dictionary
  in memory. Expose it through the `DocumentBuilder` facade in
  `building_docs/writer_builder.py` as a `document.builder.add_*` method.
- Add a renderer in `src/gwscli_wrapper/rendering_docs/` (for example
  `code_block_renderer.py`) that compiles the stored block into Docs
  `batchUpdate` request objects with explicit field masks. Wire it into
  `DocumentRenderer` in `rendering_docs/writer_renderer.py`.
- If the block exposes formatting options, add immutable value objects in
  `styles.py` rather than passing raw JSON through the public API. Keep defaults
  unchanged so existing documents render byte-for-byte identically.
- Emit direct per-block requests only. Do not modify `namedStyles` or
  `documentStyle` from a block renderer, and do not perform remote writes
  outside `DocumentSession.save()`.
- If the feature introduces a new invariant, add the read-back check to
  `verification_docs/writer_verifier.py` and include it in `document.verify()`.

## 4. Add tests

Tests use `unittest` with local JSON payloads and mocked CLI responses; they
must not require network access.

- Add fixture-based parsing tests for the captured JSON shape in
  `tests/test_docs.py` or `tests/test_sheets.py`.
- Add builder and renderer tests in `tests/test_document_writer.py` and
  relevant style tests, checking the exact emitted requests and preserved
  defaults.
- Cover malformed payloads and missing fields (`GwscliError`), flag-off
  behavior, and CLI flag handling. Model new tests on the existing test files
  such as `tests/test_annotations.py`.

## 5. Update SKILL.md

Update `SKILL.md` with the new public API and CLI options, output format,
limits, and error behavior. Keep the caller contract intact: callers use the
wrapper API and should not construct raw `gwscli` commands or parse JSON
themselves. Link any new reference file from `SKILL.md`.

## Checklist

1. Read a real document containing the target block and record its payload.
2. Document the block shape in `references/gwscli-json-payload.md`.
3. Implement in `reading_docs/` for read features, or in `building_docs/` plus
   `rendering_docs/` for write features, with facade wiring.
4. Add offline tests for parsing, rendering, verification, and error cases.
5. Update `SKILL.md` and link the reference.
