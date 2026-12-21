---
name: google-docs-report
description: Creates and updates corporate reports for Alnicko in Google Docs, use it when the user asks to create a report (создать отчет на тему...), bring an existing report in line with the repository, or write a formal company document. Covers Alnicko report structure and presentation rules only; general writing quality comes from the general documentation writing guidelines, and all Google Docs read/write mechanics come from the gwscli-wrapper skill.
---

# Alnicko Corporate Reports (Google Docs)

This skill defines only Alnicko-specific report content: the company report skeleton, corporate templates and front matter, house presentation rules, glossary and link policy, document language, and the company-specific parts of updating an existing report. It contains no general document-writing quality rules and no Google Docs read/write mechanics.

## Writing layer (separate, not defined here)

General writing quality is provided by the general documentation writing guidelines layer. Apply those rules to the report body; this skill adds only the company-specific constraints on top of them.

## Tooling layer (separate, not defined here)

All Google Docs reading and writing mechanics — opening a document, building or regenerating the body, saving, verification, restoring links, inserting table rows, and handling images and diagrams — are provided by the separate `gwscli-wrapper` skill. Consult and follow that skill for every read or write against a document; this skill only defines what an Alnicko report must contain and how it must look. A dedicated Alnicko report wrapper is planned on top of `gwscli-wrapper`; until it exists, drive the document through the `gwscli-wrapper` skill directly.

## When to use

- User asks to create a report, corporate document, or formal write-up for Alnicko in Google Docs/Drive
- Data comes from CSVs, logs, or measurement results that need aggregation
- A report must follow the standard Alnicko corporate structure (Document history → Verification → Contents → Introduction → Purpose → References → Abbreviations → Report results → Conclusions)
- User supplies an existing Alnicko document ID and asks to update the document so it matches the current implementation

## 1. Report architecture (mandatory)

Every Alnicko corporate report uses this fixed skeleton:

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
- **References**: a mandatory link to the Hubstaff task; internal resources as chips or short named links with a description; internal links removed from client-facing documents. No raw URLs: a meaningful short label plus a link. If the target is unknown at creation time, leave the placeholder `Short label - [link]` rather than inventing a full official title. Format References as a numbered list, never a bulleted list.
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

## 7. Presentation rules the report must satisfy

These rules come from Alnicko document reviews. Each rule is tagged by who applies it today:

- **wrapper** — `gwscli-wrapper` applies it automatically; do not fight it.
- **model** — the wrapper does not apply it; you must produce it explicitly.
- **gap** — the wrapper currently does the opposite; you must correct the output, and this is tracked for the planned Alnicko report wrapper.

1. **No redundant indents inside table cells** — *wrapper*. The table writer zeroes cell paragraph indent and spacing.
2. **Trailing dot on every heading level** (`5.`, `5.1.`, `5.1.2.`; never `5.1` or `5.1)`) — *model*. The builder stores heading text verbatim and does not number headings, so write the numbering into the text.
3. **Glossary/definition tables carry NO caption above them** — *model*. Never call `add_table_caption` before `add_glossary_table`; the section heading is the only label. Data tables do get captions.
4. **Figure captions centered, table captions left** — *wrapper*.
5. **Caption label bold, description regular, never italic** — *gap*. The wrapper currently renders the label bold *and* italic and the description italic. Check captions in the Docs UI and remove the italics until the wrapper is fixed.
6. **Lists are real Google Docs list objects, not typed prefixes** — *wrapper*. The wrapper creates native lists; never regress to `• item` or `1. item` text.
7. **All table cell text left-aligned, zero indent** — *wrapper*, for both data and glossary tables.
8. **Captions carry zero first-line and left indent** — *wrapper*.
9. **Data tables: bold header row on a subtle fill, header repeated on every page, no merged cells, compact** — *wrapper* for the bold and repeated header; *model* for keeping tables compact and free of merged cells.
10. **Glossary tables: borderless, no header row, bold first column, left-aligned** — *wrapper*.
11. **One font only (the template's font), consistent readable sizes** — *model*. The wrapper does not set fonts.
12. **One capitalization style per table** (all cells capitalized or all lowercase, never mixed; proper nouns and identifiers keep their canonical casing) — *model*.

## 8. Reviewer checklist

Proofread before delivery and verify each item; these are the exact points Alnicko reviewers flagged:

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

## 9. Updating an existing Alnicko report (company-specific)

Use this when the user supplies an existing Alnicko document ID and asks to bring it in line with the repository. The general update mechanics — establishing the current state, the discrepancy report, the interview gate, the draft review gate, link restoration, table-row insertion, diagram handling, the change summary, and the update sequence — are defined in the `gwscli-wrapper` skill; follow that skill for how to perform the update. The rules below are the Alnicko-specific parts that the general workflow must honor:

- **Keep the company skeleton.** The regenerated body must still use the section 1 architecture and the section 2 front matter. Never rebuild or restyle the front page and never drop the Document history, Verification, or Contents sections.
- **Document history row.** After each regeneration, add exactly one row to the Document history table with the company columns: version, date, author, sections changed, status. The status uses the company dropdown set from section 2. The body itself states the current design only; the Document history table carries the change history.
- **References integrity.** The References section must keep the mandatory Hubstaff task link after regeneration, and no raw URLs may be reintroduced.
- **Glossary integrity.** Re-check glossary coverage in both directions after the update and keep the glossary table format from section 5.
- **Front matter is preserved.** The Document history, Verification, and Contents sections inside the preserved region are left unchanged except for the single appended Document history row.
- **Language and presentation.** Re-apply sections 3, 4, and 7 to every regenerated or edited passage.

## 10. Company sources and domain notes

- Formatting sources: Canyon "Verification of documents" (22 Aug 2023) and the AL Handbook по написанию отчетов (29 Jan 2025), both in the `docs_refference` folder on Drive.
- AL Handbook sections used: 5.4.1.1 (Title style), 5.4.2 (avoiding excessive or insufficient data), 5.4.3 (logical sequence), 5.4.4 (terminology and style), 5.4.5 (common errors).
- Embedded-domain examples in the source material (state-machine descriptions, MQTT/Wi-Fi flows, `MXCHIP Wi-Fi module`, `M2448 non-volatile memory stage`, GOST R IEC 61000-4-2) are illustrative of the company's hardware projects, not rules for other subjects.

## 11. Hard constraints and failure handling

- Do not invoke legacy local generators such as `scripts/generate_report.py` or `python-docx` for the report body. Use the `gwscli-wrapper` skill for all Docs reads, request construction, writes, and verification.
- **Never rebuild the title page.** Start from a native Drive copy of the company template and replace content only from the first Heading 1 or explicit marker onward.
- If the document is not a native Google Doc created from the chosen company template, halt and ask the user before proceeding.
- If `gwscli` is unavailable, authentication fails, or access is denied, halt and ask the user to resolve access manually in their own terminal.
- Complete the Google Docs **approval request** flow in the Docs UI: approval locks the file; request approval again after any post-approval edit. The current `gwscli` Docs commands cover reading and batch updates, not approval requests.
