# Standard Ukrainian Report

## Applicability

| Exact template name | Variant |
| --- | --- |
| `IA_Report_(Horiz)` | Standard Ukrainian layout |
| `IA_Report_(Vert)` | Standard Ukrainian layout + empty HEADING_1 before `6. Висновки` |

## Heading outline

| Order | Level | Exact heading text |
| ---: | --- | --- |
| 1 | HEADING_1 | `1. Вступ` |
| 2 | HEADING_1 | `2. Мета документа` |
| 3 | HEADING_1 | `3. Посилання` |
| 4 | HEADING_1 | `4. Скорочення, абревіатури та визначення` |
| 5 | HEADING_2 | `4.1. Абревіатури та скорочення` |
| 6 | HEADING_2 | `4.2. Визначення` |
| 7 | HEADING_1 | `5. Результати звіту` |
| 8 | HEADING_1 | `6. Висновки` |
| 9 | HEADING_2 | `6.1. Висновки з верифікації` |

Numbering style: every numbered heading carries a trailing dot, matching the English standard structure.

## Variant notes

- `IA_Report_(Vert)` contains an empty HEADING_1 between `5. Результати звіту` and `6. Висновки`. It is a template artifact; do not emit it.
- Section 5 is `5. Результати звіту` and section 6.1 is `6.1. Висновки з верифікації`.

## Front matter

The title block before the first HEADING_1 (`<Назва документа>` as a TITLE paragraph) is preserved from the copied template. Regeneration starts at the first HEADING_1; never rebuild or restyle the title page.
