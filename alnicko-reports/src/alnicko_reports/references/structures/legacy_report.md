# Legacy Report Structures

## Applicability

| Exact template name | Variant |
| --- | --- |
| `Template GlinTech Report Vert` | Legacy GlinTech layout |
| `Template TechFlex_Report` | Legacy TechFlex layout |
| `Template ValiTech_Report Vert` | Legacy ValiTech layout |
| `Template_Canyon_Report` | Legacy Canyon unnumbered layout |

## Heading outlines

### Legacy GlinTech layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `1. Description` |
| 3 | HEADING_1 | `2. References` |
| 4 | HEADING_1 | `3. Report` |

Numbering style: unnumbered `Document history`, then `1.` through `3.`. There is no numbered section 5.

### Legacy TechFlex and ValiTech layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `1. Description` |
| 3 | HEADING_1 | `2. References` |
| 4 | HEADING_1 | `3. Report` |
| 5 | HEADING_1 | `4. Conclusions` |

Numbering style: unnumbered `Document history`, then `1.` through `4.`. There is no numbered section 5; the fifth level-1 heading is `4. Conclusions`.

### Legacy Canyon layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `Description` |
| 3 | HEADING_1 | `Definitions and abbreviations` |
| 4 | HEADING_1 | `References` |
| 5 | HEADING_1 | `Report` |
| 6 | HEADING_1 | `Conclusions` |

Numbering style: unnumbered heading sequence. Section 5 is `Report`; section 6 is `Conclusions`.

## Variant notes

- `Template GlinTech Report Vert` stops after `3. Report`; there is no separate `4. Conclusions` heading in that template (`no_section_5_structure`).
- `Template TechFlex_Report` and `Template ValiTech_Report Vert` share the same five-heading sequence ending at `4. Conclusions`.
- `Template_Canyon_Report` has six unnumbered headings; its fifth heading is `Report`.
- No empty HEADING_1 artifacts were recorded for this family.

## Front matter

The title block before `Document history` is preserved from the copied template. GlinTech and TechFlex titles contain inline-object artifacts; Canyon uses `<PROJECT_NAME>`. Never rebuild or restyle the title page; regenerate only from the first HEADING_1.
