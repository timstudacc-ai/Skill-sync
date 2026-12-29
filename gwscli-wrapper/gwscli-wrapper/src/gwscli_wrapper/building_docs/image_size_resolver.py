"""Local image dimension policy (ImageSizeResolver service)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..reading_docs import GwscliError

try:
    from PIL import Image
except ImportError:
    Image = None

SUPPORTED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif")
DEFAULT_DPI = 96.0
POINTS_PER_INCH = 72.0


@dataclass(frozen=True)
class Size:
    """Resolved display size in Docs points."""

    width_pt: float
    height_pt: float
    dpi: float


class ImageSizeResolver:
    """Turns a local image file into a Docs display size."""

    def resolve(
        self,
        path: str,
        *,
        max_width_pt: float | None = None,
        dpi: float | None = None,
    ) -> Size:
        """Return the image's display size in points, scaling down to ``max_width_pt``.

        DPI resolution order is explicit ``dpi``, image metadata, then 96 DPI.
        Height is scaled proportionally when the max width clamps the image.
        """
        if Image is None:
            raise GwscliError(
                "Pillow is required to size images; install Pillow before adding images."
            )
        source = Path(path)
        if not source.is_file():
            raise GwscliError(f"Image file was not found: {path}.")
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise GwscliError(
                "Unsupported image format "
                f"{source.suffix!r}; use one of {', '.join(SUPPORTED_EXTENSIONS)}."
            )
        if max_width_pt is not None and (
            not isinstance(max_width_pt, (int, float)) or max_width_pt <= 0
        ):
            raise GwscliError("max_width_pt must be a positive number when provided.")
        if dpi is not None and (not isinstance(dpi, (int, float)) or dpi <= 0):
            raise GwscliError("dpi must be a positive number when provided.")

        try:
            with Image.open(source) as image:
                width_px, height_px = image.size
                metadata_dpi = image.info.get("dpi")
        except OSError as error:
            raise GwscliError(f"Unable to read image dimensions from {path}: {error}") from error

        effective_dpi = self._effective_dpi(metadata_dpi, dpi)
        width_pt = float(width_px) * POINTS_PER_INCH / effective_dpi
        height_pt = float(height_px) * POINTS_PER_INCH / effective_dpi
        if max_width_pt is not None and width_pt > max_width_pt:
            scale = float(max_width_pt) / width_pt
            width_pt = float(max_width_pt)
            height_pt *= scale
        return Size(
            width_pt=round(width_pt, 2),
            height_pt=round(height_pt, 2),
            dpi=effective_dpi,
        )

    @staticmethod
    def _effective_dpi(metadata_dpi: object, override: float | None) -> float:
        """Choose the DPI override, then metadata, then the 96 DPI fallback."""
        if override is not None:
            return float(override)
        if isinstance(metadata_dpi, (tuple, list)):
            candidates = [
                float(value)
                for value in metadata_dpi
                if isinstance(value, (int, float)) and value > 0
            ]
            if candidates:
                return candidates[0]
        if isinstance(metadata_dpi, (int, float)) and metadata_dpi > 0:
            return float(metadata_dpi)
        return DEFAULT_DPI


__all__ = [
    "DEFAULT_DPI",
    "ImageSizeResolver",
    "SUPPORTED_EXTENSIONS",
    "Size",
]
