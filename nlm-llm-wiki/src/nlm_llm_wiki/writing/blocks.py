"""Neutral Markdown block value objects shared by the parser and writer."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InlineRun:
    """Text span that renders as a hyperlink when `url` is set."""

    text: str
    url: str | None = None


@dataclass(frozen=True)
class HeadingBlock:
    """ATX heading; `level` maps directly to the Docs heading level 1 to 6."""

    level: int
    text: str


@dataclass(frozen=True)
class ParagraphBlock:
    """Paragraph text with optional link runs.

    `runs` is populated only when the paragraph contains at least one link;
    link-free paragraphs carry their text in `text` alone.
    """

    text: str
    runs: tuple[InlineRun, ...] = ()


@dataclass(frozen=True)
class ListBlock:
    """Contiguous bullet or numbered list; `ordered` picks the builder method."""

    ordered: bool
    items: tuple[str, ...]


@dataclass(frozen=True)
class TableBlock:
    """Pipe table with a header row; the parser pads short rows with blanks."""

    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class CodeBlock:
    """Fenced code block; the writer renders it as monospace paragraphs."""

    text: str


@dataclass(frozen=True)
class RuleBlock:
    """Horizontal rule; rendered as a plain separator paragraph."""

    pass


__all__ = [
    "CodeBlock",
    "HeadingBlock",
    "InlineRun",
    "ListBlock",
    "ParagraphBlock",
    "RuleBlock",
    "TableBlock",
]
