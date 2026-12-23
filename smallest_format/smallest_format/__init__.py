"""Smallest of several formats: each image saved in whichever format makes it smallest.

A file handler: for each image it writes every format named -- e.g. PNG and lossless
WebP -- and keeps the smallest, so a folder may end with a mix of extensions. It calls
libvips through pyvips because BooruLab already has it; a handler may call any library
it likes the same way. The resize step does the rest: the size from the save's
"Shorter side at most", outputs made before kept, tag files carried along.

In the Save dialog under Images, with resizing on, as "Smallest of several formats"
under "Other code"; a profile takes it as ``{"handler": "smallest_format", "formats":
["png", "webp"]}`` in ``images.handlers``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from boorulab.file_handlers import HandlerJob, file_handler

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Smallest of several formats",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Saves each image in whichever format is smallest.",
}

Format = Literal["png", "webp", "jpg"]


class SmallestOptions(BaseModel):
    formats: tuple[Format, ...] = Field(
        default=("png", "webp"),
        min_length=1,
        title="Formats tried",
        description="The formats tried; the smallest is kept.",
    )
    lossless: bool = Field(
        default=True,
        title="Lossless WebP",
        description="WebP losslessly, as PNG is; JPEG is never lossless, and loses transparency.",
    )


def _outputs(ext: str, options: SmallestOptions) -> tuple[str, ...]:
    return options.formats


@file_handler(
    "smallest_format",
    exts={"png", "jpg", "jpeg", "webp"},
    label="Smallest of several formats",
    options=SmallestOptions,
    outputs=_outputs,
)
def smallest_format(job: HandlerJob) -> dict[str, Any]:
    """Write each image in every format named and keep the smallest file."""
    import pyvips

    image = pyvips.Image.new_from_file(str(job.source), access="sequential")
    width, height = image.width, image.height
    out_width, out_height = job.target_size(width, height)
    if (out_width, out_height) != (width, height):
        image = pyvips.Image.new_from_file(str(job.source)).resize(out_width / width)
    image = image.copy_memory()  # written several times over
    written = []
    for fmt in job.options.formats:
        path = job.temp(fmt)
        if fmt == "webp":
            image.write_to_file(str(path), lossless=job.options.lossless)
        elif fmt == "jpg":
            flat = (
                image.flatten(background=list(job.policy.background)) if image.hasalpha() else image
            )
            flat.write_to_file(str(path), Q=job.policy.quality)
        else:
            image.write_to_file(str(path))
        written.append(path)
    smallest = min(written, key=lambda p: p.stat().st_size)
    return {
        "path": smallest,
        "width": width,
        "height": height,
        "out_width": image.width,
        "out_height": image.height,
        "reason": "smallest of "
        + ", ".join(f"{p.suffix[1:]} {p.stat().st_size:,} B" for p in written),
    }
