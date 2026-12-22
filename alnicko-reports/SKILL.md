---
name: alnicko-reports
description: Build Alnicko corporate reports in Google Docs from an exact company template with house formatting. Use when creating or updating an Alnicko report with the alnicko_reports package; covers template lookup/copy, reading bundled heading-structure references, composing formatted blocks, saving, and verification.
---

# Alnicko Reports

`alnicko_reports` is a thin layer on top of `gwscli-wrapper`. It has two jobs:

1. Copy an exact Alnicko Google Docs template so the title page and front matter are preserved.
2. Apply Alnicko house formatting to blocks that the agent composes from a template-derived structure reference.

It deliberately does **not** enforce section presence, section order, heading numbering, heading text, or report type. The agent owns the document outline by following the matching structure reference.

## Quick start

```python
from alnicko_reports import AlnickoReportWriter, TemplateInserter, TemplateMap

copied = TemplateInserter(TemplateMap.default()).insert(
    template_name="AL: Report_(Vert)",
    title="Software verification report",
    parent_id="DRIVE_FOLDER_ID",
)

writer = AlnickoReportWriter.open(copied.document_id)
writer.heading("1. Introduction", level=1)
writer.paragraph("Report introduction text.")
writer.heading("5. Report results", level=1)
writer.data_table(
    ["Parameter", "Value"],
    [["Supply voltage", "3.3 V"]],
    caption_label="Table 1.",
    caption_description="Measured parameters",
)
writer.save()
checks = writer.verify()
```

## Agent workflow

### 1. Pick the exact template name

Call `TemplateMap.default()` and choose from `names()`. Names are exact, including capitalization, punctuation, and any trailing spaces. `resolve(name)` does no fuzzy or case-insensitive matching and raises `AlnickoReportError` for unknown names.

### 2. Copy the template

`TemplateInserter.insert(template_name, title, parent_id)` resolves the exact name, copies the template through `DocumentCopier.copy_file`, and returns `CopiedDocument`. This is a remote Drive write and requires a non-empty `parent_id`. The copied template retains its approved title page, fonts, page setup, and front matter.

### 3. Read the matching structure reference

Open `references/structures/index.md` from the installed `alnicko_reports` package (for example `alnicko_reports/references/structures/index.md` or `importlib.resources.files("alnicko_reports") / "references/structures/index.md"`). Find the exact template name in the index table and read the linked Markdown file.

Each structure file gives:

- exact template names covered by that structure family;
- the heading outline in order with heading level (`HEADING_1`–`HEADING_6`), exact heading text, and numbering style;
- variant notes, optional/conditional sections, and capitalization differences;
- template artifacts such as empty `HEADING_1` paragraphs that must not be emitted;
- where front matter ends and regeneration begins.

Use the exact heading text and levels from that file. Write any numbering into the heading text, for example `5.`, `5.1.`, `5.1.2.`, matching the reference. Do not invent sections that the template does not contain. The index covers all 55 report-like templates in `references/templates.json`; non-report families are deferred until references are requested for them.

### 4. Compose and format the body

Open the copied document with `AlnickoReportWriter.open(copied.document_id)`. Every block method applies `HouseStyle` formatting automatically. Call blocks in the order required by the structure reference; the writer accepts any order and any heading level 1–6.

| Method | What it adds / does | Important rules |
| --- | --- | --- |
| `heading(text, level=1)` | Real Google Docs Heading 1–6 paragraph with configured font size | Supply final heading text, including numbering; levels 1–6 only; network-free |
| `paragraph(text, *, alignment="JUSTIFIED")` | Body paragraph with configured body font size | Default alignment is justified; network-free |
| `linked_paragraph(runs, *, alignment="JUSTIFIED")` | Paragraph with mixed text/link runs | Runs accept strings, `{text, url}` mappings, or `(text, url)` pairs; network-free |
| `data_table(headers, rows, *, caption_label, caption_description, column_widths=None)` | Left-aligned caption above a formatted data table | Caption label and description must be non-empty; supply `Table N.` yourself; header row is bold, filled, and repeats; cells are left-aligned with zero indent |
| `glossary_table(entries, *, column_widths=None)` | Captionless, headerless, borderless two-column table with bold first column | Entries are term/definition pairs (or a mapping); values must be non-empty and must not end with a terminal period; adds no caption |
| `figure(path, *, caption_label, caption_description, name=None, alt="", max_width_pt=None)` | Centered image followed by a centered figure caption | **Remote write:** uploads the image to Drive at call time; caption is validated before upload; `Figure N.` labels are caller-supplied |
| `bullet_list(items)` | Native bulleted Docs list | Real list object with configured body size; never type bullet prefixes |
| `numbered_list(items)` | Native numbered Docs list | Real list object with configured body size; never type numeric prefixes |
| `link_list(items, *, ordered=False)` | Native list whose items carry hyperlinks | `ordered=True` uses numbered preset; otherwise bulleted |
| `page_break()` | Page break block | Network-free |
| `save()` | Regenerates the body from the first Heading 1 onward | **Remote write:** only call after confirmation; preserves title page/front matter |
| `verify()` | Generic read-back verification | Returns `DocumentSession.verify()` checks; does not check section completeness, order, or numbering |

Example with glossary, lists, and figure:

```python
writer.heading("4. Abbreviations, acronyms and definitions", level=1)
writer.heading("4.1. Abbreviations and acronyms", level=2)
writer.glossary_table(
    [
        ("Nav2", "ROS 2 navigation stack"),
        ("EKF", "Extended Kalman filter"),
    ]
)

writer.paragraph("Key findings:")
writer.bullet_list(["First observation", "Second observation"])

writer.heading("6. Conclusions", level=1)
writer.figure(
    "/tmp/response.png",
    caption_label="Figure 1.",
    caption_description="Measured response over time",
    alt="Response plot",
)
```

### 5. Save and verify

After the user confirms the body, call `writer.save()`. Only `save()` regenerates the document body; `figure()` is the only other method with a remote side effect during authoring. Then call `writer.verify()` and review the returned checks. For generic document mechanics beyond this facade, use `gwscli-wrapper` directly.

## Interface reference

### `TemplateMap`

- `TemplateMap(entries=None)` / `TemplateMap.default()` loads the bundled `references/templates.json` through `importlib.resources`; passing a mapping creates a custom map.
- Validates a non-empty flat mapping of exact non-empty template names to non-empty Drive file IDs, and rejects duplicate JSON keys.
- `resolve(name) -> str` returns the Drive file ID or raises `AlnickoReportError`.
- `names() -> tuple[str, ...]` returns sorted exact template names.

### `TemplateInserter`

```python
TemplateInserter(
    template_map,
    copier=None,
    *,
    timeout=30,
    executable=None,
)
```

- `insert(template_name, title, parent_id) -> CopiedDocument`
- Validates non-empty `title` and `parent_id`, resolves the exact template name, then calls `copier.copy_file(file_id, title, parent_id=parent_id)`.
- Construction performs no copy; the copy happens only when `insert()` is called.
- Defaults to `DocumentCopier(timeout=timeout, executable=executable)` when no copier is passed.

### `HouseStyle`

`HouseStyle` is an immutable formatting policy with defaults:

| Field / profile | Default |
| --- | --- |
| `font_family` | `None` (inherit the template's font) |
| `body_font_size` | `11.0` pt |
| `heading_font_sizes` | `(16.0, 14.0, 12.0, None, None, None)` for Heading 1–6; `None` inherits normal size |
| `caption_font_size` | `11.0` pt |
| `table_font_size` | `10.0` pt |

Derived profiles exposed as properties/methods:

- `body_text_style`, `body_paragraph_style` (justified)
- `heading_text_style(level)`
- `table_caption_style` (left-aligned, zero indent, label bold/non-italic, description regular/non-italic)
- `figure_caption_style` (same text styling, centered, zero indent)
- `data_table_style` (bold filled header, 0.5 pt borders, repeating header, left-aligned zero-indent cells, zero cell spacing)
- `glossary_table_style` + `glossary_first_column_text_style` (borderless, left-aligned zero-indent cells, bold first column)
- `bullet_list_style`, `numbered_list_style` (native list presets with body text size)

Pass a custom immutable `HouseStyle(...)` to `AlnickoReportWriter(session, style=...)` or `AlnickoReportWriter.open(..., style=...)` to change sizes or set a font-family override. Invalid values raise `AlnickoReportError`.

### `AlnickoReportWriter`

```python
AlnickoReportWriter(
    session,                 # an existing DocumentSession
    *,
    style=HouseStyle(),
)

AlnickoReportWriter.open(
    document_id,
    *,
    style=HouseStyle(),
    start_marker=None,
    tab_id=None,
    timeout=30,
    executable=None,
)
```

- Construction performs no write; `open()` performs only the read-only `DocumentSession.open()` fetch.
- All block methods return the writer for chaining.
- `save()` returns the `DocumentSession.save()` result; `verify()` returns the `DocumentSession.verify()` result.

### Errors and remote-write boundaries

- `AlnickoReportError` subclasses `GwscliError` and is raised for Alnicko validation failures (unknown template names, invalid captions, empty glossary values, terminal periods, invalid style values).
- Generic CLI, transport, authentication, and document-session failures propagate as `GwscliError`.
- Remote writes: `TemplateInserter.insert()` copies a file; `figure()` uploads an image; `save()` updates the document. Everything else is in-memory until `save()`.
- Never launch `gwscli auth login` from code or tests. If authentication or access fails, stop and report it for manual resolution.
- Never rebuild or restyle the title page or front matter; body regeneration starts at the first Heading 1 or an explicit `start_marker`.

## Bundled files

```text
alnicko_reports/
├── __init__.py
├── errors.py
├── house_style.py
├── report_writer.py
├── template_map.py
├── template_inserter.py
└── references/
    ├── templates.json
    ├── template-structures.json
    └── structures/
        ├── index.md
        ├── standard_report_en.md
        ├── standard_report_uk.md
        ├── design_input_requirements.md
        ├── tech_task.md
        ├── test_plan.md
        ├── test_report.md
        ├── client_summary.md
        ├── speck_design_report.md
        ├── is_report.md
        └── legacy_report.md
```
