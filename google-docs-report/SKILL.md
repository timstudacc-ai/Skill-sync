---
name: google-docs-report
description: Creates content for corporate documentation and updates existing documents after implementation changes, use it when the user asks to create a report (создать отчет на тему...) or bring an existing report in line with the repository
---

# Google Docs Report Creation

Create corporate reports in Google Docs following the company report architecture, the corporate presentation rules, and the `gwscli-wrapper` workflow.

## Writing layer (separate, not defined here)

This skill contains only company-specific instructions: the report structure, corporate templates and front matter, house layout and caption conventions, glossary and link policy, document language, and the Google Docs tooling workflow. General writing quality is provided by the separate general documentation writing guidelines layer.

## When to use

- User asks to create a report, corporate document, or formal write-up in Google Docs/Drive
- Data comes from CSVs, logs, or measurement results that need aggregation
- A report must follow the standard corporate structure (Document history → Verification → Contents → Introduction → Purpose → References → Abbreviations → Report results → Conclusions)
- User supplies an existing document ID and asks to update the document so it matches the current implementation

## Environment and installation


`gwscli-wrapper` is a Python project with its own virtual environment. Its layout is `pyproject.toml` plus `src/gwscli_wrapper/`, the distribution name is `gwscli-wrapper`, and the import package is `gwscli_wrapper`. Run everything inside the project venv; never use a global `python`.
```bash
cd /path/to/gwscli-wrapper
python -m pip install -e .
source .venv/bin/activate
```

The editable install registers two console scripts: `gwscli-wrapper` (read) and `gwscli-wrapper-writer` (write). Always activate the venv before running either, and keep it active for every wrapper command in a session. Python 3.10 or newer is required. `Pillow` is a declared dependency and is installed by `pip install -e .`. `gwscli` itself must already be on `PATH`; the wrapper shells out to it.
## Core principles

## 1. Report architecture (mandatory)

Every corporate report uses this fixed skeleton:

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

Section requirements:

- **Document history**: version, date, author, description of change; usually a small table. Every change records what changed (with section, table, or figure numbers), author, date, version, and verification status.
- **Verification**: a table of approval roles (Author, Verified by, Approved by) with names and dates.
- **Contents**: generated automatically from headings; never typed by hand.
- **Introduction**: 2 to 3 sentences: what the document is, for whom, what problem it solves.
- **Purpose**: the clear goal of the document.
- **References**: a mandatory link to the Hubstaff task; internal resources as chips or short named links with a description; internal links removed from client-facing documents. No raw URLs: a meaningful short label plus a link. If the target is unknown at creation time, leave the placeholder `Short label - [link]` rather than inventing a full official title.
- **Abbreviations/Definitions**: a glossary of the specific terms used in the report. Use the glossary table format in section 5. Check coverage in both directions: every glossary entry appears in the report, and every abbreviation or defined term in the report appears in the glossary.
- **Report results**: methodology, results, analysis, visualization. Prefer prose over tables for descriptive content; use tables only for genuinely tabular data.
- **Conclusions**: what the data means, recommendations, limitations.
- **6.1 Verification conclusions**: the verification-specific conclusion subsection.

## 2. Corporate templates and front matter

- All documents are built on the company templates (`CD_*` and `AL_*`). The template carries the approved page setup, fonts, and title page.
- Never rebuild or restyle the front page. Fill only its fields: Document name, Project, Version, Author, Date, Designed by, Document type.
- Body content is replaced or extended from the first Heading 1 onward; everything before that point is preserved.
- Verification status uses this exact dropdown set: `Not verified`, `In progress`, `Under review`, `Verified`.

## 3. Document language

- The report body is written in Russian; title-page fields are in English, unless the user specifies otherwise.
- Established English technical terms (Wi-Fi, MQTT, RTOS, QoS, EEPROM, CPU, PCB) stay in canonical form, never translated or transliterated, even inside Russian text.
- When the user, an existing template, or the document being continued requires another language, apply every non-language-specific rule of this skill unchanged.

## 4. Layout, captions, and tables (house style)

- Body paragraphs are justified. Table captions are left-aligned; figure captions are centered; short standalone lines and placeholders may be centered.
- In every caption, the label part (`Table N.` or `Figure N.`) is bold, the description is regular text, and the caption reads `**Table N.** - Description`. The description is never bold and never italic.
- Captions carry zero first-line and left indentation, so a left caption sits on the margin and a centered caption sits on the page center.
- Data tables are captioned above the table. Glossary tables carry no caption.
- All text inside tables is left-aligned with zero indent; body-paragraph indents must not leak into cells.
- Data tables use a bold header row on a subtle background fill, repeat the header row on every page, contain no merged cells, and stay compact; details move to an appendix or a spreadsheet.
- Images, tables, and graphs are centered with equal side margins.
- One font only, the template's font, with consistent readable sizes. Bold is for key emphasis only, italic for explanations, monospace for code and identifiers. Paragraph formatting is uniform across the document.
- Number every heading level with a trailing dot: `5.`, `5.1.`, `5.1.2.`. Never `5.1` or `5.1)`. Reviewers flagged this repeatedly.
- Use the template's real Heading styles for every heading; never bold body text styled to look like a heading.
- Use the `Title` style only for the document title, never for section headings.
- Numbered lists for sequences, bulleted lists for enumerations; always real list objects, never typed prefixes.

## 5. Glossary table format

- Glossary tables are borderless (transparent), have no header row, have a bold first column, and are left-aligned.
- A glossary table has no caption; the section heading is its only label.
- Glossary entries are fragments, not sentences: no terminal period after a definition or an expansion. `Nav2 | ROS 2 navigation stack` is correct; `Nav2 | ROS 2 navigation stack.` is not. The same rule applies to acronym expansions and release names.

## 6. Links and references

- No raw URLs anywhere.
- Internal resources become chips or short named links with a description; external resources become a named link with a description.
- In client-facing documents, remove internal links but keep their names and descriptions.
- Unknown targets get the placeholder `Short label - [link]`; never invent a full official document title.
- The reference section always contains the Hubstaff task link.

## 7. Tooling: regenerate an existing Google Doc through `gwscli-wrapper`

**Use `gwscli-wrapper` to regenerate the body of an existing native Google Doc in place.** Do not generate a local `.docx`, upload a replacement, or construct Docs API requests in the report script.

The required path:

1. The user creates a native Google Doc from the chosen corporate template in Drive and provides its document ID. The wrapper does not copy the template, create a new document, or fill title-page fields.
2. Open the document with `DocumentSession.open()`, then use `document.builder` to define the complete report body from the first Heading 1 onward.
3. Call `document.save()` after explicit user confirmation. The wrapper replaces only the generated body, preserving the document ID and all front matter before the regeneration marker.
4. Call `document.verify()` and review the read-back result before delivery.

Only `save()` performs remote writes; builder calls only assemble and validate blocks in memory. This path retains the corporate front page and avoids reconstructing its tables and layout.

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

## 8. Wrapper-enforced presentation rules

These rules came from document reviews; the wrapper enforces them, and the model must not undo them:

1. **No redundant indents inside table cells.** Cell paragraphs can inherit a first-line indent, which shows as a stray gap in every cell. The wrapper's table writer zeroes `indentStart`, `indentFirstLine`, and cell paragraph spacing. If you build a table by hand, do the same.
2. **Heading numbering convention: a trailing dot on EVERY level.** Correct: `5.`, `5.1.`, `5.1.2.`. Incorrect: `5.1` (no dot), `5.1)`. Verify every heading before delivery.
3. **Glossary/definition tables (Abbreviations, Definitions) are transparent (borderless) tables and must NOT carry a caption/name above them.** Never call `add_table_caption` before `add_glossary_table`; the section headings 4.1/4.2 are the only label they get. Data tables DO get captions.
4. **Figure captions are CENTER-aligned**; use `add_figure_caption()`. In both caption helpers the **label part (`Table N.` / `Figure N.`) is bold only**, and the description is regular text.
5. **Table captions are LEFT-aligned**; use `add_table_caption()`.
6. **Lists must be REAL Google Docs lists, not fake text prefixes.** A manual `• item` or `1. item` string in a plain paragraph is not a list object, so it cannot be extended or renumbered as a list. The wrapper creates native lists with `createParagraphBullets` and explicit bullet presets. Never regress to text-prefix "lists".
7. **All text inside tables is left-aligned**, enforced by the wrapper's table writer for both data and glossary tables.
8. **Captions carry zero first-line and left indentation.** Caption paragraphs can inherit the Normal style's first-line indent; a LEFT caption then lands off the margin and a CENTER caption sits off the page center. The wrapper's paragraph writer zeroes `indentStart` and `indentFirstLine` explicitly. If you build a caption by hand, do the same.

## 9. Workflow

### Step 1. Reconnaissance

1. Search Google Drive for an existing template or unfinished document with `gwscli drive search_files --query="title contains 'keyword'"`. Direct CLI use is limited to Drive lookup because the wrapper does not provide Drive search.
2. Resolve exactly one target document ID, then read its current content through `read_document(document_id)` or the wrapper's read CLI. If multiple files match, ask the user which ID to use.
3. Confirm that the target is a native Google Doc created from the user-selected corporate template. The user fills the title-page fields; the report workflow leaves that front matter unchanged.
4. If the user references the AL Handbook or report examples, locate and consult them from the `docs_refference` folder.

### Step 2. Prepare content locally

1. Never load raw multi-thousand-row CSVs into the model context. Aggregate all data locally (awk/python) first.
2. Build summary tables.
3. Write the text of all sections.
4. Bulky details belong in an appendix or a linked spreadsheet.

### Step 3. Generate and save the document

1. Create a local script exposing `build(document)` and define every section through `document.builder`. To revise sections 3 or 4.1, change their blocks in this script and regenerate the complete body; there is no separate patch API.
2. Confirm the target document ID, title, regeneration marker, and intended changes with the user. Obtain explicit confirmation immediately before any remote write.
3. With the wrapper venv activated, run the script runner `gwscli-wrapper-writer`. Add `--start-marker` or `--tab-id` when required. The runner opens the document, calls `build(document)`, saves once, and runs `document.verify()`.
4. Treat a failed save or verification as a stop condition. Inspect the error and current document before another attempt; do not automatically repeat a partially completed multi-stage save.

### Step 4. Verification

- Require every check returned by `document.verify()` to pass. The script runner returns a nonzero status when any check fails.
- Read the resulting content through the wrapper when a separate content review is needed:

  ```bash
  source /path/to/gwscli-wrapper/.venv/bin/activate
  gwscli-wrapper \
    --document-type=docs \
    --document-id="DOCUMENT_ID" \
    --output="/tmp/report-after.md"
  ```

- Compare the front matter with the pre-save state and check the generated content against the reviewer checklist below. Perform visual review in the Docs UI because the read-back checks cannot judge every aspect of pagination and appearance.
- Pass the existing document URL to the user for review; no new file ID is created.

### Reviewer checklist

Proofread before delivery and verify each item; these are the exact points reviewers flagged:

1. Trailing dot on every heading level (`5.`, `5.1.`, `5.1.2.`)
2. Headings use real Heading styles (table of contents builds correctly)
3. Table captions left-aligned, figure captions centered
4. Caption labels bold only; descriptions regular, not bold and not italic
5. Captions have zero paragraph indent
6. No captions above glossary tables
7. Glossary tables borderless, no header row, bold first column
8. All lists are real list objects, no typed prefixes
9. All table cells left-aligned, zero indent
10. Data tables have repeating header rows and captions
11. No terminal periods in glossary definitions and expansions
12. Glossary coverage is complete in both directions
13. No raw URLs; unknown targets use the `Short label - [link]` placeholder
14. Front matter and title page are unchanged

## 10. Company sources and domain notes

- Formatting sources: Canyon "Verification of documents" (22 Aug 2023) and the AL Handbook по написанию отчетов (29 Jan 2025), both in the `docs_refference` folder on Drive.
- AL Handbook sections used: 5.4.1.1 (Title style), 5.4.2 (avoiding excessive or insufficient data), 5.4.3 (logical sequence), 5.4.4 (terminology and style), 5.4.5 (common errors).
- Embedded-domain examples in the source material (state-machine descriptions, MQTT/Wi-Fi flows, `MXCHIP Wi-Fi module`, `M2448 non-volatile memory stage`, GOST R IEC 61000-4-2) are illustrative of the company's hardware projects, not rules for other subjects.

## 11. Hard constraints and failure handling

- Do not invoke `scripts/generate_report.py`, `python-docx`, `gwscli drive create_file`, or raw `gwscli docs update_doc` for the report body. The wrapper owns Docs reads, request construction, writes, and verification.
- **Never rebuild the title page.** Start with a native Drive copy of the template and replace content only from the first Heading 1 or explicit marker onward.
- The save pipeline reads the current document before each write because Google Docs assigns and shifts indices on the server. Do not store document indices in report scripts or builder blocks.
- The wrapper uses staged read/delete/read/insert/read/format operations with revision checks. These stages are not one transaction, so a later failure must be reported and inspected rather than hidden or blindly retried.
- The wrapper never starts `gwscli auth login`. If `gwscli` is unavailable, authentication fails, or access is denied, halt and ask the user to resolve access manually in their own terminal.
- The wrapper does not insert images, create hyperlinks, copy templates, or populate front-matter fields. Complete those operations in the Docs UI rather than bypassing the wrapper with raw Docs updates. Use named-link placeholders such as `Short label - [link]` when a target is unknown.
- Complete the Google Docs **approval request** flow in the Docs UI: approval locks the file; request approval again after any post-approval edit. The current gwscli Docs commands cover reading and batch updates, not approval requests.
- Prefer few large operations over many small ones. Build whole sections and whole tables in one step; per-cell construction is slow and leaves a half-built document when a step fails.
