"""Image block authoring (ImageBuilder service)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..reading_docs import GwscliError
from ..writer_common import VALID_ALIGNMENTS
from .image_id_resolver import ImageIdResolver
from .image_loader import ImageLoader
from .image_size_resolver import ImageSizeResolver

if TYPE_CHECKING:
    from ..writing_docs import DocumentSession


class ImageBuilder:
    """Orchestrates sizing, upload, and sharing into one self-contained block."""

    def __init__(
        self,
        session: DocumentSession,
        *,
        size_resolver: ImageSizeResolver | None = None,
        loader: ImageLoader | None = None,
        id_resolver: ImageIdResolver | None = None,
    ) -> None:
        self._session = session
        self._sizes = size_resolver or ImageSizeResolver()
        self._loader = loader or ImageLoader(
            session.timeout, executable=session.executable
        )
        self._ids = id_resolver or ImageIdResolver(
            session.timeout, executable=session.executable
        )

    def add_image(
        self,
        path: str,
        name: str | None = None,
        *,
        alt: str = "",
        max_width_pt: float | None = None,
        dpi: float | None = None,
        alignment: str = "CENTER",
    ) -> DocumentSession:
        """Upload and share one local image, then append an image block.

        Unlike other builder methods this performs a Drive upload and public
        link sharing immediately; ``save()`` only inserts the resolved URI.
        Width defaults to the document's usable page width when not given.
        """
        if not isinstance(path, str) or not path.strip():
            raise GwscliError("image path must be a non-empty string.")
        resolved_name = self._resolve_name(path, name)
        if not isinstance(alt, str):
            raise GwscliError("image alt text must be a string.")
        if not isinstance(alignment, str) or alignment.upper() not in VALID_ALIGNMENTS:
            raise GwscliError(
                f"alignment must be one of {', '.join(VALID_ALIGNMENTS)}."
            )

        limit = max_width_pt if max_width_pt is not None else self._session.usable_width_pt
        size = self._sizes.resolve(path, max_width_pt=limit, dpi=dpi)
        file_payload = self._loader.load(path, resolved_name)
        uri = self._ids.resolve(file_payload)
        file_id = file_payload.get("id")
        if not isinstance(file_id, str) or not file_id.strip():
            raise GwscliError("Drive upload response is missing a non-empty file id.")

        self._session.blocks.append(
            {
                "type": "image",
                "path": path,
                "name": resolved_name,
                "alt": alt,
                "width_pt": size.width_pt,
                "height_pt": size.height_pt,
                "uri": uri,
                "drive_file_id": file_id,
                "alignment": alignment.upper(),
            }
        )
        return self._session

    @staticmethod
    def _resolve_name(path: str, name: str | None) -> str:
        """Default the Drive upload title to the source file's basename."""
        if name is None:
            return Path(path).name
        if not isinstance(name, str) or not name.strip():
            raise GwscliError("image name must be a non-empty string.")
        return name


__all__ = [
    "ImageBuilder",
]
