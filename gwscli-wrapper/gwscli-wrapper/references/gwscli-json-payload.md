# gwscli Docs JSON Payload and Formatting Reference

## 1. Purpose and provenance

This reference records how the Google Docs JSON returned by `gwscli docs read_doc` represents fonts, sizes, colors, indentation, alignment, lists, tables, images, and page setup. Future agents use it to map builder parameters to Docs API fields without re-reading a live document.

- Captured from: `gwscli docs read_doc --documentId 1wEYY8m4NodLaJ5yPZPFNlcxYQo_dAaGv016C55YEOdk` on 2026-12-21.
- Raw response size: 3,489,869 bytes; valid JSON; read-only command.
- Shape: 1 tab (`tabId: "t.0"`); 275 body elements: 257 paragraphs, 14 tables, 3 section breaks, 1 table of contents; 18 inline objects; 9 named styles; 14 list definitions; 2 headers and 2 footers; 2 positioned objects.
- Privacy: no document prose is reproduced here. Text values are replaced with placeholders.

## 2. Response envelope

```json
{
  "content": {
    "documentId": "<document id>",
    "title": "<document title>",
    "revisionId": "<revision id>",
    "suggestionsViewMode": "SUGGESTIONS_INLINE",
    "commentsViewMode": "COMMENTS_VIEW_MODE_UNSPECIFIED",
    "tabs": [
      {
        "tabProperties": {"tabId": "t.0", "title": "<tab title>", "index": 0},
        "documentTab": {
          "body": {"content": [<body element>]},
          "headers": {"<header id>": {"headerId": "<header id>", "content": [<element>]}},
          "footers": {"<footer id>": {"footerId": "<footer id>", "content": [<element>]}},
          "documentStyle": {<page and margin setup>},
          "namedStyles": {"styles": [<named style>]},
          "lists": {"<list id>": {<list properties>}},
          "inlineObjects": {"<object id>": {<inline object>}},
          "positionedObjects": {"<object id>": {<positioned object>}},
          "dropdownDefinitions": {}
        }
      }
    ]
  }
}
```

A legacy response without `tabs` places `body`, `documentStyle`, and `inlineObjects` directly under `content`.

Every body element carries `startIndex` and `endIndex` in **UTF-16 code units**, not Python string characters. Emoji and characters outside the Basic Multilingual Plane count as two units. Nested elements (table cells, table-of-contents entries, list contents) carry their own index spans.

Body element kinds:

| Key | Meaning |
| --- | --- |
| `paragraph` | Paragraph with `elements[]`, `paragraphStyle`, and optional `bullet` |
| `table` | Table with rows, cells, cell styles, and column properties |
| `sectionBreak` | Section boundary and optional `sectionStyle` overrides |
| `tableOfContents` | Nested `content[]` with heading hyperlinks |

## 3. Shared value shapes

### 3.1 Dimensions

```json
{"magnitude": 11, "unit": "PT"}
```

`magnitude` is absent when the value is zero/unset. Font sizes, indents, spacing, borders, padding, column widths, image sizes, and margins all use this shape. Points (PT) are the only observed unit.

Useful conversions: 1 inch = 72 pt; 1 cm = 28.3465 pt; 18 pt = 0.25 in; 36 pt = 0.5 in.

### 3.2 Colors

```json
{"color": {"rgbColor": {"red": 0.8509804, "green": 0.8509804, "blue": 0.8509804}}}
```

Components are floats from 0 to 1. An empty `rgbColor: {}` inside an explicit color wrapper means the default color (black for foreground and borders). When the whole color object is absent, the property is inherited or unset.

### 3.3 Sparse style dictionaries and inheritance

Style objects contain only the fields explicitly set. For example, a `textRun` with `"textStyle": {}` inherits everything. Effective formatting is resolved from the run style, paragraph style, named style, and document defaults. Consumers must not treat a missing field as zero or as a request to clear it.

Write requests carry a `fields` string (a **field mask**) listing exactly the properties to update, for example `"bold,italic"`, `"fontSize,weightedFontFamily"`, or `"alignment,indentStart,indentFirstLine"`.

## 4. Document setup and named styles

### 4.1 `documentStyle`

Observed page setup:

```json
{
  "pageSize": {
    "width": {"magnitude": 595.2755905511812, "unit": "PT"},
    "height": {"magnitude": 841.8897637795277, "unit": "PT"}
  },
  "marginLeft": {"magnitude": 72, "unit": "PT"},
  "marginRight": {"magnitude": 72, "unit": "PT"},
  "marginBottom": {"magnitude": 72, "unit": "PT"},
  "marginTop": {"unit": "PT"},
  "marginFooter": {"magnitude": 11.338582677165356, "unit": "PT"},
  "defaultHeaderId": "kix.hf0",
  "defaultFooterId": "kix.hf2",
  "firstPageHeaderId": "kix.hf1",
  "firstPageFooterId": "kix.hf3",
  "useFirstPageHeaderFooter": true,
  "useCustomHeaderFooterMargins": true
}
```

`pageSize` is A4. Usable width is `595.28 - 72 - 72 = 451.28 pt`, which matches the width of 12 of the 14 tables. The wrapper computes `usable_width_pt` from `documentStyle.pageSize.width` and `marginLeft`/`marginRight` only. Section-level margins in `sectionBreak.sectionStyle` (for example `marginLeft: 70.87 pt` on one section) are not included in that calculation.

### 4.2 `namedStyles.styles[]`

Each entry has `namedStyleType`, `textStyle`, and `paragraphStyle`. Observed values:

| Named style | Text style overrides | Paragraph style overrides |
| --- | --- | --- |
| `NORMAL_TEXT` | Arial weight 400, 11 pt, foreground default black | `alignment: JUSTIFIED`, `lineSpacing: 115`, `indentFirstLine: 28.3465 pt`, `spaceAbove/Below: 0`, `avoidWidowAndOrphan: true` |
| `HEADING_1` | 16 pt | `lineSpacing: 100`, `spaceAbove: 10 pt`, `spaceBelow: 10 pt`, `indentFirstLine: 0`, `indentEnd: -2.04 pt`, `keepLinesTogether: true`, `keepWithNext: true` |
| `HEADING_2` | 14 pt | `lineSpacing: 100`, `spaceAbove: 10 pt`, `spaceBelow: 10 pt`, `indentFirstLine: 14.1732 pt`, keep flags true |
| `HEADING_3` | 12 pt | `spaceAbove: 10 pt`, `spaceBelow: 4 pt`, `indentFirstLine: 28.3465 pt`, keep flags true |
| `HEADING_4` | inherited | `spaceAbove: 14 pt`, `spaceBelow: 4 pt`, `indentFirstLine: 56.6929 pt`, keep flags true |
| `HEADING_5` | inherited | `spaceAbove: 12 pt`, `spaceBelow: 4 pt`, `indentFirstLine: 56.6929 pt`, keep flags true |
| `HEADING_6` | inherited | `spaceAbove: 12 pt`, `spaceBelow: 4 pt`, `indentFirstLine: 56.6929 pt`, keep flags true |
| `TITLE` | 20 pt | `alignment: CENTER`, `spaceAbove: 10 pt`, `spaceBelow: 10 pt`, keep flags true |
| `SUBTITLE` | 18 pt | `spaceAbove: 10 pt`, `spaceBelow: 16 pt`, `indentFirstLine: 28.3465 pt`, keep flags true |

Headings omit `alignment`; the effective alignment comes from the base style. Headings also omit `weightedFontFamily`, so they inherit the family from `NORMAL_TEXT` (Arial in this document).

### 4.3 Text styles on runs

A `paragraph.elements[]` item with `textRun` has `content` and optional `textStyle`:

```json
{
  "textRun": {
    "content": "<text>\n",
    "textStyle": {
      "bold": true,
      "italic": true,
      "underline": true,
      "weightedFontFamily": {"fontFamily": "Arial", "weight": 400},
      "fontSize": {"magnitude": 11, "unit": "PT"},
      "foregroundColor": {"color": {"rgbColor": {"red": 0.0667, "green": 0.3333, "blue": 0.8}}},
      "backgroundColor": {"color": {"rgbColor": {"red": 0.8784, "green": 0.6980, "blue": 0.2196}}},
      "link": {"url": "https://example.test/"},
      "baselineOffset": "NONE"
    }
  }
}
```

Observed facts:

- 769 text runs; most have `textStyle: {}` and inherit from the paragraph/named style.
- Explicit font families observed: Arial (59 runs) and Calibri (17 runs, embedded content at 10 pt).
- Explicit sizes observed: 11 pt (59), 10 pt (17), 8 pt (11), 16 pt (10), 14 pt (2), 12 pt, 20 pt, 18 pt.
- Hyperlinks use `link.url`, `underline: true`, and blue foreground `rgb(0.0667, 0.3333, 0.8)`. Internal heading links use `link.heading: {id, tabId}`.
- Text background highlights use `backgroundColor` with RGB floats.

### 4.4 Paragraph style

`paragraph.paragraphStyle` uses the same paragraph fields as named styles and overrides them for that paragraph:

```json
{
  "namedStyleType": "NORMAL_TEXT",
  "alignment": "JUSTIFIED",
  "direction": "LEFT_TO_RIGHT",
  "indentFirstLine": {"magnitude": 18, "unit": "PT"},
  "indentStart": {"magnitude": 36, "unit": "PT"},
  "spaceAbove": {"unit": "PT"},
  "spaceBelow": {"unit": "PT"},
  "lineSpacing": 115
}
```

Observed alignment values: `START`, `CENTER`, `END`, `JUSTIFIED`. Observed indentation: body paragraphs commonly override the named-style indent with `indentFirstLine: 18 pt` and `indentStart: 36 pt`; headings, captions, and table-cell paragraphs use `0 pt` first-line indent. Captions in this document use `alignment: START` (table) or `CENTER` (figure) with zero indents. There are 49 distinct paragraph-style signatures, so paragraph-level overrides are normal, not exceptional.

## 5. Lists

A list paragraph has `paragraph.bullet` and references a list in `documentTab.lists`:

```json
{
  "bullet": {
    "listId": "kix.example",
    "nestingLevel": 0,
    "textStyle": {"fontSize": {"magnitude": 16, "unit": "PT"}}
  }
}
```

```json
{
  "lists": {
    "kix.example": {
      "listProperties": {
        "nestingLevels": [
          {
            "bulletAlignment": "START",
            "glyphType": "DECIMAL",
            "glyphFormat": "%0.",
            "indentFirstLine": {"magnitude": 18, "unit": "PT"},
            "indentStart": {"magnitude": 36, "unit": "PT"},
            "startNumber": 1,
            "textStyle": {"underline": false}
          }
        ]
      }
    }
  }
}
```

- Bulleted levels use `glyphSymbol` (observed `●` and `○`) with `glyphFormat` `%0`, `%1`, and no `glyphType`.
- Numbered levels use `glyphType` `DECIMAL` with `glyphFormat` `%0.`; nested levels use `ALPHA` with `%1.`.
- Every observed list has 9 nesting levels with indents increasing by 36 pt per level (level 0: first-line 18 pt, start 36 pt).
- Writing lists uses `createParagraphBullets` with a `bulletPreset` such as `BULLET_DISC_CIRCLE_SQUARE` or `NUMBERED_DECIMAL_ALPHA_ROMAN`. Docs API also supports deleting bullets and updating paragraph indentation/text styles separately.
- In the example document, 248 of 257 paragraphs carry `bullet`; list metadata cannot be inferred from text prefixes, and not every bullet paragraph is visibly a list in the report prose.

## 6. Tables

### 6.1 Structure

```json
{
  "startIndex": 6683,
  "endIndex": 7254,
  "table": {
    "rows": 8,
    "columns": 2,
    "tableRows": [
      {
        "startIndex": 6684,
        "endIndex": 6710,
        "tableCells": [
          {
            "startIndex": 6685,
            "endIndex": 6697,
            "content": [<nested paragraph element>],
            "tableCellStyle": {<cell style>}
          }
        ],
        "tableRowStyle": {"minRowHeight": {"unit": "PT"}, "tableHeader": true}
      }
    ],
    "tableStyle": {
      "tableColumnProperties": [
        {"widthType": "FIXED_WIDTH", "width": {"magnitude": 225.638, "unit": "PT"}}
      ]
    }
  }
}
```

- Cell text lives in nested `tableCells[].content[].paragraph` elements, each with its own `startIndex`/`endIndex`. Cell paragraphs have `paragraphStyle` (commonly `alignment: START`, `indentFirstLine: 0`, `lineSpacing: 100`, `spacingMode: COLLAPSE_LISTS`) and `textRun.textStyle` (header cells use `bold: true`).
- `table.rows` and `table.columns` equal the actual dimensions in this response.
- Row pinning uses `tableRowStyle.tableHeader: true` on the header row. Writing uses `pinTableHeaderRows` with `pinnedHeaderRowsCount`.
- `tableRowStyle.minRowHeight` is empty/unset for ordinary rows; observed explicit header heights are 34.5 pt and 55.5 pt in the first two tables.

### 6.2 Column widths

`tableStyle.tableColumnProperties[]` lists one property object per column with `width` and `widthType: FIXED_WIDTH`.

Observed patterns:

- 12 tables: equal columns summing to 451.28 pt (the document usable width): 2 × 225.64 pt, 3 × 150.43 pt, or 4 × 112.82 pt.
- The first two tables (Document history and Software versions) sum to 516 pt and 515.25 pt, wider than the computed usable width. Widths are whatever the document stores; the wrapper does not clamp existing tables.
- Writing uses `updateTableColumnProperties` with `tableStartLocation`, `columnIndices`, `tableColumnProperties: {width, widthType: "FIXED_WIDTH"}`, and `fields: "width,widthType"`.
- The wrapper defaults to equal columns using `usable_width_pt / column_count` when `column_widths` is not supplied.

### 6.3 Cell style

`tableCellStyle` fields observed:

```json
{
  "rowSpan": 1,
  "columnSpan": 1,
  "backgroundColor": {"color": {"rgbColor": {"red": 0.851, "green": 0.851, "blue": 0.851}}},
  "borderTop": {
    "color": {"color": {"rgbColor": {}}},
    "width": {"magnitude": 0.5, "unit": "PT"},
    "dashStyle": "SOLID"
  },
  "borderBottom": {<same shape>},
  "borderLeft": {<same shape>},
  "borderRight": {<same shape>},
  "paddingTop": {"magnitude": 5, "unit": "PT"},
  "paddingBottom": {"magnitude": 5, "unit": "PT"},
  "paddingLeft": {"magnitude": 5, "unit": "PT"},
  "paddingRight": {"magnitude": 5, "unit": "PT"},
  "contentAlignment": "MIDDLE"
}
```

- Header rows use background RGB `(0.8509804, 0.8509804, 0.8509804)` (about `#D9D9D9`). Body cells have no explicit background in this document.
- 12 tables set all four borders to 0.5 pt solid with an empty rgbColor (default black) and `contentAlignment: TOP`. The first two tables omit border fields entirely, leaving default table borders. Borderless tables require explicit zero-width borders (`magnitude: 0`), which is how the wrapper renders glossary tables.
- Observed padding is 5 pt on every side. Cell margins are separate from paragraph indents; both must be zeroed to remove visual gaps.
- Writing uses `updateTableCellStyle` with a `tableRange` (`tableCellLocation` with `tableStartLocation`, `rowIndex`, `columnIndex`, `rowSpan`, `columnSpan`) and `fields` naming the changed properties such as `borderTop,borderBottom,borderLeft,borderRight,backgroundColor`.

## 7. Inline images

```json
{
  "inlineObjects": {
    "kix.example": {
      "objectId": "kix.example",
      "inlineObjectProperties": {
        "embeddedObject": {
          "imageProperties": {
            "contentUri": "<short-lived Docs image URL>",
            "sourceUri": "https://drive.google.com/uc?export=download&id=<drive file id>",
            "cropProperties": {}
          },
          "embeddedObjectBorder": {
            "color": {"color": {"rgbColor": {}}},
            "width": {"unit": "PT"},
            "dashStyle": "SOLID",
            "propertyState": "NOT_RENDERED"
          },
          "size": {
            "width": {"magnitude": 340, "unit": "PT"},
            "height": {"magnitude": 119.8, "unit": "PT"}
          },
          "marginTop": {"magnitude": 9, "unit": "PT"},
          "marginBottom": {"magnitude": 9, "unit": "PT"},
          "marginLeft": {"magnitude": 9, "unit": "PT"},
          "marginRight": {"magnitude": 9, "unit": "PT"}
        }
      }
    }
  }
}
```

- Paragraphs reference images through `elements[].inlineObjectElement.inlineObjectId`. The object itself is stored in `documentTab.inlineObjects`.
- 18 inline objects: image widths up to 340 pt, heights 118.8–386 pt; 17 have 9 pt margins on all sides and one has 1.5 pt.
- `contentUri` is a temporary rendering URL; `sourceUri` carries the stable Drive file ID.
- Writing uses `insertInlineImage` with `uri`, `location`, and optional `objectSize: {width, height}`. Paragraph alignment is set separately with `updateParagraphStyle`. The wrapper resolves display size from the image pixels, DPI, and document usable width before upload.

## 8. Sections, headers, footers, and table of contents

- `sectionBreak.sectionStyle` can override `marginLeft`, `marginRight`, `columnSeparatorStyle`, `contentDirection`, and `sectionType` (`CONTINUOUS`, `NEXT_PAGE`). Observed: CONTINUOUS at index 0, NEXT_PAGE at index 18, NEXT_PAGE with `marginLeft: 70.866 pt` at index 23.
- Headers and footers are separate content arrays keyed by IDs in `documentTab.headers` and `documentTab.footers`, referenced from `documentStyle`. In this document the footers hold the confidentiality line. The wrapper reads and writes only the body segment; headers and footers stay untouched.
- `tableOfContents.content[]` contains ordinary paragraph elements whose text runs link to headings through `link.heading: {id, tabId}`. The reader walks these nested paragraphs like body paragraphs.

## 9. Write request mapping

`gwscli docs update_doc --documentId <id> --requests <one JSON request per flag> [--writeControl {"requiredRevisionId": "<rev>"}]` accepts Docs API batchUpdate request objects. Formatting surfaces used by the wrapper:

| Goal | Request | Fields in field mask |
| --- | --- | --- |
| Set alignment/indent/spacing | `updateParagraphStyle` | `alignment`, `indentStart`, `indentFirstLine`, `indentEnd`, `spaceAbove`, `spaceBelow`, `lineSpacing`, `namedStyleType` |
| Set font/size/color/weight | `updateTextStyle` | `bold`, `italic`, `underline`, `fontSize`, `weightedFontFamily`, `foregroundColor`, `backgroundColor`, `link` |
| Bullet/number formatting | `createParagraphBullets` | `bulletPreset`; indentation comes from the list preset and paragraph style |
| Cell fill/borders/padding | `updateTableCellStyle` | `backgroundColor`, `borderTop`, `borderBottom`, `borderLeft`, `borderRight`, `paddingTop`, `paddingBottom`, `paddingLeft`, `paddingRight`, `contentAlignment` |
| Column widths | `updateTableColumnProperties` | `width`, `widthType` |
| Repeat header row | `pinTableHeaderRows` | `pinnedHeaderRowsCount` |
| Table row height/header flag | `updateTableRowStyle` | `minRowHeight`, `tableHeader` |

Ranges are `{startIndex, endIndex, tabId?, segmentId?}`. Request order matters because text insertion shifts later indices; the wrapper reads back the document after insert and before styling.

## 10. Current wrapper touchpoints and hardcoded formatting

The reader path (`reading_docs/documents.py`) extracts only paragraph text, table text, and list structure; it ignores `textStyle`, `paragraphStyle`, `tableCellStyle`, and `documentStyle` values, as documented in `SKILL.md`.

The writer path stores builder arguments and style choices in block dictionaries on `DocumentSession.blocks`, then `DocumentRenderer` compiles them into the requests above. Current hardcoded formatting in the writer:

| Location | Hardcoded behavior |
| --- | --- |
| `writer_common.py` | `BULLET_PRESET = BULLET_DISC_CIRCLE_SQUARE`, `NUMBERED_PRESET = NUMBERED_DECIMAL_ALPHA_ROMAN`, `HEADER_FILL = RGB(0.85, 0.85, 0.85)`, `BLACK_RGB = RGB(0, 0, 0)`, `VALID_ALIGNMENTS` |
| `writer_common._block_paragraph_specs` | Table caption alignment `START`; figure caption alignment `CENTER`; heading named style from `level`; body/list style `NORMAL_TEXT` |
| `building_docs/paragraph_builder.py` | Paragraph default `alignment="JUSTIFIED"`; hyperlink default `alignment="START"`; linked paragraph default `alignment="JUSTIFIED"`; only `bold`, `italic`, `alignment` exposed |
| `rendering_docs/writer_paragraphs.py` | Caption indents forced to 0; caption label forced bold+italic; caption description forced italic; paragraph supports only bold/italic flags |
| `rendering_docs/writer_lists.py` | List preset chosen only from block type; paragraph style forced `NORMAL_TEXT`; no list indent/text style options |
| `rendering_docs/writer_tables.py` | Header row bold, header fill `HEADER_FILL`, all borders 0.5 pt solid black, cell paragraph alignment `START`, zero indents, zero spacing above/below, first row pinned; glossary tables zero-width black borders, first column bold, alignment `START`, zero indents; equal column widths from `usable_width_pt`; no padding/row-height/vertical-alignment control |
| `rendering_docs/image_renderer.py` | Image alignment from block; `max_width_pt` default to `usable_width_pt`; no border/margin control |
| `rendering_docs/writer_renderer.py` | Formats only blocks in `session.blocks`; reads back table dimensions and cells; does not touch named styles or document style |
| `writing_docs/document_writer.py` | `usable_width_pt` computed from page width and left/right margins only |

Font family and font size are not set explicitly in the writer today. Headings rely on the template's named styles (`HEADING_1`..`HEADING_6`); body text relies on `NORMAL_TEXT`. This is why changing the effective font or size currently requires changing the template's named styles, not the builder call. Table fills, borders, caption emphasis/alignment/indent, list presets, and default paragraph alignment are hardcoded directly in Python.

## 11. Formatting rules observed in the example document

| Property | Observed value |
| --- | --- |
| Base body font | Arial, weight 400, 11 pt |
| Secondary embedded font | Calibri, 10 pt |
| Heading sizes | H1 16 pt, H2 14 pt, H3 12 pt, H4–H6 inherited (with distinct spacing/indents) |
| Title size/alignment | 20 pt, centered |
| Body alignment | `JUSTIFIED`; some headings/lists inherit alignment |
| Body first-line indent | Named style 28.3465 pt; most paragraphs override to 18 pt |
| Body start indent | Most body paragraphs 36 pt |
| Caption alignment | Table captions `START`, figure captions `CENTER` |
| Caption indents | First-line 0, start 0 |
| Caption emphasis in this copy | Label bold; most captions also italic (label bold+italic, description italic); one figure caption uses bold label with regular description |
| Link color | RGB (0.0667, 0.3333, 0.8), underlined |
| Table header fill | RGB (0.851, 0.851, 0.851) |
| Table borders | 0.5 pt solid default black on 12 tables; absent (default) on first two |
| Table cell padding | 5 pt on all sides |
| Table column widths | Equal share of 451.28 pt in 12 tables; fixed widths sum to 451.28 pt |
| Table header behavior | `tableHeader: true` on first row |
| Image width cap | 340 pt observed largest width; margins 9 pt (one image 1.5 pt) |
| Page | A4 595.28 × 841.89 pt, 72 pt left/right/bottom margins |
| Footer margin | 11.34 pt |
