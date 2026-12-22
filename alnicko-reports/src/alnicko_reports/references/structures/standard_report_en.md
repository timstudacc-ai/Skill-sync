# Standard English Report

## Applicability

This structure covers these exact Alnicko templates:

| Exact template name | Variant |
| --- | --- |
| `1. Копия CM (Respire)_Report_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `2. Копия CM (Respire)_Report_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `3. Копия CM (Respire)_Report_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `AL: Report_(Vert)` | Standard |
| `AL_No logo_(Horiz)` | Standard + leading empty HEADING_1 before `1. Introduction` |
| `AL_No logo_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `AL_Report_(Horiz)` | Standard |
| `AL_Report_(vert)_v2.0` | Extra HEADING_1 `Report results` after `5. Report results` |
| `CD: Report_(Vert) ` | Standard |
| `CD_No logo_(Vert)` | Leading empty HEADING_1 + empty HEADING_1 before `6. Conclusions` |
| `CD_Report` | Standard + empty HEADING_1 before `6. Conclusions` |
| `CD_Report_(Horiz)` | Standard |
| `CM: Report_(Vert)` | Standard |
| `CM_Report_(Horiz)` | Standard |
| `GT_Report_(Horiz)` | Standard |
| `GT_Report_(Vert)` | Standard |
| `TF: Respire_Report_(Horiz)` | Standard |
| `TF: Respire_Report_(Vert)` | Standard |
| `TF_Report_(Horiz)` | Standard |
| `TF_Report_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `TF_SonoTherm_Report (Horiz)` | Standard without `6.1. Verification conclusions` |
| `TF_SonoTherm_Report (Vert)` | Standard without `6.1. Verification conclusions` |
| `VT_Report_(Horiz)` | Standard + empty HEADING_1 before `6. Conclusions` |
| `VT_Report_(Vert)` | Standard + empty HEADING_1 before `6. Conclusions` + trailing empty HEADING_1 |

## Heading outline

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Introduction` |
| 2 | HEADING_1 | `2. Purpose of the document` |
| 3 | HEADING_1 | `3. References` |
| 4 | HEADING_1 | `4. Abbreviations, acronyms and definitions` |
| 5 | HEADING_2 | `4.1. Abbreviations and acronyms` |
| 6 | HEADING_2 | `4.2. Definitions` |
| 7 | HEADING_1 | `5. Report results` |
| 8 | HEADING_1 | `6. Conclusions` |
| 9 | HEADING_2 | `6.1. Verification conclusions` |

Numbering style: `1.`, `2.`, `3.`, `4.`, `4.1.`, `4.2.`, `5.`, `6.`, `6.1.` — every numbered heading carries a trailing dot.

## Variant notes

- `AL_Report_(vert)_v2.0` has an extra HEADING_1 `Report results` immediately after `5. Report results`. Treat it as a duplicate template artifact; keep the standard single `5. Report results` section.
- `TF_SonoTherm_Report (Horiz)` and `TF_SonoTherm_Report (Vert)` end at `6. Conclusions`; they have no `6.1. Verification conclusions` heading.
- Empty HEADING_1 paragraphs are template artifacts. Do not emit them in the generated body. Their positions are:
  - before `1. Introduction`: `AL_No logo_(Horiz)`, `CD_No logo_(Vert)`;
  - before `6. Conclusions`: `1. Копия CM (Respire)_Report_(Vert)`, `2. Копия CM (Respire)_Report_(Vert)`, `3. Копия CM (Respire)_Report_(Vert)`, `AL_No logo_(Vert)`, `CD_No logo_(Vert)`, `CD_Report`, `TF_Report_(Vert)`, `VT_Report_(Horiz)`, `VT_Report_(Vert)`.
  - at the end of the body: `VT_Report_(Vert)`.
- `CD_Report_(Horiz)` is the more recently modified copy of its exact-title duplicate and is the structure reference.

## Front matter

The template title page and title/subtitle paragraphs before the first HEADING_1 are preserved by copying the template. Regeneration starts at the first HEADING_1; never rebuild or restyle the front matter. For templates with a leading empty HEADING_1, that empty paragraph is the first HEADING_1 and is replaced with the regenerated body while the title above it remains preserved.
