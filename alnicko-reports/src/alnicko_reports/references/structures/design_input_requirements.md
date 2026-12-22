# Design Input Requirements

## Applicability

| Exact template name | Variant |
| --- | --- |
| `CD_Design input requirements ` | Numbered CD layout + empty HEADING_1 before `6. Requirements` |
| `CD_Design input requirements_(Vert)` | Numbered CD layout |
| `Template_Canyon_Design Input Requirements` | Legacy Canyon unnumbered layout |

## Heading outlines

### Numbered CD layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Introduction` |
| 2 | HEADING_1 | `2. Purpose/ Scope/ Objective` |
| 3 | HEADING_1 | `3. Background` |
| 4 | HEADING_1 | `4. References` |
| 5 | HEADING_1 | `5. Abbreviations, acronyms and definitions` |
| 6 | HEADING_2 | `5.1. Abbreviations and acronyms` |
| 7 | HEADING_2 | `5.2. Definitions` |
| 8 | HEADING_1 | `6. Requirements` |

Numbering style: `1.` through `6.`, with `5.1.` and `5.2.` carrying trailing dots. Section 5 is the abbreviations/definitions section, not report results.

### Legacy Canyon unnumbered layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `Purpose / Scope / Objective` |
| 3 | HEADING_1 | `Background` |
| 4 | HEADING_1 | `References` |
| 5 | HEADING_1 | `Requirements` |

Numbering style: unnumbered top-level headings. The template has no `5.1` or `5.2` subheadings; keep the five headings in this order.

## Variant notes

- `CD_Design input requirements ` has a trailing space in its exact name. It also has an empty HEADING_1 between the `5.2. Definitions` block and `6. Requirements`; do not emit that artifact.
- `CD_Design input requirements_(Vert)` has no empty heading artifact.
- `Template_Canyon_Design Input Requirements` uses the legacy unnumbered sequence and section 5 is `Requirements`.

## Front matter

The template title block before the first HEADING_1 is preserved by the copy. The numbered CD templates use `Document name` or `<Project name>` plus `<Document name>`; the Canyon template uses `<PROJECT_NAME>`. Never rebuild or restyle the title page; regenerate only from the first HEADING_1.
