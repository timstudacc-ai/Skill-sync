# IS Report

## Applicability

| Exact template name | Variant |
| --- | --- |
| `IS_Report` | Seven-section research report |
| `IS_Report_(Vert)` | Seven-section research report |

## Heading outline

Both templates share this exact sequence:

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Document Overview and Scope` |
| 2 | HEADING_2 | `1.1 Document Overview` |
| 3 | HEADING_2 | `1.2 Document Goals and Objectives` |
| 4 | HEADING_1 | `2. Project Overview` |
| 5 | HEADING_2 | `2.1 Project Description` |
| 6 | HEADING_1 | `3. Abbreviations, Acronyms and Definitions` |
| 7 | HEADING_2 | `3.1 Abbreviations and Acronyms` |
| 8 | HEADING_2 | `3.2 Definitions` |
| 9 | HEADING_1 | `4. Reference Documents` |
| 10 | HEADING_2 | `4.1 External` |
| 11 | HEADING_2 | `4.2 Internal` |
| 12 | HEADING_1 | `5. Research / Report Body` |
| 13 | HEADING_2 | `5.1 Research Header` |
| 14 | HEADING_1 | `6. Summary` |
| 15 | HEADING_1 | `7. Next Steps` |

Numbering style: top-level headings use `1.` through `7.` with trailing dots; subheadings use `1.1`, `1.2`, `2.1`, `3.1`, `3.2`, `4.1`, `4.2`, `5.1` without a trailing dot, matching the template text exactly.

## Variant notes

- The horizontal and vertical templates have identical heading text and order.
- Section 5 is `5. Research / Report Body`, not `5. Report results`.
- No empty HEADING_1 artifacts were recorded for this family.
- No TITLE/SUBTITLE paragraph was recorded before the first HEADING_1 in either template.

## Front matter

Regeneration starts at the first HEADING_1 (`1. Document Overview and Scope`). Anything the copied template stores before that heading remains preserved; never rebuild or restyle front matter. If the copied document's preserved region needs a custom boundary, pass an explicit `start_marker`.
