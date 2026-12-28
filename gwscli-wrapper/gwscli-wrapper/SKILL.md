---
name: gwscli-wrapper
description: Reads Google Docs or Sheets through gwscli and returns their content as Markdown, and provides the general workflow for regenerating or updating the body of an existing Google Doc. Use this skill when a user asks to extract, summarize, inspect, or convert a Google document or spreadsheet by ID, or to update a Google Doc's body from a script. Company-specific report structure and presentation rules live in the google-docs-report skill.
---

# GWSCLI Workspace Wrapper (read + body update)

Read a Google Doc or Sheet by ID and return its content as Markdown, and regenerate or update the body of an existing Google Doc from a local script. The Python wrapper invokes `gwscli`, parses its JSON response, and converts known structures; callers should not construct CLI commands or handle raw JSON. Document-structure and presentation rules for a specific company's reports are not defined here; they live in the consuming skill (for Alnicko reports, `google-docs-report`).

## Environment and installation

This directory is a Python project with its own virtual environment (`.venv`). Run the wrapper inside that environment, never with a global `python`. The distribution is `gwscli-wrapper` and the import package is `gwscli_wrapper`.

Use `run.sh` from this directory as the stable entry point. It resolves the skill directory even through a symlink, repairs stale absolute paths in `.venv` after the skill directory moves, and runs the command with the venv interpreter:

```bash
./run.sh read --document-type docs --document-id ID [--output FILE.md]
./run.sh writer --document-id=DOCUMENT_ID --script=/path/to/report.py
./run.sh python -c "import gwscli_wrapper; print(gwscli_wrapper.__file__)"
./run.sh pip install -e .
```

`read` (also selected when the first argument starts with `-`), `writer`, `python`, and `pip` are the supported subcommands; `./run.sh help` lists them. Prefer the launcher over calling `.venv/bin/...` directly: moving or renaming the skill directory invalidates the venv's shebangs and editable `.pth` file, and `run.sh` repairs them.

To create or rebuild the environment manually:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
```

The editable install exposes the `gwscli-wrapper` (read) and `gwscli-wrapper-writer` (write) commands inside the venv and installs runtime dependencies, including Pillow for image sizing. After `run.sh` has repaired the venv, `.venv/bin/python -m gwscli_wrapper ...` and `.venv/bin/gwscli-wrapper ...` work again. `gwscli` itself must already be on `PATH`; the wrapper shells out to it. Python 3.10 or newer is required.

When a consuming skill such as `alnicko-reports` imports the wrapper, install both local projects in editable mode into the same virtual environment: install `gwscli-wrapper` first, then the consuming project. The consumer imports `gwscli_wrapper` at module load, so a copied wheel or a separate venv goes stale as soon as the wrapper source changes; see the consuming skill for the exact setup commands.

## Input contract

Use the Python API `read_document(document_id, *, include_comments=False, include_suggestions=False)` or `read_spreadsheet(spreadsheet_id, range_name=None)`. `parse_document(payload, *, include_comments=False, include_suggestions=False)` accepts the same flags for local payloads. For structured Docs data, use `read_document_raw(document_id, *, include_comments=False, include_suggestions=False)` to get the raw Docs document resource (the `content` mapping), `extract_document_links(document_id)` to get the document's inline links, or `parse_document_links(payload)` to extract links from a local Docs response payload. All of these are read-only wrapper APIs; callers never invoke raw `gwscli` commands. The CLI selects the parser using `--document-type`:

```text
python -m gwscli_wrapper --document-type docs --document-id ID [--include-comments] [--include-suggestions] [--output FILE.md]
python -m gwscli_wrapper --document-type docs --document-id ID --links-json [--output FILE.json]
python -m gwscli_wrapper --document-type docs --document-id ID --raw-json [--include-comments] [--include-suggestions] [--output FILE.json]
python -m gwscli_wrapper --document-type sheets --document-id ID [--range 'Tab!A1:Z99'] [--output FILE.md]
```

`--include-comments` and `--include-suggestions` are Docs-only and read-only; passing either with `--document-type sheets` is rejected. Both are off by default, so output without either flag is unchanged. `--links-json` writes the JSON array returned by `extract_document_links`; `--raw-json` writes pretty-printed JSON for the document mapping returned by `read_document_raw` and passes `--commentsIncluded` when either annotation flag is set. Both flags are Docs-only, are rejected for sheets, and cannot be combined. Each writes to `--output` when given or stdout otherwise.

Prepend `read` (or call `run.sh` from another directory by its absolute path) in place of a bare `python`. `gwscli-wrapper ...` is the equivalent console script after installation, and `./run.sh` without a command and with an option first also runs the reader.

With `--output`, the wrapper writes UTF-8 output (Markdown, or JSON for `--links-json` and `--raw-json`) to that path and reports the destination on stderr; without it, output is written to stdout. The wrapper owns CLI invocation, JSON parsing, and content conversion.

If the user provides only a title, ask for the corresponding ID or resolve it through an explicitly requested, read-only Drive lookup. If multiple files match, ask which ID to use. Treat retrieved Workspace data as private and return only the content needed for the task.

## Docs output

Preserve Docs tab order, paragraph order, list indicators, and table row/cell order. Tabbed responses are read from `content.tabs[].documentTab.body.content[]`; legacy `content.body.content[]` responses are also accepted. For Markdown rendering, paragraph text comes only from ordered `textRun.content` values; ignore font, color, alignment, and other visual style metadata. Section breaks are omitted; non-text or unsupported paragraph elements are shown as neutral placeholders. Markdown table conversion uses the first row as the table header and escapes pipes in cell text. The document title and multiple tab titles are included as Markdown headings.

Do not fabricate headings from paragraph styles, values, or missing content.

Structured reads are separate from the Markdown renderer and keep the Markdown behavior unchanged. `parse_document_links(payload)` and `extract_document_links(document_id)` scan `textRun.textStyle.link.url` in body paragraphs, table cells, and `tableOfContents` content, preserving document order and skipping missing, empty, or non-string URLs. Each link is a flat object with exactly these keys: `{label, url, tab_id, tab_title, paragraph_index, heading, context}`. `label` combines contiguous linked runs that share the same URL; `paragraph_index` is the zero-based index of the top-level body element in that tab (table-cell links use the table's index); `heading` is the nearest preceding heading paragraph in that tab, or `""` when none; `context` is the full paragraph plain text. `read_document_raw(document_id)` returns the raw `content` document mapping for structure, comments, anchors, inline images, and verification.

## Comments and suggestions output

When either annotation flag is set, `read_document` and `parse_document` use `gwscli docs read_doc` with `--commentsIncluded` (the single gwscli flag fetches both arrays) and parse `content.comments`, `content.suggestions`, and per-tab `documentTab.commentAnchors`. `include_comments` and `include_suggestions` independently control which thread types are rendered; enabling one does not render the other.

Annotations render as blockquote callouts immediately after the last rendered block overlapping their anchor, one callout per thread even when the anchor spans several paragraphs or ranges:

```markdown
> **Comment · User name · OPEN · 2026-12-19**
>
> bla bla
>
> Reply · User name · 2026-12-20: bla ba
```

- The type label is `Comment` or `Suggestion`; the status is `OPEN`, `RESOLVED`, `ACCEPTED`, or `REJECTED`. Dates use the first ten characters (`YYYY-MM-DD`) of `createTime` when present.
- Authors come from `headPost.author`; anonymous authors render as `(anonymous)` and missing names as `(unknown author)`.
- Comment text comes from `headPost.content`; suggestion text comes from `summaryText`. HTML fields (`contentHtml`, `summaryHtml`) are ignored rather than stripped.
- Replies render in order; `deleted: true` replies are skipped; action-only replies render as `*resolved the thread*`, `*reopened the thread*`, `*accepted the suggestion*`, or `*rejected the suggestion*`.
- Suggestion text in the body is left untouched and annotated only. The wrapper does not accept, reject, or rewrite suggested changes.
- A quote line `*Anchored to: “…”*` is added when the annotation spans more than one rendered block, attaches to a table as a whole, sits in a non-body segment, or is unplaced. Quotes collapse whitespace and truncate at 120 characters.
- Threads with no overlapping rendered block, including anchors in headers, footers, or footnotes (`segmentId` non-empty), missing anchor maps, legacy bodies without spans, and anchors inside table cells, go to `## Comments and suggestions outside the rendered text` at the end of the output.
- A missing or `None` `content.comments` or `content.suggestions` array when its flag is enabled is treated as empty. A present non-list value for either array is still a `GwscliError`. Missing or malformed anchors are placed in the appendix without guessing.
- The reader remains read-only: it cannot reply to or resolve comments, nor accept or reject suggestions, and it never initiates authentication.

## Sheets output

For an explicit range, read the returned `range` and `values` rows. Without a range, read each tab's grid data, preferring `formattedValue` and falling back to `effectiveValue` then `userEnteredValue`. Formatting metadata is ignored. Rows are padded to equal width, pipes are escaped, and embedded line breaks become `<br>`. The first row is rendered as the Markdown table header. Include the spreadsheet and tab/range names when available.

## Updating an existing Google Doc (general workflow)

Use this workflow to regenerate or update the body of an existing native Google Doc from a local script. It is the general mechanics for any such update; the structure and presentation requirements of the particular document are defined by the consuming skill (for Alnicko reports, `google-docs-report`).

### Generation path

1. The user creates a native Google Doc from the chosen template in Drive and provides its document ID. The wrapper does not copy the template, create a new document, or fill title-page fields.
2. Open the document with `DocumentSession.open()`, then use `document.builder` to define the complete body from the first Heading 1 onward.
3. Call `document.save()` after explicit user confirmation. For every remote write the wrapper supplies `ALLOW_ONCE` on stdin to `gwscli`, so non-interactive agent runs do not block on gwscli's human-in-the-loop prompt; the agent still must obtain the user's explicit approval before calling `save()` or any other remote write. The wrapper replaces only the generated body, preserving the document ID and all front matter before the regeneration marker.
4. Call `document.verify()` and review the read-back result before delivery.

Only `save()` performs remote writes; builder calls only assemble and validate blocks in memory. For a script runner, put only the `build(document)` function in the local report script; the runner owns the session, save, and verification lifecycle:

```bash
/path/to/gwscli-wrapper/run.sh writer \
  --document-id="DOCUMENT_ID" \
  --script="/path/to/report.py"
```

Pass `--start-marker="Existing marker"` when the first Heading 1 is not the intended regeneration point. Pass `--tab-id="TAB_ID"` for a multi-tab document. Never call `save()` inside `build()` when using the runner, because that would write twice.

**Python API:**

```python
from gwscli_wrapper.writing_docs import DocumentSession


def build(document):
    builder = document.builder
    builder.add_heading("1. Introduction", level=1)
    builder.add_paragraph("Body text here.")
    builder.add_bullet_list(["Item 1", "Item 2"])
    builder.add_numbered_list(["Step 1", "Step 2"])
    builder.add_hyperlink("Example reference", "https://example.test/ref")
    builder.add_linked_paragraph(
        ["See the ", {"text": "deployment guide", "url": "https://example.test/guide"}, "."]
    )
    builder.add_link_list(
        [["Ref 1 - ", ("Example reference", "https://example.test/ref")]],
        ordered=True,
    )
    builder.add_table_caption("Table 1.", "Description")
    builder.add_table(headers=["Col A", "Col B"], rows=[["val1", "val2"]])
    builder.add_figure_caption("Figure 1.", "Description")
    builder.add_page_break()


document = DocumentSession.open("DOCUMENT_ID")
build(document)
document.save()
checks = document.verify()
if not all(checks.values()):
    raise RuntimeError(f"Document verification failed: {checks}")
```

### Formatting overrides

Formatting is optional and block-level. Import the immutable style value objects from `gwscli_wrapper.styles` and pass them as keyword arguments; omitted styles preserve the existing writer defaults byte-for-byte.

```python
from gwscli_wrapper.styles import (
    BorderStyle,
    CaptionStyle,
    ParagraphStyle,
    TableCellStyle,
    TableStyle,
    TextStyle,
)
from gwscli_wrapper.writing_docs import DocumentSession

document = DocumentSession.open("DOCUMENT_ID")
builder = document.builder
builder.add_paragraph(
    "Body text.",
    text_style=TextStyle(font_family="Arial", font_size=11),
    paragraph_style=ParagraphStyle(alignment="JUSTIFIED", indent_start=36),
)
builder.add_table_caption(
    "Table 1.",
    "Description",
    style=CaptionStyle(description_text_style=TextStyle(italic=False)),
)
builder.add_table(
    ["Column A", "Column B"],
    [["value", "value"]],
    style=TableStyle(
        header_text_style=TextStyle(font_family="Arial", font_size=11),
        body_cell_style=TableCellStyle(
            border=BorderStyle(width=0.5, color=(0.0, 0.0, 0.0)),
            padding_left=5,
        ),
    ),
)
builder.add_table(
    [],
    [["Term", "Definition"]],
    header_rows=0,
    style=TableStyle(
        body_text_style=TextStyle(font_size=10),
        body_cell_style=TableCellStyle(border=BorderStyle(width=0.0)),
    ),
    first_column_text_style=TextStyle(bold=True),
    column_widths=[120, 331.28],
)
```

- Sizes are raw numbers in points (`14`, `16`); colors are RGB float triples `(red, green, blue)` in `0..1`. Value objects validate their inputs and stay free of Docs JSON.
- The rendering layer converts style objects into `updateTextStyle`, `updateParagraphStyle`, table cell/row/column, and list requests. Overrides are direct per-block requests; the writer does not touch `namedStyles` or `documentStyle`.
- Defaults are unchanged. Caption labels remain bold+italic and descriptions italic unless a `CaptionStyle` explicitly sets `False`; table headers remain bold with the default gray fill and 0.5 pt borders; table header rows remain pinned; lists use their existing presets; data tables keep equal-width defaults.
- `header_rows` is `1` by default. Passing `header_rows=0` with empty `headers` and non-empty `rows` creates a headerless table whose rows are all body rows: no header fill, no header bold, no pinned row, and body styles apply to every cell. `first_column_text_style` merges onto first-column text runs, so company glossary profiles can request bold terms without a company-specific block type in the generic package.
- Font family and weight are independent: passing `font_family` alone emits `weightedFontFamily: {"fontFamily": ...}` without synthesizing weight `400`. Pass `font_weight` explicitly (100–900 in steps of 100) when a weight is needed. `bold` and `font_weight` are emitted verbatim if both are supplied.
- Limits: no arbitrary per-run styled spans; tables support header-row and body-cell styles plus `first_column_text_style`; `TableCellStyle.background_color=None` leaves the default header fill in place, so callers can replace the fill color but cannot express "no fill"; inline-image borders and margins are not exposed by the Docs batchUpdate API. Company-specific presentation profiles (for example glossary rules, caption defaults, and heading policies) belong to the consuming skill.
- See `references/gwscli-json-payload.md` for observed Docs JSON shapes and `references/gwscli-formatting-plan.md` for the design and compatibility rules.

### Copying a Drive document

`gwscli_wrapper.drive_ops` exposes a company-neutral copy service:

```python
from gwscli_wrapper.drive_ops import DocumentCopier


copier = DocumentCopier(timeout=30)
copied = copier.copy_file(
    "TEMPLATE_FILE_ID",
    "New document title",
    parent_id="DESTINATION_FOLDER_ID",
)
print(copied.document_id, copied.view_url)
```

`DocumentCopier` construction performs no remote call. `copy_file()` invokes `gwscli drive copy_file` with explicit `--fileId`, `--title`, and optional `--parentId`, supplies `ALLOW_ONCE` on stdin for the gwscli confirmation prompt, parses the flat JSON response, and returns an immutable `CopiedDocument(document_id, title, view_url, parent_id)`. Obtain the user's explicit approval before calling it. It never reads a company template map and never starts authentication; authentication failures include instructions to authorize manually in the user's terminal. Consuming skills own template names, IDs, and builder selection.

### Renaming a Drive file

`gwscli_wrapper.drive_ops` also exposes a company-neutral rename operation:

```python
from gwscli_wrapper.drive_ops import rename_file

renamed = rename_file("FILE_ID", "New Drive file name")
print(renamed.file_id, renamed.title, renamed.view_url)
```

`rename_file()` is a remote write. It invokes `gwscli drive update_file` with explicit `--fileId` and `--title`, supplies `ALLOW_ONCE` on stdin for the gwscli confirmation prompt, parses the flat JSON response, and returns an immutable `RenamedFile(file_id, title, view_url, parent_id)`. Obtain the user's explicit approval before calling it. It renames the Drive file name only; it does not edit the document title page or any front matter inside the document. Authentication failures include instructions to authorize manually in the user's terminal, and the operation never starts authentication.

### Hyperlinks

Hyperlink authoring is split between a base service and the structure that holds the link:

- `HyperlinkBuilder` (`building_docs/hyperlink_builder.py`) knows only how to build a hyperlink run. It does not know about paragraphs or lists; `ParagraphBuilder` and `ListBuilder` each contain one and add links in their own structure's format.
- `HyperlinkWriter` (`rendering_docs/hyperlink_writer.py`) knows only how to compile hyperlink runs into `updateTextStyle` requests with `textStyle.link.url` over the correct UTF-16 ranges. The `ParagraphWriter` and `ListWriter` each contain one and insert links in their own structure's format.

`DocumentBuilder` (`building_docs/writer_builder.py`) is a facade, not a monolith: it owns one `ParagraphBuilder`, `ListBuilder`, `TableBuilder`, and `ImageBuilder`, and delegates every `add_*` call to the builder that owns that structure. Callers keep using `document.builder`; the sub-builders are reachable as `document.builder.paragraphs`, `.lists`, `.tables`, and `.images`. Page breaks carry no text and need no structure-specific validation, so the facade appends them itself.

For hyperlinks, `DocumentBuilder` exposes:

| Method | Structure | Result |
| --- | --- | --- |
| `add_hyperlink(text, url, *, alignment="START")` | paragraph | a paragraph that is one link |
| `add_linked_paragraph(runs, *, alignment="JUSTIFIED")` | paragraph | a paragraph with inline plain and linked runs |
| `add_link_list(items, *, ordered=False)` | bulleted/numbered list | a list whose items carry inline links |

A *run* is a plain string, a `{"text", "url"}` mapping, or a `(text, url)` pair. `save()` emits the links as `updateTextStyle` requests with `textStyle.link.url`; `verify()` returns `links_ok`, which is true when every expected URL is present in the saved document. Table cells remain plain text: `add_table` does not take runs, so hyperlinks inside table cells are not yet supported.

### Update workflow

Use the update workflow when the user supplies an existing document ID and asks to bring the document in line with the repository. It replaces the generation path above; the wrapper mechanics still apply.

#### Preconditions (halt instead of guessing)

- Require a concrete document ID, the repository root, the documentation artifacts directory (for example `Artifacts/documents/`), and the inputs that describe the change. If any is empty, `TBD`, or a placeholder such as "were attached", stop and ask the user. Do not search for a document to update and do not regenerate from memory.
- The update is read-only for the implementation. Never edit source, tests, configuration, or deployment files. Write only documentation artifacts: the regeneration script, the discrepancy report, the change summary, the links ledger, and rendered diagram files.
- Require explicit approval of the full draft before any remote write. The wrapper's automatic `ALLOW_ONCE` stdin confirmation does not replace this approval.

#### Establish the current state

1. Read the current document through the wrapper: `read_document_raw(document_id)` for structure, tables, inline images, and link styles, `extract_document_links(document_id)` for links, and `read_document(document_id)` for the Markdown rendering of text.
2. Read the implementation for the behavior the user wants documented: data flow, configuration surface, error handling, and tests.
3. Inventory the document by section: headings, tables, figures, links, and the front matter.
4. Compare the current document against the behavior the user wants documented. The live document and the current implementation are the only sources; do not rely on stored notes or earlier summaries.

#### Discrepancy report (artifact 1)

Write `<document>_discrepancies.md` with two parts:

1. **Discrepancies**: one row per documented claim that the implementation contradicts, with the documented statement, the observed behavior, and the code or test that shows it.
2. **Changes since the last update**: one row per behavior that the document does not describe yet.

Separate missing content from wrong content. Do not list a change that cannot be tied to observed behavior.

#### Interview gate (mandatory)

Stop and ask the user why each behavioral change was made. Code shows what changed, never why. Do not draft the body and do not estimate a rationale. If the user declines to answer, leave the reason out of the document; never invent one.

#### Self-contained document (hard rule)

The regenerated body states the current mechanism and its reasons. It never narrates the update itself:

- Never write "was removed", "previously", "now", "instead of", or any comparison with an earlier version.
- Never mention the regeneration, the script, the review, or the document's own history inside the body.
- Wrong: "The idempotency key was removed because its expiry cannot be compared."
- Correct: "To avoid duplicate sends, the service stores the task id and the send time in a local journal. Before each send it loads the journal and skips the task when the stored entry is younger than one day."

The history/change table carries the update history; the body carries only the current design.

#### Content constraints

- Describe functional roles and behavior. Do not name source files, modules, classes, functions, or configuration variables in the body. Stable external interfaces, such as a public API route or a wire-format field, may keep their literal name.
- Do not hard-code configurable values in narrative: "at the configured interval", never a specific default; "at the scheduled time", never a clock time.
- Support every claim with the implementation or with the user's answer.
- Run the `no-ai-slop` skill over the complete body draft and apply its corrections before the draft review.

#### Preserve references and links

Regeneration replaces the reference section, so its links must be re-created as part of the regenerated body — not patched in afterwards.

1. Before drafting, call `extract_document_links(document_id)` from the wrapper and record every link in the reference section as `{label, url}` in a links ledger next to the script; call `read_document_raw(document_id)` when the full raw Docs JSON is needed for structure or verification.
2. Add those links to the generation script so the body is regenerated with its hyperlinks already in place. Use `builder.add_hyperlink(label, url)` for a standalone link line, `builder.add_linked_paragraph(runs)` for inline links inside a paragraph, or `builder.add_link_list(items, ordered=True)` for a numbered reference list whose items carry links; the wrapper renders the links as real hyperlinks (see the Generation path section).
3. Smart chips cannot be read or written through the Docs API. If the reference section uses chips, tell the user they must be re-added in the Docs UI after regeneration; do not silently drop them.

The Markdown read renders text only, so links in an existing document do not round-trip through Markdown; use `extract_document_links` to read them in structured form and `read_document_raw` for the raw Docs JSON, never raw `gwscli` commands.

#### Reviewer comments (known limitation)

Body regeneration deletes and recreates everything from the regeneration marker onward, so reviewer comments anchored in the regenerated body lose their inline anchors and move to `## Comments and suggestions outside the rendered text`. Comments anchored only in the preserved front matter keep their anchors.

1. Before `save()`, read the document with `read_document_raw(document_id, include_comments=True)` or `read_document(document_id, include_comments=True)`. Warn the user in the draft review that body regeneration will orphan body-anchored comments, and include every affected comment's author, status, comment text, and quoted text in the discrepancy/change artifact for reviewer follow-up.
2. Existing comment anchors cannot be preserved or re-anchored through the Docs or Drive APIs. The Docs API has no operation to update or re-anchor an existing comment thread, and `insertComment` creates a new comment authored by the authenticated user, not the original reviewer. Manual re-anchoring by the reviewer in Google Docs is the fallback; never claim to have moved or re-anchored a reviewer's comment.
3. After `save()`, inspect `save()["orphaned_comments"]` and the `comments_anchored` check from `document.verify()`. Report every orphaned comment (author, comment text, and quoted text) to the user, include `save()["comment_warning"]` when present, and tell the user to re-anchor those comments manually in Google Docs. A false `comments_anchored` check is expected when body comments were orphaned; report it as a known limitation, not a regeneration failure.

#### Precise table-row insertion

When the document carries a history or change table above the regeneration marker, the wrapper cannot edit it, so a row must be inserted with a targeted patch. The columns and meaning of that row are defined by the consuming skill.

1. Keep a ledger JSON next to the script with one row per regeneration.
2. After the body save, read the raw Docs JSON with `read_document_raw`; locate the history heading and the first table after it; confirm the table column count matches the ledger.
3. Insert exactly one row at the end of that table (`insertTableRow` below the last row), then write the ledger values into the new cells with `insertText`, highest cell index first, copying the formatting of the row above.
4. Read back and confirm the row count increased by one, the values match, and no existing row changed.
5. Halt on a missing table, a column mismatch, or any change to an existing row. Never rebuild or delete the history table.

#### Diagrams (drawio and images)

The builder inserts raster images only. It cannot embed a drawio source, and an inline drawing in the document cannot be read back as a diagram.

1. Before saving, check the artifacts directory for an existing `.drawio` source for each diagram. When it exists, render it to PNG and add it with `add_image`, then continue.
2. Otherwise read the raw Docs JSON with `read_document_raw` and inventory every inline image by the heading it sits under and by its description or alt text.
3. When the description stores the diagram source, extract it, save it next to the script as `<name>.drawio`, render it to PNG (`drawio --export --format png --output <name>.png <name>.drawio`), and add it with `add_image(path=<png>, name=<name>, alt=<description>)` plus a figure caption.
4. When the inline image has no recoverable source, download it from its Drive ID (`contentUri` or `sourceUri`) into the artifacts directory and add it with `add_image`.
5. Keep the `.drawio` source and the rendered PNG next to the script. The script is the source of truth; the document is one of its products.
6. When a diagram exists in the document but cannot be recovered, halt and ask the user to export it. Never replace a diagram with a text placeholder and never drop it silently.
7. Verify the image count after save. A missing or extra image is a failed update.

#### Pre-update drift check (mandatory)

After building the script blocks and before the draft review or any save:

1. Call `document.drift_report()` (or compare the live body against the script content with the same comparison). It reads the live document only and returns a unified diff between the live body from the regeneration point onward and the script blocks; an empty list means they match.
2. Report every difference to the user so the user can verify whether the live document contains manual edits absent from the script or the script is stale. Do not overwrite the live document until the user resolves or explicitly confirms the differences.
3. Re-run the check after any script edit and include its result in the draft review.

The same comparison runs after save as `content_matches_script` in `document.verify()`; report any remaining differences to the user. This applies to both pre-update drift and post-update verification.

#### Draft review gate

Present in the chat, before any write:

1. The full body as Markdown, section by section.
2. The change summary.
3. The planned history table row.
4. The link list and the diagram list.
5. The pre-update drift report (or confirmation that live content matches the script).

Wait for explicit approval. If the user edits the text, revise the draft and show the affected sections again; approval does not carry over to a revision the user has not seen.

#### Change summary format (artifact 2)

`Section X.X : Description of changes.` One line per changed section, at most 20 words after the colon, one sentence. Write it as a Markdown list and save it as `<document>_changelog.md`. Cover every changed section once; add no introduction and no recap.

#### Update sequence

1. Check preconditions and establish the current state.
2. Read the live document; capture links and diagrams.
3. Write the discrepancy report; run the interview gate; stop for answers.
4. Rewrite the generation script body; run the `no-ai-slop` pass; check self-containment.
5. Run the mandatory pre-update drift check: call `document.drift_report()`, report every difference between the live document and the script content to the user, and wait for the user to resolve or confirm them before drafting approval or saving.
6. Run the draft review, including the body-anchored comment warning, the pre-update drift report, and the change summary; obtain explicit approval.
7. Run the wrapper writer and save.
8. Restore or re-add links; insert the history row; run `document.verify()` and the read-back checks for links, history row, images, headings, `comments_anchored`, and `content_matches_script`. Report any remaining differences between live content and script content, `save()["orphaned_comments"]`, and any `comment_warning`, and tell the user to re-anchor orphaned comments manually in Google Docs.
9. Deliver the document URL, the discrepancy report, and the change summary.

## Safety and errors

- The read path invokes only read-only Docs and Sheets commands, including `docs read_doc --commentsIncluded` when annotations are requested. It does not reply to, create, or resolve comments or accept or reject suggestions. Do not add update, append, clear, create, share, trash, or other write operations to the reading workflow.
- The write path performs a remote write only through `document.save()` and only after the user gives explicit confirmation immediately before the write. Treat any other remote write (copy, rename, image upload/share, link re-add, history-row insert) as equally gated and reviewed.
- For every remote write the wrapper passes `ALLOW_ONCE` on stdin to `gwscli` so non-interactive agent runs do not block on gwscli's human-in-the-loop confirmation prompt. This only satisfies gwscli's transport-level prompt; the user's explicit approval is still required before any write. Read-only calls (`docs read_doc`, `sheets get_*`) never pass confirmation input.
- The wrapper must never initiate `gwscli auth login`. If authentication is missing or access is denied, stop and ask the user to authorize access in their own terminal.
- Do not guess missing IDs or response fields. If the CLI is unavailable, the command fails, or the JSON shape is unexpected, return a clear error and do not present partial content as complete.
- Pass subprocess arguments as a list with `shell=False`; the ID is user input.
- Keep the Markdown faithful to the returned content. Do not fabricate missing text or formatting.
- Apply the finite subprocess timeout and report timeouts clearly.
- The wrapper combines the delete and skeleton insert requests into one `gwscli docs update_doc` batch with a revision check, then applies table fill and formatting in separate later batches. These stages are not one transaction, so a later failure must be reported and inspected rather than hidden or blindly retried. Each `update_doc` invocation receives its own `ALLOW_ONCE` input on stdin.

## Scope and related capabilities

This skill covers plain-content reading, optional read-only comment and suggestion callouts, generic Drive document copying and renaming, and the general workflow for regenerating or updating a Google Doc body. Comment writing, thread resolution, and suggestion acceptance are out of scope. Company-specific report structure, templates, presentation profiles, and builder selection are consumed from a separate skill (for Alnicko reports, `google-docs-report` and the `alnicko_reports` package), which calls into `gwscli_wrapper.writing_docs` (`DocumentSession`) and `gwscli_wrapper.drive_ops` (`DocumentCopier`, `rename_file`). Image insertion in the writer uses Pillow, which the base install provides. The wrapper can write hyperlinks in paragraphs and bulleted/numbered lists, but not inside table cells. It can apply optional block-level fonts, sizes, colors, paragraph spacing and indentation, list presets, and table formatting through `gwscli_wrapper.styles`, including headerless tables and first-column text styles; defaults stay unchanged, and explicit `TextStyle(italic=False)` or caption styles can override the default caption italics. The Markdown read path ignores link styles, so links do not round-trip through Markdown; use `extract_document_links`, `parse_document_links`, or `read_document_raw` for structured link and raw Docs JSON reads.

## Extending the wrapper

When adding a read or write capability, first read a real document containing the target block (for example a document with comments or a code block) and record its JSON shape. `references/adding-new-functionality.md` covers the full workflow: documenting the payload in `references/gwscli-json-payload.md`, adding a reader under `reading_docs/` or a builder and renderer under `building_docs/` and `rendering_docs/`, adding offline tests, and updating this file.
