---
name: google-docs-report
description: Creates content for corporate documentation and updates existing documents after implementation changes, use it when the user asks to create a report (создать отчет на тему...) or bring an existing report in line with the repository
---

# Google Docs Report Creation

Create corporate reports and documents through `gwscli-wrapper`, following the company's report architecture and minimizing unnecessary Workspace API calls.

## When to use

- User asks to create a report, corporate document, or formal write-up in Google Docs/Drive
- Data comes from CSVs, logs, or measurement results that need aggregation
- A report must follow the standard corporate structure (Document history → Verification → Contents → Introduction → Purpose → References → Abbreviations → Report results → Conclusions)
- User supplies an existing document ID and asks to update the document so it matches the current implementation

## Environment and installation

`gwscli-wrapper` is a Python project with its own virtual environment. Its layout is `pyproject.toml` plus `src/gwscli_wrapper/`, the distribution name is `gwscli-wrapper`, and the import package is `gwscli_wrapper`. Run everything inside the project venv; never use a global `python`.

```bash
cd /path/to/gwscli-wrapper
source .venv/bin/activate
python -m pip install -e .
```

The editable install registers two console scripts: `gwscli-wrapper` (read) and `gwscli-wrapper-writer` (write). Always activate the venv before running either, and keep it active for every wrapper command in a session. Python 3.10 or newer is required. `Pillow` is a declared dependency and is installed by `pip install -e .`. `gwscli` itself must already be on `PATH`; the wrapper shells out to it.

## Core principles

### 1. The working path: regenerate an existing Google Doc through the wrapper (critical)

**Use `gwscli-wrapper` to regenerate the body of an existing native Google Doc in place.** Do not generate a local `.docx`, upload a replacement, or construct Docs API requests in the report script.

**The required path is:**
1. The user creates a native Google Doc from the chosen corporate template in Drive and provides its document ID. The wrapper does not copy the template, create a new document, or fill title-page fields.
2. Open the document with `DocumentSession.open()`, then use `document.builder` to define the complete report body from the first Heading 1 onward.
3. Call `document.save()` after explicit user confirmation. The wrapper replaces only the generated body, preserving the document ID and all front matter before the regeneration marker.
4. Call `document.verify()` and review the read-back result before delivery.

This path retains the corporate front page and avoids reconstructing its tables and layout. Only `save()` performs body writes; builder calls only assemble and validate blocks in memory. The two targeted patches in the update workflow (link restoration and the Document history row) are the only direct writes outside `save()`.

### 2. Prepare data locally

Never load raw 5000-row CSVs into the model context. Aggregate locally first:

- Use `awk`, `python`, or simple shell pipelines to compute means, min/max, stddev from CSV logs
- Build a summary table of averaged values
- Write all section text locally
- Only then generate the document

### 3. Generate the report with `gwscli-wrapper` (template-based)

**The correct approach: open an existing Drive copy of the corporate template, then regenerate body content only.**

The wrapper's `DocumentSession` and `DocumentBuilder` implement this workflow. They:
1. Open the native Google Doc and snapshot the front matter before the first top-level Heading 1, or before a custom `start_marker` paragraph.
2. Keep the template's existing page setup, title page, Document history, Verification, and Contents outside the regenerated region.
3. Build the report as in-memory blocks, then use server-assigned indices from fresh read-backs to replace the body and apply formatting.
4. Create native headings, justified paragraphs, Google Docs lists, data tables, borderless glossary tables, captions, page breaks, and body images (uploaded to Drive by `add_image`). Data-table columns default to equal shares of the usable text width when the document exposes its page dimensions.

Run the wrapper from its virtual environment as described in "Environment and installation". Because the package lives under `src/`, do not point `PYTHONPATH` at the project root; install the project editable into the venv, which makes `gwscli_wrapper` importable without `PYTHONPATH`.

**Python API:**

```python
from gwscli_wrapper.writing_docs import DocumentSession


def build(document):
    builder = document.builder
    builder.add_heading("1. Introduction", level=1)
    builder.add_paragraph("Body text here.")
    builder.add_bullet_list(["Item 1", "Item 2"])
    builder.add_numbered_list(["Step 1", "Step 2"])
    builder.add_table_caption("Table 1.", "Description")
    builder.add_table(headers=["Col A", "Col B"], rows=[["val1", "val2"]])
    builder.add_glossary_table([["API", "Application Programming Interface"]])
    builder.add_image(path="/tmp/figure.png", name="Figure 1 - Throughput")
    builder.add_figure_caption("Figure 1.", "Description")
    builder.add_page_break()


document = DocumentSession.open("DOCUMENT_ID")
build(document)
document.save()
checks = document.verify()
if not all(checks.values()):
    raise RuntimeError(f"Document verification failed: {checks}")
```

For a script runner, put only the `build(document)` function in the local report script. The runner owns the session, save, and verification lifecycle:

```bash
source /path/to/gwscli-wrapper/.venv/bin/activate
gwscli-wrapper-writer \
  --document-id="DOCUMENT_ID" \
  --script="/path/to/report.py"
```

Pass `--start-marker="Existing marker"` when the first Heading 1 is not the intended regeneration point. Pass `--tab-id="TAB_ID"` for a multi-tab document. Never call `save()` inside `build()` when using the runner, because that would write twice.

The builder inserts body images through `add_image(path=..., name=...)`. The `name` is the Drive title chosen by this skill (for example `Figure 3 - throughput`); figure numbering stays in the skill's captions via `add_figure_caption`. `add_image` uploads the local file at authoring time, so it needs `gwscli` and Drive auth; Pillow for image sizing ships with the editable install. The uploaded file is shared `anyoneWithLink`/`reader` for the Docs API to fetch it and remains link-public afterwards; the report document itself stays private. The wrapper stores its own copy of the image in the document. The builder does not insert hyperlinks, copy templates, or populate front-matter fields. Use named-link placeholders such as `Short label - [link]` when a target is unknown. For an update, restore real links with the controlled patch in the update workflow; for a new document, complete hyperlink, front-matter, and approval operations in the Docs UI rather than bypassing the wrapper with raw Docs updates.

### 4. Review comments implemented in `gwscli-wrapper` (document-review revision)

These rules came from a document review round; the wrapper now enforces them, and the model must not undo them:

1. **No redundant indents inside table cells.** Cell paragraphs can inherit a first-line indent, which shows as a stray gap in every cell. The wrapper's table writer zeroes `indentStart`, `indentFirstLine`, and cell paragraph spacing. If you build a table by hand, do the same.
2. **Heading numbering convention: a trailing dot on EVERY level.** Correct: `5.`, `5.1.`, `5.1.2.` — Incorrect: `5.1` (no dot), `5.1)`. Verify every heading before delivery.
3. **Glossary/definition tables (Abbreviations, Definitions) are transparent (borderless) tables and must NOT carry a caption/name above them.** Never call `add_table_caption` before `add_glossary_table`; the section headings 4.1/4.2 are the only label they get. Data tables DO get captions.
4. **Figure captions are CENTER-aligned** — use `add_figure_caption()`. In both caption helpers the **label part (`Table N.` / `Figure N.`) is bold**; captions are **not italic** (italics removed, review round 3).
5. **Table captions are LEFT-aligned** — use `add_table_caption()`.
6. **Lists must be REAL Google Docs lists, not fake text prefixes.** A manual `• item` or `1. item` string in a plain paragraph is not a list object, so it cannot be extended or renumbered as a list. The wrapper creates native lists with `createParagraphBullets` and explicit bullet presets. Never regress to text-prefix "lists".
7. **All text inside tables is left-aligned** — enforced by the wrapper's table writer for both data and glossary tables.
8. **Captions carry zero first-line and left indentation.** Caption paragraphs can inherit the Normal style's first-line indent; a LEFT caption then lands off the margin and a CENTER caption sits off the page centre. The wrapper's paragraph writer zeroes `indentStart` and `indentFirstLine` explicitly. If you build a caption by hand, do the same.
9. **Table cell text uses one capitalization style per table.** All cells start with a capital letter, or all start with a lowercase letter — never mix. Proper nouns, product names, and identifiers keep their canonical casing regardless of the table style. Verify the case of every cell before delivery.

Before drafting report content, read `references/writing_guidelines.md` and `references/writing_guidelines2.md`. Their content and presentation rules remain authoritative. Any mention of `scripts/generate_report.py` in those references is legacy implementation wording: use the identically named methods on `document.builder` instead, without changing the referenced guidelines.

## Updating an existing document after implementation changes

Use this workflow when the user supplies an existing document ID and asks to bring the document in line with the repository. It replaces Steps 1-4 of the creation workflow; the wrapper mechanics and formatting rules above still apply.

### Preconditions (halt instead of guessing)

- Require a concrete document ID, the repository root, the documentation artifacts directory (for example `Artifacts/documents/`), and the inputs that describe the change. If any is empty, `TBD`, or a placeholder such as "were attached", stop and ask the user. Do not search for a document to update and do not regenerate from memory.
- The update is read-only for the implementation. Never edit source, tests, configuration, or deployment files. Write only documentation artifacts: the regeneration script, the discrepancy report, the change summary, the links ledger, and rendered diagram files.
- Require explicit approval of the full draft before any remote write.

### Establish the current state

1. Read the current document: the raw Docs JSON, for structure, tables, inline images, and link styles, and the Markdown rendering, for text.
2. Read the implementation for the behavior the user wants documented: data flow, configuration surface, error handling, and tests.
3. Inventory the document by section: headings, tables, figures, links, and the front matter (Document history, Verification, Contents).
4. Compare the current document against the behavior the user wants documented. The live document and the current implementation are the only sources; do not rely on stored notes or earlier summaries.

### Discrepancy report (artifact 1)

Write `<document>_discrepancies.md` with two parts:

1. **Discrepancies**: one row per documented claim that the implementation contradicts, with the documented statement, the observed behavior, and the code or test that shows it.
2. **Changes since the last update**: one row per behavior that the document does not describe yet.

Separate missing content from wrong content. Do not list a change that cannot be tied to observed behavior.

### Interview gate (mandatory)

Stop and ask the user why each behavioral change was made. Code shows what changed, never why. Do not draft the body and do not estimate a rationale. If the user declines to answer, leave the reason out of the document; never invent one.

### Self-contained document (hard rule)

The regenerated body states the current mechanism and its reasons. It never narrates the update itself:

- Never write "was removed", "previously", "now", "instead of", or any comparison with an earlier version.
- Never mention the regeneration, the script, the review, or the document's own history inside the body.
- Wrong: "The idempotency key was removed because its expiry cannot be compared."
- Correct: "To avoid duplicate sends, the service stores the task id and the send time in a local journal. Before each send it loads the journal and skips the task when the stored entry is younger than one day."

The Document history table carries the update history; the body carries only the current design.

### Content constraints

- Describe functional roles and behavior. Do not name source files, modules, classes, functions, or configuration variables in the body. Stable external interfaces, such as a public API route or a wire-format field, may keep their literal name.
- Do not hard-code configurable values in narrative: "at the configured interval", never a specific default; "at the scheduled time", never a clock time.
- Support every claim with the implementation or with the user's answer.
- Run the `no-ai-slop` skill over the complete body draft and apply its corrections before the draft review.

### Preserve references and links

Regeneration replaces the References section, and the builder cannot write hyperlinks, so links are lost unless restored.

1. Before the draft, read the raw Docs JSON and record every link in section 3 as `{label, url}` in `references.links.json` next to the script.
2. Build section 3 as a numbered list with the same labels.
3. After `save()`, restore each link with a targeted text-style patch: read the fresh body, find the paragraph that contains exactly one occurrence of the label, apply `updateTextStyle` with `textStyle: {"link": {"url": ...}}` over the label range, then read back and confirm every URL.
4. Use one fresh raw read per patch and pass `requiredRevisionId`; indices shift after every write.
5. Halt when a label matches zero paragraphs or more than one. Never guess the anchor.
6. Smart chips cannot be read or written through the Docs API. If section 3 uses chips, tell the user they must be re-added in the Docs UI after regeneration; do not silently drop them.

```bash
gwscli docs update_doc --documentId="DOCUMENT_ID" \
  --requests='{"updateTextStyle":{"range":{"startIndex":123,"endIndex":130},"textStyle":{"link":{"url":"https://example.com"}},"fields":"link"}}' \
  --writeControl='{"requiredRevisionId":"REVISION_ID"}'
```

### Document history row (precise insert)

The Document history table sits above the regeneration marker and is preserved, but the wrapper cannot edit it, so a row must be inserted with a targeted patch.

1. Keep `doc_history.json` next to the script with one row per regeneration: version, date, author, sections changed, status.
2. After the body save, read the raw JSON; locate the Document history heading and the first table after it; confirm the table column count matches the ledger.
3. Insert exactly one row at the end of that table (`insertTableRow` below the last row), then write the ledger values into the new cells with `insertText`, highest cell index first, copying the formatting of the row above.
4. Read back and confirm the row count increased by one, the values match, and no existing row changed.
5. Halt on a missing table, a column mismatch, or any change to an existing row. Never rebuild or delete the history table.

### Diagrams (drawio and images)

The builder inserts raster images only. It cannot embed a drawio source, and an inline drawing in the document cannot be read back as a diagram.

1. Before saving, check the artifacts directory for an existing `.drawio` source for each diagram. When it exists, render it to PNG and add it with `add_image`, then continue.
2. Otherwise read the raw JSON and inventory every inline image by the heading it sits under and by its description or alt text.
3. When the description stores the diagram source, extract it, save it next to the script as `<name>.drawio`, render it to PNG (`drawio --export --format png --output <name>.png <name>.drawio`), and add it with `add_image(path=<png>, name=<name>, alt=<description>)` plus a figure caption.
4. When the inline image has no recoverable source, download it from its Drive ID (`contentUri` or `sourceUri`) into the artifacts directory and add it with `add_image`.
5. Keep the `.drawio` source and the rendered PNG next to the script. The script is the source of truth; the document is one of its products.
6. When a diagram exists in the document but cannot be recovered, halt and ask the user to export it. Never replace a diagram with a text placeholder and never drop it silently.
7. Verify the image count after save. A missing or extra image is a failed update.

### Draft review gate

Present in the chat, before any write:

1. The full body as Markdown, section by section.
2. The change summary.
3. The planned Document history row.
4. The link restoration list and the diagram list.

Wait for explicit approval. If the user edits the text, revise the draft and show the affected sections again; approval does not carry over to a revision the user has not seen.

### Change summary format (artifact 2)

`Section X.X : Description of changes.` One line per changed section, at most 20 words after the colon, one sentence. Write it as a Markdown list and save it as `<document>_changelog.md`. Cover every changed section once; add no introduction and no recap.

### Update sequence

1. Check preconditions and establish the current state.
2. Read the live document; capture links and diagrams.
3. Write the discrepancy report; run the interview gate; stop for answers.
4. Rewrite the generation script body; run the `no-ai-slop` pass; check self-containment.
5. Run the draft review; obtain explicit approval.
6. Run the wrapper writer and save.
7. Restore links; insert the Document history row; run `document.verify()` and the read-back checks for links, history row, images, and headings.
8. Deliver the document URL, the discrepancy report, and the change summary.

## Report architecture (mandatory)

The standard corporate report structure. **The user chooses the body language; title-page fields are in English.** Section 1 of `references/writing_guidelines.md` assumes English narrative, so the user's chosen language takes precedence over that section.

```
Document history
Verification
Contents
1. Introduction
2. Purpose
3. References
4. Abbreviations/Definitions
5. Report results
6. Conclusions
    6.1. Verification conclusions
```

Section guidelines:

- **Document history**: version, date, author, description of change — often as a small table.
- **Verification**: table of verification/approval roles (Author, Verified by, Approved by) with names and dates.
- **Contents**: auto-generated by Google Docs from headings — no manual work needed.
- **Introduction** — 2-3 sentences: what the document is about, for whom, what problem it solves.
- **Purpose** — the clear goal of the document.
- **References** — mandatory link to the Hubstaff task; internal resources as chips with description; remove internal links from client-facing documents. No raw URLs anywhere: use a meaningful short label plus a link. If the exact target document is not known at generation time, leave a placeholder (`Short label - [link]`) instead of inventing full official titles. Format the References section as a **numbered list** — a numbered list only, never a bulleted list.
- **Abbreviations/Definitions** — glossary of specific terms used. Render as a **glossary table** via `add_glossary_table()`: borderless, no header row, bold first column, left-aligned, **NO caption above it** (review rule #3). Do NOT use a bordered data table with a header row here. Do not put a terminal period after a definition or expansion; glossary entries are fragments, not sentences. Correct: `Nav2 | ROS 2 navigation stack`; incorrect: `Nav2 | ROS 2 navigation stack.` Apply the same rule to acronyms and release names, e.g. `Jazzy | ROS 2 Jazzy Jalisco distribution release` (not `...release.`). Check the glossary in both directions: every entry listed in section 4 must actually be used in the report, and every abbreviation, acronym, or defined term used in the report must be included in section 4.
- **Report results** — the main body: methodology, results, analysis, visualization. Prefer prose over tables for descriptive content; use tables only for genuinely tabular data.
- **Conclusions** — what the data means, recommendations, limitations.

## Document formatting rules (mandatory)

Sources: **Canyon "Verification of documents"** (22 Aug 2023) and **AL Handbook по написанию отчетов** (Jan 29, 2025), both in the `docs_refference` folder on Drive.

### Templates and front matter
- All documents are built on company templates (CD_* / AL_*); never rebuild or restyle the front page — only fill its fields (Document name, Project, Version, Author, Date, Designed by, Document type).
- The **Document history** table records every change: what changed (with section/table/figure numbers), author, date, version, and verification status.
- Verification status values (dropdown): `Not verified` / `In progress` / `Under review` / `Verified`.

### Text
- One font only — the template's font; consistent, readable sizes; never mix fonts in one document.
- Headings only via the template's Heading styles, numbered with a trailing dot on every level (`5.`, `5.1.`, `5.1.2.` — never `5.1`); never manual bold-as-heading. This drives the auto-generated table of contents.
- Body paragraphs **justified**; captions follow their alignment rules (tables left, figures center); short standalone lines and placeholders may be centered.
- Bold = key emphasis only; italic = explanations; monospace = code/identifiers.
- Uniform paragraph format (identical indents and spacing) throughout the document.
- **Numbered lists for sequences, bulleted lists for enumerations** — always real Word lists via the module (review rule #6).

### Tables
- **Data tables** (`add_table`): bold header row on a subtle background fill; **all cells left-aligned with zero indent**; header row repeats on every page; compact — details go to an appendix/Sheet; no merged cells. Captioned above with `add_table_caption` (left-aligned; label `Table N.` bold, caption text not italic).
- **Glossary tables** (`add_glossary_table`): borderless, no header row, bold first column, left-aligned, **no caption**.
- Every data table and figure is captioned and numbered: `Table N. - Description`, `Figure N. - Description` — sequential, referenced from the body text. The numbering label part is **bold** in both table and figure captions; caption text is not italic.
- Prefer prose paragraphs over tables for descriptive content.

### Links and references
- No raw URLs. Internal resources → chips/named links with a short description; external → named link with description. In client-facing documents remove internal links, keeping names and descriptions.
- Unknown targets at generation time → placeholder `Short label - [link]`; never invent full official document titles.
- Images/tables/graphs are centered on the page with equal side margins; readers must understand what is shown (captions, markers).

### Review workflow
- Proofread before delivery; **check the review-rule checklist** (heading dots, caption alignments, non-italic captions, caption zero-indent, numbered reference list, no glossary captions, no terminal periods in glossary definitions/expansions, bidirectional glossary coverage, real lists, uniform table cell casing, clean cell indents) — these are the items reviewers flagged.
- Verify structure and formatting via `gwscli docs read_doc` after upload.
- Complete the Google Docs **approval request** flow in the Docs UI: approval locks the file; request approval again after any post-approval edit. The current gwscli Docs commands cover reading and batch updates, not approval requests.

## Workflow

When the user asks to update an existing document, follow "Updating an existing document after implementation changes" instead of Steps 1-4.

### Step 1. Reconnaissance
1. Search Google Drive for an existing template or unfinished document with `gwscli drive search_files --query="title contains 'keyword'"`. Direct CLI use is limited to Drive lookup because the wrapper does not provide Drive search.
2. Resolve exactly one target document ID, then read its current content through `read_document(document_id)` or the wrapper's read CLI. If multiple files match, ask the user which ID to use.
3. Confirm that the target is a native Google Doc created from the user-selected corporate template. The user fills the title-page fields; the report workflow leaves that front matter unchanged.
4. If the user references the AL Handbook or report examples, locate and consult them from the `docs_refference` folder.

### Step 2. Prepare content LOCALLY
1. Aggregate all data locally (awk/python) — never load raw CSVs into context.
2. Build summary tables.
3. Write the text of all sections.

### Step 3. Generate and save the document
1. Create a local script exposing `build(document)` and define every section through `document.builder`. To revise sections 3 or 4.1, change their blocks in this script and regenerate the complete body; there is no separate patch API.
2. Confirm the target document ID, title, regeneration marker, and intended changes with the user. Obtain explicit confirmation immediately before any remote write.
3. With the wrapper venv activated, run the script runner `gwscli-wrapper-writer`. Add `--start-marker` or `--tab-id` when required. The runner opens the document, calls `build(document)`, saves once, and runs `document.verify()`.
4. Treat a failed save or verification as a stop condition. Inspect the error and current document before another attempt; do not automatically repeat a partially completed multi-stage save.

### Step 4. Verification

Apply the preserved review workflow through the wrapper: `document.verify()` and the wrapper read-back below replace the legacy raw read command and upload terminology. Automated checks do not replace visual review in the Docs UI.

- Require every check returned by `document.verify()` to pass. The script runner returns a nonzero status when any check fails.
- Read the resulting content through the wrapper when a separate content review is needed:
  ```bash
  source /path/to/gwscli-wrapper/.venv/bin/activate
  gwscli-wrapper \
    --document-type=docs \
    --document-id="DOCUMENT_ID" \
    --output="/tmp/report-after.md"
  ```
- Compare the front matter with the pre-save state and check the generated content against the review-rule checklist. Perform visual review in the Docs UI because the read-back checks cannot judge every aspect of pagination and appearance.
- Pass the existing document URL to the user for review; no new file ID is created.

## Notes

- Do not invoke `scripts/generate_report.py`, `python-docx`, raw `gwscli drive create_file`, or raw `gwscli docs update_doc` for the report body. Use `builder.add_image(...)` for images; the wrapper owns the Drive upload, Docs reads, request construction, writes, and verification.
- Two targeted patches are the only permitted direct Docs writes: link restoration on reference labels and the Document history row insert. Both are style or row operations guarded by a fresh read, `requiredRevisionId`, and a read-back check. Never use a direct write for body content.
- **Never rebuild the title page.** Start with a native Drive copy of the template and replace content only from the first Heading 1 or explicit marker onward.
- The save pipeline reads the current document before each write because Google Docs assigns and shifts indices on the server. Do not store document indices in report scripts or builder blocks.
- The wrapper uses staged read/delete/read/insert/read/format operations with revision checks. These stages are not one transaction, so a later failure must be reported and inspected rather than hidden or blindly retried.
- The wrapper never starts `gwscli auth login`. If `gwscli` is unavailable, authentication fails, or access is denied, halt and ask the user to resolve access manually in their own terminal.
- Document language: chosen by the user for the body; title-page fields in English.
- Complete template copying, title-page data entry, hyperlinks, and approval requests outside the wrapper in the Docs UI. Body images are inserted by `builder.add_image(...)`; the current builder supports the report body features listed in this skill only.
