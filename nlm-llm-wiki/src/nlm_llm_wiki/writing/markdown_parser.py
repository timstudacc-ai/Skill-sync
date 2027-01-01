"""Markdown-to-block parser backed by markdown-it-py.

Unsupported constructs degrade to literal paragraph text rather than being
dropped, so no source content silently disappears from the replicated Drive
document.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeAlias

from markdown_it import MarkdownIt
from markdown_it.token import Token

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


def _merge_segments(
    segments: list[tuple[str, str | None]],
) -> list[tuple[str, str | None]]:
    merged: list[tuple[str, str | None]] = []
    for text, url in segments:
        if not text:
            continue
        if url is None and merged and merged[-1][1] is None:
            merged[-1] = (merged[-1][0] + text, None)
        else:
            merged.append((text, url))
    return merged


def _literal_image(token: Token) -> str:
    attrs: Any = token.attrs if isinstance(token.attrs, Mapping) else {}
    src = str(attrs.get("src") or "")
    title = attrs.get("title")
    if isinstance(title, str) and title:
        return f'![{token.content}]({src} "{title}")'
    return f"![{token.content}]({src})"


def _collect_inline(children: list[Token]) -> list[tuple[str, str | None]]:
    segments: list[tuple[str, str | None]] = []
    index = 0
    while index < len(children):
        token = children[index]
        kind = token.type
        if kind in ("text", "code_inline", "html_inline"):
            segments.append((token.content, None))
        elif kind in ("softbreak", "hardbreak"):
            segments.append((" ", None))
        elif kind == "image":
            segments.append((_literal_image(token), None))
        elif kind == "link_open":
            attrs: Any = token.attrs if isinstance(token.attrs, Mapping) else {}
            href = attrs.get("href")
            depth = 1
            inner: list[Token] = []
            cursor = index + 1
            while cursor < len(children):
                candidate = children[cursor]
                if candidate.type == "link_open":
                    depth += 1
                elif candidate.type == "link_close":
                    depth -= 1
                    if depth == 0:
                        break
                inner.append(candidate)
                cursor += 1
            display = "".join(
                text for text, _url in _collect_inline(inner)
            ).strip()
            if isinstance(href, str) and href.strip() and display:
                segments.append((display, href.strip()))
            elif display:
                segments.append((display, None))
            index = cursor + 1
            continue
        elif kind in (
            "em_open",
            "em_close",
            "strong_open",
            "strong_close",
            "s_open",
            "s_close",
            "link_close",
        ):
            pass
        elif token.children:
            segments.extend(_collect_inline(token.children))
        elif token.content:
            segments.append((token.content, None))
        index += 1
    return segments


def _parse_inline_token(token: Token) -> tuple[str, tuple[InlineRun, ...]]:
    segments = _merge_segments(_collect_inline(token.children or []))
    plain_text = "".join(text for text, _url in segments).strip()
    if not plain_text:
        return "", ()
    if not any(url for _text, url in segments):
        return plain_text, ()
    runs = tuple(InlineRun(text, url) for text, url in segments if text)
    return plain_text, runs


def _inline_text(token: Token) -> str:
    return _parse_inline_token(token)[0]


def _literal_block_text(content: str) -> str:
    return " ".join(line.strip() for line in content.strip().splitlines()).strip()


def _parse_list_item(tokens: list[Token], index: int) -> tuple[list[str], int]:
    cursor = index + 1
    parts: list[str] = []
    nested: list[str] = []
    while cursor < len(tokens):
        token = tokens[cursor]
        if token.type == "list_item_close":
            cursor += 1
            break
        if token.type in ("bullet_list_open", "ordered_list_open"):
            block, cursor = _parse_list(tokens, cursor)
            if block is not None:
                nested.extend(block.items)
            continue
        if token.type == "paragraph_open":
            cursor += 1
            while cursor < len(tokens) and tokens[cursor].type != "paragraph_close":
                if tokens[cursor].type == "inline":
                    text = _inline_text(tokens[cursor])
                    if text:
                        parts.append(text)
                cursor += 1
            if cursor < len(tokens):
                cursor += 1
            continue
        if token.type == "inline":
            text = _inline_text(token)
            if text:
                parts.append(text)
            cursor += 1
            continue
        if token.type in ("fence", "code_block"):
            code = token.content.removesuffix("\n")
            if code:
                parts.append(code)
            cursor += 1
            continue
        if token.type == "html_block":
            text = _literal_block_text(token.content)
            if text:
                parts.append(text)
            cursor += 1
            continue
        cursor += 1
    item_text = " ".join(part.strip() for part in parts if part.strip()).strip()
    items: list[str] = []
    if item_text:
        items.append(item_text)
    items.extend(nested)
    return items, cursor


def _parse_list(tokens: list[Token], index: int) -> tuple[ListBlock | None, int]:
    ordered = tokens[index].type == "ordered_list_open"
    close_type = "ordered_list_close" if ordered else "bullet_list_close"
    items: list[str] = []
    cursor = index + 1
    while cursor < len(tokens):
        token = tokens[cursor]
        if token.type == close_type:
            cursor += 1
            break
        if token.type == "list_item_open":
            item_items, cursor = _parse_list_item(tokens, cursor)
            items.extend(item_items)
            continue
        cursor += 1
    if not items:
        return None, cursor
    return ListBlock(ordered=ordered, items=tuple(items)), cursor


def _parse_table(tokens: list[Token], index: int) -> tuple[TableBlock, int]:
    headers: list[str] = []
    rows: list[list[str]] = []
    in_head = False
    current_row: list[str] | None = None
    cursor = index + 1
    while cursor < len(tokens):
        token = tokens[cursor]
        if token.type == "table_close":
            cursor += 1
            break
        if token.type == "thead_open":
            in_head = True
        elif token.type == "thead_close":
            in_head = False
        elif token.type == "tr_open":
            current_row = []
        elif token.type == "tr_close":
            if current_row is not None:
                if in_head and not headers:
                    headers = current_row
                else:
                    rows.append(current_row)
            current_row = None
        elif token.type == "inline" and current_row is not None:
            current_row.append(_inline_text(token))
        cursor += 1
    width = max(
        [len(headers)] + [len(row) for row in rows]
    ) if headers or rows else 0
    if width == 0:
        width = 1
    padded_headers = tuple(headers + [""] * (width - len(headers)))
    padded_rows = tuple(
        tuple(row + [""] * (width - len(row))) for row in rows
    )
    return TableBlock(headers=padded_headers, rows=padded_rows), cursor


def _parse_tokens(tokens: list[Token]) -> list[Block]:
    blocks: list[Block] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        kind = token.type
        if kind == "heading_open":
            level = int(token.tag[1:])
            text = ""
            index += 1
            while index < len(tokens) and tokens[index].type != "heading_close":
                if tokens[index].type == "inline":
                    text = _inline_text(tokens[index])
                index += 1
            if index < len(tokens):
                index += 1
            text = text.strip()
            if text and 1 <= level <= 6:
                blocks.append(HeadingBlock(level=level, text=text))
            continue
        if kind == "paragraph_open":
            text = ""
            runs: tuple[InlineRun, ...] = ()
            index += 1
            while index < len(tokens) and tokens[index].type != "paragraph_close":
                if tokens[index].type == "inline":
                    text, runs = _parse_inline_token(tokens[index])
                index += 1
            if index < len(tokens):
                index += 1
            if text:
                blocks.append(ParagraphBlock(text, runs))
            continue
        if kind in ("bullet_list_open", "ordered_list_open"):
            block, index = _parse_list(tokens, index)
            if block is not None:
                blocks.append(block)
            continue
        if kind == "table_open":
            table, index = _parse_table(tokens, index)
            blocks.append(table)
            continue
        if kind in ("fence", "code_block"):
            blocks.append(CodeBlock(token.content.removesuffix("\n")))
            index += 1
            continue
        if kind == "hr":
            blocks.append(RuleBlock())
            index += 1
            continue
        if kind == "html_block":
            text = _literal_block_text(token.content)
            if text:
                blocks.append(ParagraphBlock(text))
            index += 1
            continue
        if kind.endswith("_open") or kind.endswith("_close"):
            index += 1
            continue
        if kind == "inline":
            text, runs = _parse_inline_token(token)
            if text:
                blocks.append(ParagraphBlock(text, runs))
            index += 1
            continue
        if token.children:
            text, runs = _parse_inline_token(token)
            if text:
                blocks.append(ParagraphBlock(text, runs))
            index += 1
            continue
        if token.content:
            text = _literal_block_text(token.content)
            if text:
                blocks.append(ParagraphBlock(text))
        index += 1
    return blocks


class MarkdownBlockParser:
    """Parse Markdown into blocks that always start with a level-1 heading."""

    def __init__(self) -> None:
        self._markdown = MarkdownIt("commonmark").enable("table").enable(
            "strikethrough"
        )

    def _fallback_heading_text(self, fallback_title: str) -> str:
        text = ""
        for token in self._markdown.parseInline(fallback_title):
            if token.type == "inline":
                text = _inline_text(token)
                break
        return text.strip() or "Untitled"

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
            cannot replace the body cleanly. Nested lists are flattened into
            the enclosing flat list block, and table rows are padded to the
            widest row so the rendered table has rectangular cells.
        """
        text = markdown_text.lstrip("\ufeff")
        blocks = _parse_tokens(self._markdown.parse(text))
        if blocks and isinstance(blocks[0], HeadingBlock) and blocks[0].level == 1:
            return blocks
        return [
            HeadingBlock(level=1, text=self._fallback_heading_text(fallback_title)),
            *blocks,
        ]
