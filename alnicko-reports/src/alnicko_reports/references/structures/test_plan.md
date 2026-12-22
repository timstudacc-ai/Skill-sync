# Test Plan

## Applicability

| Exact template name | Variant |
| --- | --- |
| `CD_Test plan_(Horiz)` | Numbered horizontal layout + empty HEADING_1 before `6. Test plan` |
| `CD_Test plan_(Vert)` | Numbered vertical layout |
| `Template_Canyon_Test Plan` | Legacy Canyon unnumbered layout |

## Heading outlines

### CD horizontal layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Introduction` |
| 2 | HEADING_1 | `2. Purpose of the document` |
| 3 | HEADING_1 | `3. References` |
| 4 | HEADING_1 | `4. Abbreviations, acronyms and definitions` |
| 5 | HEADING_2 | `4.1. Abbreviations and acronyms` |
| 6 | HEADING_2 | `4.2. Definitions` |
| 7 | HEADING_1 | `5. Equipment and/or tools used` |
| 8 | HEADING_1 | `6. Test plan` |

Numbering style: `1.` through `6.`, with `4.1.` and `4.2.` carrying trailing dots. Section 5 is `5. Equipment and/or tools used`.

### CD vertical layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Introduction` |
| 2 | HEADING_1 | `2. Purpose of the document` |
| 3 | HEADING_1 | `3. References` |
| 4 | HEADING_1 | `4. Abbreviations, acronyms and definitions` |
| 5 | HEADING_2 | `4.1. Abbreviations and acronyms` |
| 6 | HEADING_2 | `4.2. Definitions` |
| 7 | HEADING_1 | `5. Test scope` |
| 8 | HEADING_1 | `6. Equipment and/or tools used` |

Numbering style: `1.` through `6.`, with `4.1.` and `4.2.` carrying trailing dots. Section 5 is `5. Test scope`.

### Legacy Canyon layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `Purpose` |
| 3 | HEADING_1 | `Definitions and Abbreviations` |
| 4 | HEADING_1 | `References` |
| 5 | HEADING_1 | `Test Scope` |
| 6 | HEADING_1 | `Equipment and/or Tools Used` |

Numbering style: unnumbered heading sequence. Section 5 is `Test Scope`.

## Variant notes

- `CD_Test plan_(Horiz)` has an empty HEADING_1 between `5. Equipment and/or tools used` and `6. Test plan`; do not emit it.
- The horizontal and vertical CD layouts share sections 1–4 and `4.1`/`4.2`, but sections 5 and 6 swap topics and text as shown above.
- `Template_Canyon_Test Plan` has no numbered section 5; its fifth heading is `Test Scope`.

## Front matter

The template title block before the first HEADING_1 is preserved. The CD templates use `Document name` or `<Project name>` plus `<Document name>`; the Canyon template uses `<PROJECT_NAME>`. Never rebuild or restyle the title page; regenerate only from the first HEADING_1.
