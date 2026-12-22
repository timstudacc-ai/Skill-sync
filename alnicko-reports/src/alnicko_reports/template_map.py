"""Exact-name template lookup backed by bundled templates.json."""

from __future__ import annotations

import importlib.resources
import json
from collections.abc import Mapping

from .errors import AlnickoReportError


def _validate_entries(entries: object) -> dict[str, str]:
    if not isinstance(entries, Mapping):
        raise AlnickoReportError("templates.json must contain a JSON object.")
    if not entries:
        raise AlnickoReportError("templates.json must not be empty.")
    validated: dict[str, str] = {}
    for name, file_id in entries.items():
        if not isinstance(name, str) or not name.strip():
            raise AlnickoReportError(
                "every template name must be a non-empty string."
            )
        if not isinstance(file_id, str) or not file_id.strip():
            raise AlnickoReportError(
                f"template {name!r} must map to a non-empty file ID string."
            )
        validated[name] = file_id
    return validated


def _parse_entries(text: str) -> dict[str, str]:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise AlnickoReportError(
                    f"duplicate template name {key!r} in templates.json."
                )
            result[key] = value
        return result

    try:
        data = json.loads(text, object_pairs_hook=reject_duplicates)
    except AlnickoReportError:
        raise
    except (TypeError, json.JSONDecodeError) as err:
        raise AlnickoReportError(
            f"templates.json is not valid JSON: {err}"
        ) from err
    return _validate_entries(data)


def _load_package_entries() -> dict[str, str]:
    resource = importlib.resources.files("alnicko_reports").joinpath(
        "references/templates.json"
    )
    try:
        text = resource.read_text(encoding="utf-8")
    except OSError as err:
        raise AlnickoReportError(
            f"cannot read bundled templates.json: {err}"
        ) from err
    return _parse_entries(text)


class TemplateMap:
    """Flat exact-name-to-Drive-ID map for Alnicko templates."""

    def __init__(self, entries: Mapping[str, str] | None = None) -> None:
        if entries is None:
            entries = _load_package_entries()
        self._entries = _validate_entries(entries)

    @classmethod
    def default(cls) -> TemplateMap:
        return cls(_load_package_entries())

    def resolve(self, name: str) -> str:
        if not isinstance(name, str) or not name.strip():
            raise AlnickoReportError(
                "template name must be a non-empty string."
            )
        try:
            return self._entries[name]
        except KeyError:
            raise AlnickoReportError(
                f"unknown Alnicko template name: {name!r}; "
                "use an exact name from TemplateMap.names()."
            ) from None

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._entries))


__all__ = ["TemplateMap"]
