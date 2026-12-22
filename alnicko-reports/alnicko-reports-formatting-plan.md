# Revised Plan: Alnicko Reports Wrapper (Formatting-Only)

## Capability check: can `gwscli-wrapper` already build structured documents?

**Result: yes. No document-structure additions are needed in `gwscli-wrapper`.**

| Requirement | Current support | Evidence |
| --- | --- | --- |
| Nested heading levels such as `5.1` and `5.1.1` | Supported | `DocumentBuilder.add_heading(text, level=1..6)` accepts levels 1–6; `_block_paragraph_specs` maps them to `HEADING_1`–`HEADING_6`. |
| Real Google Docs heading styles | Supported | `ParagraphWriter` writes `namedStyleType: HEADING_n`, so the table of contents can use real headings. |
| Arbitrary section order and hierarchy | Supported | The builder appends blocks in call order and does not require a fixed section list. |
| Automatic heading numbering | Not supported, and not required | The caller supplies numbered heading text (`"5.1. ..."`, `"5.1.1. ..."`). |
| Structure verification | Limited | `DocumentVerifier.headings_ok` checks that expected heading levels appear, not their order, text, or section completeness. |
| Preserve title page and front matter | Supported | `DocumentSession.open()` replaces content from the first `HEADING_1` (or an explicit `start_marker`) onward. `DocumentCopier` copies the template through `gwscli drive copy_file`. |

**Conclusion:** `gwscli-wrapper` can already produce any heading hierarchy required by Alnicko reports. The Alnicko layer should not add a document-structure engine; it should supply formatting plus readable structure references for the agent.

## Architecture changes

| Area | Previous plan | Revised plan |
| --- | --- | --- |
| Report-type selection | Factory (`AlnickoReportBuilderFactory`) chose a builder class per report type | Removed. The agent chooses the template by exact name and reads the matching Markdown structure reference. |
| Document structure | Code-defined `ReportSkeleton` and `SectionSpec` profiles enforced section lists and order | Removed. Structure lives in Markdown reference files under the skill's `references/structures/` folder. |
| Body authoring | Per-family builders and section mixins (`add_introduction`, `add_purpose`, etc.) | Replaced by one formatting facade, `AlnickoReportWriter`, with block methods only (`heading`, `paragraph`, `data_table`, `glossary_table`, `figure`, lists). |
| Formatting | `HouseStyle` plus section-specific helper methods | Keep `HouseStyle` as the single source for alignment, caption style, font sizes, table styles, and list styles. |
| Title page | Template copied, front matter preserved; builder populated body | Unchanged: `TemplateInserter` copies the template; title page and pre-heading front matter are not rebuilt or restyled. |
| Glossary and data tables | Section methods with caption counters and validation | Block-level formatting presets. No section knowledge, no required-section tracking, no mutable caption state unless confirmed. |
| Verification | Profile-aware `AlnickoReportVerifier` checked sections, order, and headings | Removed. Use generic `DocumentSession.verify()` plus deterministic unit tests for emitted formatting requests. |
| Report-type matching | Factory key `alnicko_report` / `canyond_dev_report` | Removed. No report-type registry or factory keys. |

## Target package layout

```text
alnicko-reports/
├── SKILL.md
├── pyproject.toml
├── src/alnicko_reports/
│   ├── __init__.py
│   ├── errors.py
│   ├── house_style.py
│   ├── report_writer.py
│   ├── template_map.py
│   ├── template_inserter.py
│   └── references/
│       ├── templates.json
│       ├── template-structures.json
│       └── structures/
│           ├── index.md
│           ├── standard_report_en.md
│           ├── standard_report_uk.md
│           ├── design_input_requirements.md
│           ├── tech_task.md
│           ├── test_plan.md
│           ├── test_report.md
│           ├── client_summary.md
│           ├── speck_design_report.md
│           ├── is_report.md
│           └── legacy_report.md
└── tests/
```

No `factory.py`, no builder classes per template family, no section mixins, and no code-defined skeleton profiles.

## Structure reference files

All 78 mapped templates are in `templates.json`. The 55 report-like templates are covered by the ten Markdown files below; the 23 non-report templates remain copy-only until a structure reference is requested for them.

| Reference file | Report templates covered | Structure summary |
| --- | ---: | --- |
| `standard_report_en.md` | 24 | Standard six-section English layout plus `AL_Report_(vert)_v2.0` and the two `TF_SonoTherm` variants. Covers `1. Introduction` through `6.1. Verification conclusions`; notes duplicated-heading artifacts and the optional `6.1` difference. |
| `standard_report_uk.md` | 2 | Ukrainian-localized standard layout: `1. Вступ` through `6.1. Висновки з верифікації`. |
| `design_input_requirements.md` | 3 | Numbered CD layout (`1. Introduction` … `5.1`/`5.2` … `6. Requirements`) and the legacy Canyon unnumbered variant. |
| `tech_task.md` | 10 | Numbered six-section layout (`5. Designation of development`, `6. Technical Requirements`) plus legacy GlinTech, ValiTech, TechFlex, and Canyon variants. |
| `test_plan.md` | 3 | CD horizontal and vertical layouts plus the legacy Canyon layout. |
| `test_report.md` | 1 | Legacy Canyon test report sequence from `Document history` through `Suggest Next Steps`. |
| `client_summary.md` | 4 | AL/CD numbered layout with `3.1`/`3.2`, `4. Развитие проекта`, `5. Контент документа`, plus the legacy Canyon variant. |
| `speck_design_report.md` | 2 | `1. Description`, `2. Definitions, Acronyms and Abbreviations`, `3. References`, `4. Test Equipment`, `5. Report results`. |
| `is_report.md` | 2 | Seven-section research-report layout with nested `1.1`, `2.1`, `3.1`/`3.2`, `4.1`/`4.2`, and `5.1`. |
| `legacy_report.md` | 4 | TechFlex, ValiTech, GlinTech, and Canyon report layouts. |

Each structure file will contain:

1. Exact template names and variants that use the structure.
2. A heading outline with order, heading level, exact heading text, and numbering style.
3. Variant notes and sections that may be optional.
4. Notes about template artifacts to ignore, such as empty heading paragraphs.
5. A note on whether the template's front matter is preserved before the first `HEADING_1` or is part of the regenerated sequence.

`index.md` will map every report-like template name in `templates.json` to its structure file so the agent can select the reference by exact template name.

Deferred non-report families: backlog (2), blank forms (2), blank templates (3), FW/SW workbooks (5), generic templates (2), meeting notes (6), terms of reference (1), and work plans (2).

## Execution steps

#### Step 1: Confirm generic structured-document support
* **Objective:** Decide whether `gwscli-wrapper` needs new structured-document features.
* **Implementation Details:** Capability check above is complete. `add_heading` already supports levels 1–6; `DocumentSession` already regenerates from the first `HEADING_1`; `DocumentCopier` already copies templates.
* **Operational Constraints:** Do not modify `gwscli-wrapper` for Alnicko structure. Consume only its public API (`DocumentSession`, `DocumentBuilder`, `styles`, `DocumentCopier`).

#### Step 2: Replace the factory architecture with a minimal package surface
* **Objective:** Remove unnecessary indirection and make the package's responsibility explicit: copy templates and apply house formatting.
* **Implementation Details:**
  - Remove the stale `alnicko-reports/factory example.py` and discard factory, report-type registry, leaf-builder, capability-mixin, and skeleton concepts from the plan.
  - Create `alnicko-reports/pyproject.toml` with distribution name `alnicko-reports`, package `alnicko_reports`, Python `>=3.10`, package data for `references/**`, and a dependency on `gwscli-wrapper`.
  - Create `alnicko_reports/__init__.py` exporting `AlnickoReportError`, `HouseStyle`, `AlnickoReportWriter`, `TemplateMap`, and `TemplateInserter`.
  - Keep `alnicko_reports/errors.py` with `AlnickoReportError(GwscliError)` for Alnicko validation errors; allow generic `GwscliError` to propagate for CLI and transport failures.
* **Operational Constraints:** Do not create a factory, report-type keys, section methods, or code-enforced section order. Do not copy generic read/write/render logic out of `gwscli-wrapper`.

#### Step 3: Implement `HouseStyle` as formatting policy only
* **Objective:** Put Alnicko block formatting in one immutable configuration object and remove formatting decisions from call sites.
* **Implementation Details:**
  - Create `alnicko_reports/house_style.py` using public style objects from `gwscli_wrapper.styles`: `TextStyle`, `ParagraphStyle`, `CaptionStyle`, `TableStyle`, `TableCellStyle`, `BorderStyle`, and `ListStyle`.
  - Provide immutable default profiles for:
    - **Body text:** justified paragraphs, configured body font size.
    - **Headings:** real Heading styles with per-level font sizes; no section names, numbering, or order encoded.
    - **Table captions:** left-aligned, zero first-line and start indent, label bold and not italic, description regular and not italic.
    - **Figure captions:** centered, zero first-line and start indent, same label/description styling.
    - **Data tables:** bold header row, subtle header fill, 0.5 pt borders, repeated header row, left-aligned cell text with zero indents and zero cell paragraph spacing.
    - **Glossary tables:** headerless (`header_rows=0`), borderless, bold first column, left-aligned, zero-indent cells, no caption.
    - **Lists:** native Docs list objects with configured body text size; bulleted for enumerations, numbered for sequences.
    - **Font sizes:** explicit values for body, headings, captions, and table text, editable in `HouseStyle`. Keep font family inherited from the template's named styles by default so the template remains the single source for typography; allow an explicit font-family override only if requested.
  - Recommended starting values from the local AL/CD template assets: body 11 pt, Heading 1 16 pt, Heading 2 14 pt, Heading 3 12 pt, Heading 4–6 inherit normal size, captions 11 pt, tables 10 pt. Confirm these before hard-coding.
* **Operational Constraints:** `HouseStyle` contains no section list, heading text, report type, or order rules. Do not modify template named styles, title-page styles, or front matter. All values remain immutable.

#### Step 4: Implement `AlnickoReportWriter` as the formatting facade
* **Objective:** Give the agent a small block-level API that always applies `HouseStyle` while leaving document structure entirely to the agent.
* **Implementation Details:**
  - Create `alnicko_reports/report_writer.py`.
  - Constructors:
    - `AlnickoReportWriter.open(document_id, *, style=HouseStyle(), start_marker=None, tab_id=None, timeout=30, executable=None)` opens a `DocumentSession` read-only.
    - `AlnickoReportWriter(session, *, style=HouseStyle())` supports tests and callers that already own a session.
  - Block methods:
    - `heading(text, level=1)`: adds a real Heading style through `DocumentBuilder.add_heading` and applies the configured heading font size. It does not generate numbers, validate ordering, or require a title.
    - `paragraph(text, *, alignment="JUSTIFIED")`: applies body font size and paragraph alignment.
    - `linked_paragraph(runs, *, alignment="JUSTIFIED")`: supports inline links using the generic wrapper's run format.
    - `data_table(headers, rows, *, caption_label, caption_description, column_widths=None)`: adds the formatted table caption above the table, then adds the table with the house data-table style. Require non-empty caption text.
    - `glossary_table(entries, *, column_widths=None)`: validates term/definition pairs, rejects empty values and terminal periods, then adds a captionless headerless borderless table with bold first column.
    - `figure(path, *, caption_label, caption_description, name=None, alt="", max_width_pt=None)`: adds a centered image with a centered figure caption. Note that `gwscli-wrapper` uploads the image to Drive at call time; this is a remote write.
    - `bullet_list(items)`, `numbered_list(items)`, `link_list(items, *, ordered=False)`: native Docs lists with house styles.
    - `page_break()`: delegates to the generic builder.
    - `save()` and `verify()`: delegate to the underlying `DocumentSession`.
* **Operational Constraints:** No `add_introduction`, `add_purpose`, `add_report_results`, or similar section methods. No required-section state, no completion tracking, no skeleton validation, and no automatic document generation. Caption labels are caller-supplied unless auto-numbering is explicitly confirmed. `save()` is the only body-regeneration write; figure insertion has the generic image-upload side effect. Never rebuild the title page or front matter. Never invoke authentication.

#### Step 5: Keep template copy separate from body authoring
* **Objective:** Preserve the company title page and front matter by copying the exact template, without coupling copy to report type or builder selection.
* **Implementation Details:**
  - `template_map.py`: `TemplateMap` loads `alnicko_reports/references/templates.json` through `importlib.resources`, validates a flat exact-name-to-ID map, exposes `resolve(name)`, `names()`, and `TemplateMap.default()`.
  - `template_inserter.py`: `TemplateInserter(template_map, copier=None, *, timeout=30, executable=None).insert(template_name, title, parent_id) -> CopiedDocument` resolves the exact template name and calls `DocumentCopier.copy_file(...)`.
  - Caller flow:
    ```python
    copied = TemplateInserter(TemplateMap.default()).insert(
        template_name="AL: Report_(Vert)",
        title="Software verification report",
        parent_id="DRIVE_FOLDER_ID",
    )
    writer = AlnickoReportWriter.open(copied.document_id)
    ```
* **Operational Constraints:** Copying is an explicit remote write and requires an explicit parent folder. Title-page fields remain template/manual content unless separately agreed. No factory, no report-type matching, no automatic copy from `AlnickoReportWriter`. Never launch `gwscli auth login`.

#### Step 6: Create the Markdown structure references
* **Objective:** Give the agent exact template-derived structure guidance without encoding it as executable profiles.
* **Implementation Details:**
  - Create `src/alnicko_reports/references/structures/` with the ten files and `index.md` listed above.
  - Derive each heading outline from `template-structures.json`; strip empty heading paragraphs and document real template variants.
  - List exact template names in `index.md` and in each file's applicability section.
  - Include examples of heading numbering from the actual templates, including localized headings.
  - Note whether the template's front matter is preserved before the first `HEADING_1` or appears in the regenerated body.
  - Add a coverage test confirming that every report-like template in `template-structures.json` appears in `index.md` and points to an existing file.
* **Operational Constraints:** These files are read by the agent, not parsed by runtime code. They contain structure and section-role guidance only; formatting rules stay in `HouseStyle`. Do not invent sections that are not present in a template; record variants explicitly. Do not add non-report reference files until requested.

#### Step 7: Update skill documentation and remove obsolete factory references
* **Objective:** Make the simplified workflow discoverable and prevent future agents from following the removed factory architecture.
* **Implementation Details:**
  - Create `alnicko-reports/SKILL.md` describing:
    1. Copy template with `TemplateInserter` / `TemplateMap`.
    2. Look up the template in `references/structures/index.md` and read the matching structure file.
    3. Compose the body with `AlnickoReportWriter` methods, supplying heading text and levels from the reference.
    4. Save after confirmation and call `verify()`.
    5. State explicitly that the wrapper enforces formatting but not section presence, order, or numbering.
  - Update `google-docs-report/SKILL.md` tooling paragraph to replace factory/builder references with `AlnickoReportWriter` and the structure-reference folder.
  - Update rule tags in `google-docs-report/SKILL.md`: heading trailing-dot/numbering is owned by the agent/reference rather than wrapper skeleton validation; font size consistency is owned by `HouseStyle`.
  - Remove stale factory plan/example references from the `alnicko-reports` directory.
* **Operational Constraints:** Keep company content rules in `google-docs-report`; avoid duplicating them in the wrapper docs. Do not change the generic `gwscli-wrapper` code.

#### Step 8: Add offline tests
* **Objective:** Verify formatting behavior, template lookup/copy, and reference coverage without touching Google services.
* **Implementation Details:**
  - `HouseStyle` tests assert exact style values for headings, body paragraphs, captions, data tables, glossary tables, and lists.
  - `AlnickoReportWriter` tests assert that methods emit the expected `gwscli-wrapper` blocks and formatting requests, including:
    - heading levels 1–6 with configured font sizes;
    - justified body text;
    - caption alignment and bold/non-italic rules;
    - captionless borderless glossary tables with bold first column;
    - data-table header repetition and left-aligned cells;
    - no section/order rejection (arbitrary heading order is accepted);
    - `save()` and `verify()` delegation;
    - construction performs no write call.
  - `TemplateMap` tests cover loading, validation, duplicate keys, unknown names, and `default()`.
  - `TemplateInserter` tests use a fake copier and verify exact-name resolution, required parent ID, and no copy on construction.
  - Reference coverage tests confirm all 55 report-like templates are mapped to existing Markdown structure files.
* **Operational Constraints:** Use fakes and mocks only; never call `gwscli`, Google Drive, or Google Docs from tests. Do not run tests or builds unless explicitly requested.

## Confirmation points and recommended defaults

| Topic | Recommended default | Reason |
| --- | --- | --- |
| Font sizes and font family | Use explicit sizes from `HouseStyle`: body 11 pt, Heading 1 16 pt, Heading 2 14 pt, Heading 3 12 pt, captions 11 pt, table text 10 pt; leave font family inherited from the template (Arial in the local template assets) | Matches the local AL/CD template assets while keeping the template's named font as the single font source. Confirm exact sizes before implementation if a different handbook value applies. |
| Reference coverage scope | Cover all 55 report-like templates with 10 category files; defer the 23 non-report templates | The wrapper is for reports; adding workbook/meeting-note/blank-form references later is low-cost and does not require code changes. |
| Reference granularity | One file per report category, with a variant table naming exact templates and exact heading sequences; `index.md` maps every template | Keeps the folder navigable while still giving the agent the exact sequence for each template variant. |
| Caption numbering | Caller supplies `Table N.` and `Figure N.` labels explicitly; writer remains stateless | Avoids mutable counters and stale numbering when content is inserted or reorganized. If automatic sequential labels are wanted, add a stateless helper instead of builder state. |
| Title-page fields | Copy the template and leave title-page field values to the template/manual Docs editing; the wrapper edits body content only | Preserves the approved front page and keeps the write boundary consistent with `DocumentSession` regeneration from the first `HEADING_1`. |

## Acceptance criteria

- `gwscli-wrapper` capability is documented: it supports arbitrary heading levels 1–6, including `5.1` and `5.1.1`, but does not auto-number or enforce section structure.
- `alnicko_reports` contains no factory, report-type registry, per-template builder classes, section mixins, code-defined skeleton profiles, or profile-aware section verifier.
- `HouseStyle` and `AlnickoReportWriter` enforce alignment, caption styling, font sizes, data-table styling, glossary-table styling, and native list formatting through public `gwscli-wrapper` APIs.
- `AlnickoReportWriter` accepts arbitrary heading text, levels, and block order, so the agent can follow any structure reference directly.
- `TemplateMap` and `TemplateInserter` copy the exact company template so the title page/front matter are preserved; no code rebuilds the title page.
- `references/structures/` contains one Markdown file per report category plus `index.md`, covering all 55 report-like templates; each file provides exact heading structure and variant notes.
- `google-docs-report/SKILL.md` and `alnicko-reports/SKILL.md` describe the simplified copy → read-structure → format-blocks → save workflow and contain no factory references.
- Tests are offline and cover formatting output, template lookup/insertion, and reference coverage.

**No implementation files were edited in the planning step.** This file is the updated plan artifact and replaces the factory-based architecture in `alnicko-reports/alnicko-reports-plan.md`; implementation starts only after the confirmation points above are settled.
