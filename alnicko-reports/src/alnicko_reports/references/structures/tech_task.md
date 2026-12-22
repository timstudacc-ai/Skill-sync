# Technical Task

## Applicability

| Exact template name | Variant |
| --- | --- |
| `AL_Tech Task_(Vert)` | Numbered six-section layout |
| `CD_Tech Task_(Vert)` | Numbered six-section layout |
| `GT_Tech Task_(Vert)` | Numbered six-section layout |
| `IA_Tech Task_(Vert)` | Numbered six-section layout |
| `TF_Tech Task_(Vert)` | Numbered six-section layout |
| `VT_Tech Task_(Vert)` | Numbered six-section layout |
| `Template GlinTech TechTask_` | Legacy GlinTech layout |
| `Template TechFlex Tech_Task` | Legacy TechFlex layout without numbered section 5 |
| `Template ValiTech TechTask_` | Legacy ValiTech layout |
| `Template_Canyon_Tech Task` | Legacy Canyon unnumbered layout |

## Heading outlines

### Numbered six-section layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Introduction` |
| 2 | HEADING_1 | `2. Purpose of the document` |
| 3 | HEADING_1 | `3. References` |
| 4 | HEADING_1 | `4. Abbreviations, acronyms and definitions` |
| 5 | HEADING_2 | `4.1. Abbreviations and acronyms` |
| 6 | HEADING_2 | `4.2. Definitions` |
| 7 | HEADING_1 | `5. Designation of development` |
| 8 | HEADING_1 | `6. Technical Requirements` |

Numbering style: `1.` through `6.`, with `4.1.` and `4.2.` carrying trailing dots. Section 5 is `5. Designation of development`.

### Legacy GlinTech and ValiTech layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `1. Description` |
| 3 | HEADING_1 | `2. Tech Task` |
| 4 | HEADING_1 | `3. Report Requirements` |
| 5 | HEADING_1 | `4. Definitions, Acronyms and Abbreviations` |
| 6 | HEADING_1 | `5. References` |

Numbering style: unnumbered `Document history`, then `1.` through `5.`. Section 5 is `5. References`.

### Legacy TechFlex layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `1. Description` |
| 3 | HEADING_1 | `2. References` |
| 4 | HEADING_1 | `3. Tech Task` |
| 5 | HEADING_1 | `4. Report Requirements` |

Numbering style: unnumbered `Document history`, then `1.` through `4.`. There is no numbered section 5; the fifth level-1 heading is `4. Report Requirements`.

### Legacy Canyon layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `Description` |
| 3 | HEADING_1 | `Definitions and Abbreviations` |
| 4 | HEADING_1 | `References` |
| 5 | HEADING_1 | `Tech Task` |
| 6 | HEADING_1 | `Report Requirements` |

Numbering style: unnumbered heading sequence. Section 5 is `Tech Task`.

## Variant notes

- `Template GlinTech TechTask_` and `Template ValiTech TechTask_` share the same six-heading sequence; section 5 is `5. References`.
- `Template TechFlex Tech_Task` has no numbered section 5; the sequence ends at `4. Report Requirements`.
- `Template_Canyon_Tech Task` uses unnumbered headings through `Report Requirements`.
- No empty HEADING_1 artifacts were recorded for this family.

## Front matter

The title block before `Document history` or `1. Introduction` is preserved from the copied template. GlinTech, TechFlex, and ValiTech title paragraphs contain template inline-object artifacts; they remain part of the preserved front matter. Never rebuild or restyle the title page; regenerate only from the first HEADING_1.
