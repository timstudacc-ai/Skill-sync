# GWSCLI Read-to-Markdown Parser: Implementation Plan

## Purpose and boundary

Build the Python wrapper behind the first read-only part of the `gwscli-wrapper` skill. The public input is a Google Docs document ID or Google Sheets spreadsheet ID (and optionally a Sheets range). The wrapper invokes `gwscli`, parses its JSON response internally, and returns Markdown without reproducing visual styling. Callers must not need to provide raw JSON or construct CLI commands.

The first read-only Docs-and-Sheets capability is implemented as noted below. Exclude formatting-aware reconstruction (bold, colors, layout, exact typography), all Google Workspace writes, and automatic authentication. Keep the formatting-aware reader and strict Google Docs writer as separate future tasks.

## Implementation status

The implementation is in `gwscli-wrapper/gwscli_wrapper`, with separate `documents.py` and `sheets.py` parser/acquisition modules and `__main__.py` dispatching on `--document-type`. It exposes `parse_document(payload)`, `read_document(document_id)`, `parse_spreadsheet(payload)`, and `read_spreadsheet(spreadsheet_id, range_name=None)`. Run it as `python -m gwscli_wrapper --document-type docs --document-id ID` or `python -m gwscli_wrapper --document-type sheets --document-id ID [--range 'Tab!A1:Z99']`. The CLI writes Markdown to stdout by default or to the requested UTF-8 file and reports the path on stderr. Docs supports tabbed and legacy body responses, paragraphs, bullet markers, tables, table-of-contents content, section breaks, and placeholders for unsupported visible elements. Sheets supports ranged values and full-grid reads, first-row table headers, ragged-row padding, pipe/newline normalization, and formatted/effective/user-entered value fallback.

Validation on 2026-12-04: 20 offline `unittest` cases pass. The supplied spreadsheet ID `1N5zGV5O2bSo-cXCcTEtawmhaBNGpVjDKI_Wt8JYvAfM` passed a read-only full-grid smoke test; the rendered output had a spreadsheet title, one tab heading, and 29 Markdown table lines. Cell contents are not recorded here. The earlier Docs live smoke test returned the title `Hexapod navigation backlog`, two tab headings, two Markdown tables, and two unsupported-element placeholders for document ID `1Zd2FT0jIYc-xY4yFgCowRgK2bsXvd6VWhKbhy52drSo`. The document text itself is not recorded here.

## Investigation results

### Local tooling

- `gwscli` is installed at `/home/user/.local/bin/gwscli`.
- `jq` is available at `/usr/bin/jq` and was used only to inspect responses structurally.
- `gwscli version` completed without printing a version, so the exact installed version could not be verified. The command-specific help and schema operations did work.
- Read-only Drive searches and the two read calls succeeded, so authentication was already available. Do not add login automation to the parser.

### Docs command and response

- Read command: `gwscli docs read_doc --documentId <id>`.
- The output is JSON. The CLI schema describes a wrapper object whose `content` field is an open-ended object; it does not define the nested document fields.
- The live response is wrapped as `.content`. Its document resource had `documentId`, `revisionId`, `title`, and `tabs`.
- The inspected document used the current tabbed form: `.content.tabs[].documentTab.body.content[]`.
- Its body contained 85 structural elements, including paragraphs, tables, a table of contents, and section breaks. Paragraph text appeared in `paragraph.elements[].textRun.content`; paragraph elements also included non-text elements such as horizontal rules.
- Document tabs also carried lists, headers, footers, and inline-object metadata. A plain-content parser should not mistake these style/metadata fields for text.
- The Docs reference title matched multiple Drive files. The structural sample used the latest-modified exact-title copy (modified 2026-11-17), ID `1Rzrj2rZ1ZkQgC4abLeK06I-71hq1Doxd0yGUBvW3Dck`. Other exact-title copies exist, so confirm the intended file before treating sample-specific content as authoritative. No document text is included in this plan.

### Sheets commands and response

Two useful read paths were confirmed:

1. `gwscli sheets get_values --spreadsheetId <id> --range '<Tab>!A1:Z99'`
   - Best input for a simple values-only conversion when the range is known.
   - The response is a direct JSON object with root fields `range` and `values`; unlike `get_spreadsheet`, it is not wrapped in `.content`.
   - `values` is a two-dimensional array. The inspected `Sheet1!A1:H33` response contained 29 rows, with variable row widths from 6 to 8. Trailing empty cells/rows are omitted, so pad rows when rendering a rectangular Markdown table.
   - The command help exposes no value-rendering option. Do not assume it can return raw, unformatted numeric/date values without separately verifying CLI behavior.

2. `gwscli sheets get_spreadsheet --spreadsheetId <id> --includeGridData=true`
   - Best for discovering tabs and obtaining a full spreadsheet grid in one response, subject to API payload size.
   - The response is wrapped as `.content`, containing `spreadsheetId`, `spreadsheetUrl`, `properties`, and `sheets`.
   - Grid content appears under `.content.sheets[].data[].rowData[].values[]`.
   - A live cell object included `effectiveValue`, `formattedValue`, `userEnteredValue`, `effectiveFormat`, and `userEnteredFormat`. For this first mode, consume cell values only and ignore formatting objects. Use `formattedValue` for human-visible cell text when reading the full-grid response; preserve its display semantics without recreating styling.
   - The named spreadsheet resolved uniquely: `AL: Tymofij Frolov_MQTT weather station test results_23 Oct 2026`, ID `1N5zGV5O2bSo-cXCcTEtawmhaBNGpVjDKI_Wt8JYvAfM`.

The CLI's `--schema` is helpful for identifying the output envelope but is not a complete nested schema: the Docs and spreadsheet-resource schemas mark `content` as an open object. `get_values` provides a more specific schema for `range` and the row/column array.

## Recommended parser design

### Contract

Expose Python functions that take IDs rather than pre-fetched JSON:

```python
read_document(document_id: str) -> str
read_spreadsheet(spreadsheet_id: str, range_name: str | None = None) -> str
```

Also provide a small command-line entry point so a skill can call the wrapper without importing Python directly:

```text
python -m gwscli_wrapper --document-type docs --document-id DOCUMENT_ID
python -m gwscli_wrapper --document-type sheets --document-id SPREADSHEET_ID [--range 'Tab!A1:Z99']
```

The Docs operation runs `gwscli docs read_doc --documentId ID`. For Sheets, use `gwscli sheets get_values --spreadsheetId ID --range RANGE` when a range is supplied; when it is omitted, use `gwscli sheets get_spreadsheet --spreadsheetId ID --includeGridData=true` to enumerate tabs and their data. Keep the concrete commands private to the wrapper interface.

Use `subprocess.run` with an argument list, `shell=False`, captured stdout/stderr, and a finite timeout. Resolve the executable with `shutil.which` (or a configurable executable path for testing); report a clear error if it is missing. Parse stdout with `json.loads`, pass the structured result to the corresponding adapter, and return Markdown. The CLI entry point writes Markdown to stdout, diagnostics to stderr, and exits non-zero for a missing ID, unavailable CLI, timeout, non-zero CLI result, invalid JSON, or unsupported response shape. Preserve relevant stderr for actionable command errors without echoing credentials or tokens.

Do not invoke authentication automatically. Authentication and access failures should instruct the user to authorize the relevant read command manually, then stop. Include source title/tab/range in Markdown where available.

### Python dependencies

Use the Python standard library only for the first version:

- `json` for parsing structured input.
- `argparse` for the small command-line interface.
- `subprocess` for invoking the installed CLI safely.
- `shutil` for locating the executable.
- `sys` for stdout/stderr and exit handling.
- `unittest` for focused parser tests.

Do not use regular expressions or string searches to extract nested JSON. Do not make `jq` a runtime dependency. A third-party JSON Schema package is not recommended initially: the CLI schemas leave important nested fields open, so explicit shape checks at each adapter boundary provide clearer errors and are easier to keep aligned with real responses. Keep command execution in a small acquisition layer and conversion in pure functions; this makes parsing tests independent from authentication and live Google data.

### Docs adapter

1. The acquisition layer invokes `gwscli docs read_doc --documentId ID`, parses stdout as JSON, and passes the decoded result to the Docs adapter. Require a mapping/object, unwrap the CLI's top-level `content` object, and validate that it resembles a Docs resource.
2. For the inspected current API shape, iterate each `tabs[]` item, then `documentTab.body.content[]` in source order. If a valid response has no tabs but has a legacy body, support that shape only with a fixture and explicit tests; otherwise report the unsupported shape rather than silently returning empty Markdown.
3. Walk structural elements by their known keys, not by recursively collecting every string. For paragraphs, concatenate `textRun.content` in order and ignore `textStyle`. Preserve paragraph boundaries.
4. Convert tables by walking table rows and cells; emit Markdown tables, escaping `|` and normalizing embedded newlines. Use recursive cell-content traversal if nested structures occur.
5. Treat section breaks and structural indices as metadata, not content. Preserve list semantics only where the paragraph has bullet metadata; do not infer headings or emphasis from paragraph/text styles in this non-formatting mode.
6. For unsupported visible element types, either emit a documented neutral placeholder or report a warning; never silently treat arbitrary metadata strings as prose.

### Sheets adapter

1. Select the command from the public input: a supplied range uses `get_values` (direct `range`, `values` response); no range uses `get_spreadsheet` (wrapped `content.sheets[].data[].rowData[].values[]` response). Reject a payload that does not match the shape expected for the selected command.
2. Convert each tab/range to a Markdown table. Use the `range` label for values-only input and the sheet title for full-grid input.
3. For `get_spreadsheet`, read `formattedValue` when present; omit `effectiveFormat` and `userEnteredFormat`. For `get_values`, preserve the returned scalar values as provided.
4. Normalize null/missing cells to empty strings, pad ragged rows to the longest row, escape Markdown pipes, and replace embedded line breaks within cells with a readable space or `<br>` policy chosen and tested by the implementer.
5. Do not silently drop formulas or values: where a cell has no formatted value, use its effective value, then user-entered value as a fallback, and document that fallback behavior.

## Validation plan for the implementation session

Create small, sanitized JSON fixtures (no private live cell/document text) that represent:

- A Docs CLI wrapper with multiple tabs, paragraphs split across text runs, a table, a list item, a non-text paragraph element, and a section break.
- A Docs payload with missing/unsupported body structure, to verify a clear error.
- A Sheets `get_values` response with a header, ragged rows, empty cells, pipes, and newlines.
- A Sheets `get_spreadsheet` response with multiple tabs and cells containing formatted and effective values.
- Invalid JSON and type/payload mismatch cases.

Use `unittest` to verify text order, table/list boundaries, escaping, padding, empty handling, and error messages. Mock `subprocess.run` to test exact command construction, argument boundaries for IDs/ranges, non-zero exits, missing executable, timeout, and invalid JSON without network access or authentication. Then run one opt-in end-to-end smoke check on the supplied read commands once the intended Doc file is confirmed. Keep routine tests offline and read-only; they should use saved fixture JSON and mocked CLI results.

## Risks and open decisions

- Confirm which of the multiple `AL: Report_(Vert)` files is the intended reference. Do not equate exact title with unique identity.
- Confirm whether the initial Sheets workflow should require a range (`get_values`) or include all tabs (`get_spreadsheet --includeGridData=true`). The former is smaller and simpler; the latter avoids range selection but can return much more data.
- Decide whether the default Markdown policy treats the first row as a table header or emits all rows uniformly. `get_values` does not identify a header row reliably.
- Decide how to represent Docs list nesting and unsupported visible objects (images, inline objects, footnotes) in a text-only export.
- `gwscli version` returned no text in this environment. Verify CLI version separately if version-specific response changes become relevant.
- Define the Python package/module name and timeout default during implementation. Keep the public functions stable even if the internal `gwscli` command details change.
- For an un-ranged Sheet read, the full grid may be larger than needed. Consider a configurable range or an explicit maximum-output guard if real spreadsheets make subprocess output too large; do not silently truncate content.

## Explicitly deferred

- Reconstructing formatting-aware Docs or Sheets Markdown/HTML.
- Creating, updating, or formatting Google Docs/Sheets.
- Authentication flows, token handling, or write-safety prompts beyond documenting that parser inputs must come from authorized read commands.
