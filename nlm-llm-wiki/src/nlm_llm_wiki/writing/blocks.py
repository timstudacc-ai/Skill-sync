from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InlineRun:
    text: str
    url: str | None = None


@dataclass(frozen=True)
class HeadingBlock:
    level: int
    text: str


@dataclass(frozen=True)
class ParagraphBlock:
    text: str
    runs: tuple[InlineRun, ...] = ()


@dataclass(frozen=True)
class ListBlock:
    ordered: bool
    items: tuple[str, ...]


@dataclass(frozen=True)
class TableBlock:
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class CodeBlock:
    text: str


@dataclass(frozen=True)
class RuleBlock:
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
