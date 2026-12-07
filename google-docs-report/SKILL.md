---
name: google-docs-report
description: Creates content for corporate documentation, use it when the user asks to create a report (создать отчет на тему...)
---

# Google Docs Report Creation

Create corporate reports and documents through `gwscli-wrapper`, following the company's report architecture and minimizing unnecessary Workspace API calls.

## When to use

- User asks to create a report, corporate document, or formal write-up in Google Docs/Drive
- Data comes from CSVs, logs, or measurement results that need aggregation
- A report must follow the standard corporate structure (Document history → Verification → Contents → Introduction → Purpose → References → Abbreviations → Report results → Conclusions)

## Core principles

### 1. The working path: regenerate an existing Google Doc through the wrapper (critical)

**Use `gwscli-wrapper` to regenerate the body of an existing native Google Doc in place.** Do not generate a local `.docx`, upload a replacement, or construct Docs API requests in the report script.

**The required path is:**
1. The user creates a native Google Doc from the chosen corporate template in Drive and provides its document ID. The wrapper does not copy the template, create a new document, or fill title-page fields.
2. Open the document with `DocumentSession.open()`, then use `document.builder` to define the complete report body from the first Heading 1 onward.
3. Call `document.save()` after explicit user confirmation. The wrapper replaces only the generated body, preserving the document ID and all front matter before the regeneration marker.
4. Call `document.verify()` and review the read-back result before delivery.

This path retains the corporate front page and avoids reconstructing its tables and layout. Only `save()` performs remote writes; builder calls only assemble and validate blocks in memory.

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
4. Create native headings, justified paragraphs, Google Docs lists, data tables, borderless glossary tables, captions, and page breaks. Data-table columns default to equal shares of the usable text width when the document exposes its page dimensions.

Make the wrapper importable by installing it in an isolated environment or by setting `PYTHONPATH` to the directory containing the `gwscli_wrapper` package. Use Python 3; do not assume a `python` executable exists.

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
PYTHONPATH=/path/to/gwscli-wrapper python3 -m gwscli_wrapper.writing_docs.document_writer \
  --document-id="DOCUMENT_ID" \
  --script="/path/to/report.py"
```

Pass `--start-marker="Existing marker"` when the first Heading 1 is not the intended regeneration point. Pass `--tab-id="TAB_ID"` for a multi-tab document. Never call `save()` inside `build()` when using the runner, because that would write twice.

The current builder does not insert images, create hyperlinks, copy templates, or populate front-matter fields. Use named-link placeholders such as `Short label - [link]` when a target is unknown, and complete unsupported front-matter, image, hyperlink, and approval operations in the Docs UI rather than bypassing the wrapper with raw Docs updates.

### 4. Review comments implemented in `gwscli-wrapper` (document-review revision)

These rules came from a document review round; the wrapper now enforces them, and the model must not undo them:

1. **No redundant indents inside table cells.** Cell paragraphs can inherit a first-line indent, which shows as a stray gap in every cell. The wrapper's table writer zeroes `indentStart`, `indentFirstLine`, and cell paragraph spacing. If you build a table by hand, do the same.
2. **Heading numbering convention: a trailing dot on EVERY level.** Correct: `5.`, `5.1.`, `5.1.2.` — Incorrect: `5.1` (no dot), `5.1)`. Verify every heading before delivery.
3. **Glossary/definition tables (Abbreviations, Definitions) are transparent (borderless) tables and must NOT carry a caption/name above them.** Never call `add_table_caption` before `add_glossary_table`; the section headings 4.1/4.2 are the only label they get. Data tables DO get captions.
4. **Figure captions are CENTER-aligned** — use `add_figure_caption()`. In both caption helpers the **label part (`Table N.` / `Figure N.`) is bold + italic**, the description is italic (review round 2).
5. **Table captions are LEFT-aligned** — use `add_table_caption()`.
6. **Lists must be REAL Google Docs lists, not fake text prefixes.** A manual `• item` or `1. item` string in a plain paragraph is not a list object, so it cannot be extended or renumbered as a list. The wrapper creates native lists with `createParagraphBullets` and explicit bullet presets. Never regress to text-prefix "lists".
7. **All text inside tables is left-aligned** — enforced by the wrapper's table writer for both data and glossary tables.
8. **Captions carry zero first-line and left indentation.** Caption paragraphs can inherit the Normal style's first-line indent; a LEFT caption then lands off the margin and a CENTER caption sits off the page centre. The wrapper's paragraph writer zeroes `indentStart` and `indentFirstLine` explicitly. If you build a caption by hand, do the same.

Before drafting report content, read `references/writing_guidelines.md` and `references/writing_guidelines2.md`. Their content and presentation rules remain authoritative. Any mention of `scripts/generate_report.py` in those references is legacy implementation wording: use the identically named methods on `document.builder` instead, without changing the referenced guidelines.

## Report architecture (mandatory)

The standard corporate report structure. **The model language of the document body is Russian** (unless the user specifies otherwise); title-page fields in English.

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
- **References** — mandatory link to the Hubstaff task; internal resources as chips with description; remove internal links from client-facing documents. No raw URLs anywhere: use a meaningful short label plus a link. If the exact target document is not known at generation time, leave a placeholder (`Short label - [link]`) instead of inventing full official titles.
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
- **Data tables** (`add_table`): bold header row on a subtle background fill; **all cells left-aligned with zero indent**; header row repeats on every page; compact — details go to an appendix/Sheet; no merged cells. Captioned above with `add_table_caption` (left-aligned; label `Table N.` bold+italic, description italic).
- **Glossary tables** (`add_glossary_table`): borderless, no header row, bold first column, left-aligned, **no caption**.
- Every data table and figure is captioned and numbered: `Table N. - Description`, `Figure N. - Description` — sequential, referenced from the body text. The numbering label part is **bold + italic** in both table and figure captions.
- Prefer prose paragraphs over tables for descriptive content.

### Links and references
- No raw URLs. Internal resources → chips/named links with a short description; external → named link with description. In client-facing documents remove internal links, keeping names and descriptions.
- Unknown targets at generation time → placeholder `Short label - [link]`; never invent full official document titles.
- Images/tables/graphs are centered on the page with equal side margins; readers must understand what is shown (captions, markers).

### Review workflow
- Proofread before delivery; **check the review-rule checklist** (heading dots, caption alignments, caption zero-indent, no glossary captions, no terminal periods in glossary definitions/expansions, bidirectional glossary coverage, real lists, clean cell indents) — these are the items reviewers flagged.
- Verify structure and formatting via `gwscli docs read_doc` after upload.
- Complete the Google Docs **approval request** flow in the Docs UI: approval locks the file; request approval again after any post-approval edit. The current gwscli Docs commands cover reading and batch updates, not approval requests.

## Workflow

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
3. Run the wrapper's script runner with `PYTHONPATH` pointing to the wrapper root. Add `--start-marker` or `--tab-id` when required. The runner opens the document, calls `build(document)`, saves once, and runs `document.verify()`.
4. Treat a failed save or verification as a stop condition. Inspect the error and current document before another attempt; do not automatically repeat a partially completed multi-stage save.

### Step 4. Verification

Apply the preserved review workflow through the wrapper: `document.verify()` and the wrapper read-back below replace the legacy raw read command and upload terminology. Automated checks do not replace visual review in the Docs UI.

- Require every check returned by `document.verify()` to pass. The script runner returns a nonzero status when any check fails.
- Read the resulting content through the wrapper when a separate content review is needed:
  ```bash
  PYTHONPATH=/path/to/gwscli-wrapper python3 -m gwscli_wrapper \
    --document-type=docs \
    --document-id="DOCUMENT_ID" \
    --output="/tmp/report-after.md"
  ```
- Compare the front matter with the pre-save state and check the generated content against the review-rule checklist. Perform visual review in the Docs UI because the read-back checks cannot judge every aspect of pagination and appearance.
- Pass the existing document URL to the user for review; no new file ID is created.

## Notes

- Do not invoke `scripts/generate_report.py`, `python-docx`, `gwscli drive create_file`, or raw `gwscli docs update_doc` for the report body. The wrapper owns Docs reads, request construction, writes, and verification.
- **Never rebuild the title page.** Start with a native Drive copy of the template and replace content only from the first Heading 1 or explicit marker onward.
- The save pipeline reads the current document before each write because Google Docs assigns and shifts indices on the server. Do not store document indices in report scripts or builder blocks.
- The wrapper uses staged read/delete/read/insert/read/format operations with revision checks. These stages are not one transaction, so a later failure must be reported and inspected rather than hidden or blindly retried.
- The wrapper never starts `gwscli auth login`. If `gwscli` is unavailable, authentication fails, or access is denied, halt and ask the user to resolve access manually in their own terminal.
- Document language: Russian (body), English (title-page fields) — unless the user specifies otherwise.
- Complete template copying, title-page data entry, hyperlinks, images, and approval requests outside the wrapper in the Docs UI. The current builder supports the report body features listed in this skill only.
