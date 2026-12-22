# Client Summary

## Applicability

| Exact template name | Variant |
| --- | --- |
| `AL_Client Summary_(Vert)` | Numbered AL layout |
| `CD_Client Summary_(Vert)` | Numbered CD layout + leading empty HEADING_1 |
| `CD_Client summary_(Vert)` | Numbered CD layout |
| `Template_Canyon_Client Summary` | Legacy Canyon unnumbered layout |

## Heading outlines

### Numbered AL/CD layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Project Info Table` |
| 2 | HEADING_1 | `2. References` |
| 3 | HEADING_1 | `3. Abbreviations, acronyms and definitions` |
| 4 | HEADING_2 | `3.1. Abbreviations and acronyms` |
| 5 | HEADING_2 | `3.2. Definitions` |
| 6 | HEADING_1 | `4. Развитие проекта` |
| 7 | HEADING_1 | `5. Контент документа` |

Numbering style: `1.` through `5.`, with `3.1.` and `3.2.` carrying trailing dots. Section 5 is `5. Контент документа`, not report results.

### Legacy Canyon layout

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `Document history` |
| 2 | HEADING_1 | `Definitions and abbreviations` |
| 3 | HEADING_1 | `References` |
| 4 | HEADING_1 | `Project info table` |
| 5 | HEADING_1 | `Project progression` |
| 6 | HEADING_1 | `Document content` |

Numbering style: unnumbered heading sequence. Section 5 is `Project progression`; section 6 is `Document content`.

## Variant notes

- Exact heading capitalization differs: `CD_Client Summary_(Vert)` uses `1. Project Info table` (lowercase `table`), while `AL_Client Summary_(Vert)` and `CD_Client summary_(Vert)` use `1. Project Info Table`.
- `CD_Client Summary_(Vert)` has a leading empty HEADING_1 before `1. Project Info table`; do not emit it.
- `Template_Canyon_Client Summary` has no numbered section 5; the fifth heading is `Project progression`.
- No other empty HEADING_1 artifacts were recorded for this family.

## Front matter

The template title block before the first HEADING_1 is preserved by the copy. AL and CD Summary use a `From Client Summary` title; `CD_Client summary_(Vert)` uses `<Project name>` plus `From client summary`; Canyon uses `<PROJECT_NAME>`. Never rebuild or restyle the title page; regenerate only from the first HEADING_1.
