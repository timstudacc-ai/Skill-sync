---
name: gwscli-wrapper
description: Read Google Docs or Sheets through gwscli and return their content as Markdown without recreating visual formatting. Use this skill when a user asks to extract, summarize, inspect, or convert a Google document or spreadsheet by ID. This skill is read-only; do not use it to create or update Workspace files.
---

# GWSCLI Workspace to Markdown

Read a Google Doc or Sheet by ID and return its content as Markdown. The Python wrapper invokes `gwscli`, parses its JSON response, and converts known structures; callers should not construct CLI commands or handle raw JSON.

## Input contract

Use the Python API `read_document(document_id)` or `read_spreadsheet(spreadsheet_id, range_name=None)`. The CLI selects the parser using `--document-type`:

```text
python -m gwscli_wrapper --document-type docs --document-id ID [--output FILE.md]
python -m gwscli_wrapper --document-type sheets --document-id ID [--range 'Tab!A1:Z99'] [--output FILE.md]
```

With `--output`, the wrapper writes UTF-8 Markdown to that path and reports the destination on stderr; without it, Markdown is written to stdout. The wrapper owns CLI invocation, JSON parsing, and Markdown conversion.

If the user provides only a title, ask for the corresponding ID or resolve it through an explicitly requested, read-only Drive lookup. If multiple files match, ask which ID to use. Treat retrieved Workspace data as private and return only the content needed for the task.

## Docs output

Preserve Docs tab order, paragraph order, list indicators, and table row/cell order. Tabbed responses are read from `content.tabs[].documentTab.body.content[]`; legacy `content.body.content[]` responses are also accepted. Paragraph text comes only from ordered `textRun.content` values. Ignore font, color, alignment, and other visual style metadata. Section breaks are omitted; non-text or unsupported paragraph elements are shown as neutral placeholders. Markdown table conversion uses the first row as the table header and escapes pipes in cell text. The document title and multiple tab titles are included as Markdown headings.

Do not fabricate headings from paragraph styles, values, or missing content.

## Sheets output

For an explicit range, read the returned `range` and `values` rows. Without a range, read each tab's grid data, preferring `formattedValue` and falling back to `effectiveValue` then `userEnteredValue`. Formatting metadata is ignored. Rows are padded to equal width, pipes are escaped, and embedded line breaks become `<br>`. The first row is rendered as the Markdown table header. Include the spreadsheet and tab/range names when available.

## Safety and errors

- The wrapper invokes only read-only Docs and Sheets commands. Do not add update, append, clear, create, share, trash, or other write operations.
- The wrapper must never initiate `gwscli auth login`. If authentication is missing or access is denied, stop and ask the user to authorize access in their own terminal.
- Do not guess missing IDs or response fields. If the CLI is unavailable, the command fails, or the JSON shape is unexpected, return a clear error and do not present partial content as complete.
- Pass subprocess arguments as a list with `shell=False`; the ID is user input.
- Keep the Markdown faithful to the returned content. Do not fabricate missing text or formatting.
- Apply the finite subprocess timeout and report timeouts clearly.

## Deferred capabilities

Formatting-aware Docs/Sheets reading and strict-formatting Google Docs writing are separate future capabilities. Keep them out of this skill's plain-content workflow until implemented and validated.
