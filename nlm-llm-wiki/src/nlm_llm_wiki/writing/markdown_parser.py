"""Minimal Markdown-to-block parser for the constructs the Docs writer renders.

Unsupported constructs degrade to literal text rather than being dropped, so
no source content silently disappears from the replicated Drive document.
"""

from __future__ import annotations

import re
from typing import TypeAlias

from .blocks import (
    CodeBlock,
    HeadingBlock,
    InlineRun,
    ListBlock,
    ParagraphBlock,
    RuleBlock,
    TableBlock,
)

Block: TypeAlias = (
    HeadingBlock
    | ParagraphBlock
    | ListBlock
    | TableBlock
    | CodeBlock
    | RuleBlock
)

_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})(?!#)\s+(.*?)\s*#*\s*$")
_BULLET_RE = re.compile(r"^\s{0,3}[-*+]\s+(.*)$")
_ORDERED_RE = re.compile(r"^\s{0,3}\d+[.)]\s+(.*)$")
_RULE_RE = re.compile(r"^\s{0,3}(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})$")
_FENCE_RE = re.compile(r"^\s{0,3}```")
_TABLE_SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")
_INLINE_RE = re.compile(r"(!\[[^\]]*\]\([^)]*\)|\[[^\]]+\]\([^)]+\))")
_LINK_RE = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")


def _clean_inline(text: str) -> str:
    """Strip inline Markdown markers to readable plain text.

    Underscore emphasis requires non-word boundaries so `snake_case`
    identifiers survive unchanged.
    """
    cleaned = re.sub(r"`([^`]+)`", r"\1", text)
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned)
    cleaned = re.sub(r"~~(.+?)~~", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"\1", cleaned)
    cleaned = re.sub(
        r"(?<![A-Za-z0-9_])_(?!\s)(.+?)(?<!\s)_(?![A-Za-z0-9_])",
        r"\1",
        cleaned,
    )
    return cleaned


def _parse_inline(text: str) -> tuple[str, tuple[InlineRun, ...]]:
    """Split inline text into plain text and link-preserving runs.

    Returns:
        The joined plain text and, only when at least one link exists, the
        ordered runs containing both plain and linked spans. Images stay
        literal text because the writer does not upload extra Drive resources.
    """
    plain_parts: list[str] = []
    runs: list[InlineRun] = []
    has_link = False
    position = 0
    for match in _INLINE_RE.finditer(text):
        if match.start() > position:
            segment = _clean_inline(text[position : match.start()])
            if segment:
                plain_parts.append(segment)
                runs.append(InlineRun(segment))
        token = match.group(0)
        if token.startswith("!["):
            plain_parts.append(token)
            runs.append(InlineRun(token))
        else:
            link_match = _LINK_RE.match(token)
            if link_match is None:
                plain_parts.append(token)
                runs.append(InlineRun(token))
            else:
                display = _clean_inline(link_match.group(1)).strip()
                url = link_match.group(2).strip()
                if display and url:
                    plain_parts.append(display)
                    runs.append(InlineRun(display, url))
                    has_link = True
                else:
                    plain_parts.append(token)
                    runs.append(InlineRun(token))
        position = match.end()
    if position < len(text):
        segment = _clean_inline(text[position:])
        if segment:
            plain_parts.append(segment)
            runs.append(InlineRun(segment))
    plain_text = "".join(plain_parts).strip()
    if not plain_text:
        return "", ()
    if not has_link:
        return plain_text, ()
    return plain_text, tuple(run for run in runs if run.text)


def _plain_inline(text: str) -> str:
    """Return inline display text with markup stripped and links flattened."""
    plain, _runs = _parse_inline(text)
    return plain


def _split_table_row(line: str) -> list[str]:
    """Split a pipe-table row into cells, honoring escaped `\\|` pipes.

    Outer pipes are optional and stripped; an escaped trailing pipe remains
    cell content rather than a delimiter.
    """
    row = line.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    cells = re.split(r"(?<!\\)\|", row)
    return [cell.replace("\\|", "|").strip() for cell in cells]


def _is_table_separator(line: str) -> bool:
    """Recognize a pipe-table delimiter row with colon/dash cells."""
    if "|" not in line:
        return False
    cells = _split_table_row(line)
    if not cells:
        return False
    return all(_TABLE_SEPARATOR_CELL_RE.match(cell) for cell in cells)


class MarkdownBlockParser:
    """Parse Markdown into blocks that always start with a level-1 heading."""

    def parse(self, markdown_text: str, *, fallback_title: str) -> list[Block]:
        """Parse Markdown text into a normalized block list.

        Args:
            markdown_text: Raw Markdown content; a leading BOM is ignored.
            fallback_title: Heading text used when the document does not
                already start with a level-1 heading.

        Returns:
            Blocks whose first element is always a level-1 heading.

        Note:
            The leading H1 invariant is required because the Docs writer needs
            a top-level regeneration point; without it an in-place update
            cannot replace the body cleanly. Table rows are padded to the
            widest row so the rendered table has rectangular cells.
        """
        text = markdown_text.lstrip("\ufeff")
        lines = text.splitlines()
        blocks: list[Block] = []
        index = 0
        total = len(lines)

        while index < total:
            line = lines[index]
            if not line.strip():
                index += 1
                continue

            if _FENCE_RE.match(line):
                index += 1
                code_lines: list[str] = []
                while index < total and not re.match(
                    r"^\s{0,3}```\s*$", lines[index]
                ):
                    code_lines.append(lines[index])
                    index += 1
                if index < total:
                    index += 1
                blocks.append(CodeBlock("\n".join(code_lines)))
                continue

            heading_match = _HEADING_RE.match(line)
            if heading_match:
                heading_text = _plain_inline(heading_match.group(2)).strip()
                if heading_text:
                    blocks.append(
                        HeadingBlock(
                            level=len(heading_match.group(1)),
                            text=heading_text,
                        )
                    )
                index += 1
                continue

            if _RULE_RE.match(line):
                blocks.append(RuleBlock())
                index += 1
                continue

            if (
                "|" in line
                and index + 1 < total
                and _is_table_separator(lines[index + 1])
            ):
                headers = [
                    _plain_inline(cell) for cell in _split_table_row(line)
                ]
                index += 2
                raw_rows: list[list[str]] = []
                while index < total:
                    row_line = lines[index]
                    if (
                        not row_line.strip()
                        or "|" not in row_line
                        or _FENCE_RE.match(row_line)
                        or _HEADING_RE.match(row_line)
                    ):
                        break
                    raw_rows.append(
                        [
                            _plain_inline(cell)
                            for cell in _split_table_row(row_line)
                        ]
                    )
                    index += 1
                width = max(
                    [len(headers)] + [len(row) for row in raw_rows]
                )
                if width == 0:
                    width = 1
                headers.extend([""] * (width - len(headers)))
                rows = tuple(
                    tuple(row + [""] * (width - len(row)))
                    for row in raw_rows
                )
                blocks.append(
                    TableBlock(
                        headers=tuple(headers),
                        rows=rows,
                    )
                )
                continue

            bullet_match = _BULLET_RE.match(line)
            if bullet_match:
                items: list[str] = []
                while index < total:
                    match = _BULLET_RE.match(lines[index])
                    if not match:
                        break
                    item = _plain_inline(match.group(1)).strip()
                    if item:
                        items.append(item)
                    index += 1
                if items:
                    blocks.append(
                        ListBlock(ordered=False, items=tuple(items))
                    )
                continue

            ordered_match = _ORDERED_RE.match(line)
            if ordered_match:
                items = []
                while index < total:
                    match = _ORDERED_RE.match(lines[index])
                    if not match:
                        break
                    item = _plain_inline(match.group(1)).strip()
                    if item:
                        items.append(item)
                    index += 1
                if items:
                    blocks.append(
                        ListBlock(ordered=True, items=tuple(items))
                    )
                continue

            paragraph_lines = [line.strip()]
            index += 1
            while index < total:
                next_line = lines[index]
                if not next_line.strip():
                    break
                if (
                    _HEADING_RE.match(next_line)
                    or _FENCE_RE.match(next_line)
                    or _RULE_RE.match(next_line)
                    or _BULLET_RE.match(next_line)
                    or _ORDERED_RE.match(next_line)
                ):
                    break
                if (
                    "|" in next_line
                    and index + 1 < total
                    and _is_table_separator(lines[index + 1])
                ):
                    break
                paragraph_lines.append(next_line.strip())
                index += 1
            plain_text, runs = _parse_inline(" ".join(paragraph_lines))
            if plain_text:
                blocks.append(ParagraphBlock(plain_text, runs))

        heading = _plain_inline(fallback_title).strip() or "Untitled"
        if (
            blocks
            and isinstance(blocks[0], HeadingBlock)
            and blocks[0].level == 1
        ):
            return blocks
        return [HeadingBlock(level=1, text=heading), *blocks]
