"""Copy an exact Alnicko template into a new Google Doc."""

from __future__ import annotations

from gwscli_wrapper.drive_ops import CopiedDocument, DocumentCopier

from .errors import AlnickoReportError
from .template_map import TemplateMap


class TemplateInserter:
    """Resolves an exact template name and copies it to an explicit folder."""

    def __init__(
        self,
        template_map: TemplateMap,
        copier: DocumentCopier | None = None,
        *,
        timeout: float = 30,
        executable: str | None = None,
    ) -> None:
        if not isinstance(template_map, TemplateMap):
            raise AlnickoReportError(
                "template_map must be a TemplateMap instance."
            )
        if copier is None:
            copier = DocumentCopier(timeout=timeout, executable=executable)
        self._template_map = template_map
        self._copier = copier

    def insert(
        self,
        template_name: str,
        title: str,
        parent_id: str,
    ) -> CopiedDocument:
        if not isinstance(title, str) or not title.strip():
            raise AlnickoReportError("title must be a non-empty string.")
        if not isinstance(parent_id, str) or not parent_id.strip():
            raise AlnickoReportError("parent_id must be a non-empty string.")
        file_id = self._template_map.resolve(template_name)
        return self._copier.copy_file(
            file_id,
            title,
            parent_id=parent_id,
        )


__all__ = ["TemplateInserter"]
