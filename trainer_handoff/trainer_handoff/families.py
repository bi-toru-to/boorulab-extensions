"""Model families: what a dataset for a kind of model needs -- its size, the frame counts
and rate its videos should have, and whether its text encoder reads tags or sentences.

A family, not a model: the trainers group them so, and a new model mostly joins one.
FLUX.2 or Chroma reads a caption as a language model does; Wan wants 16 frames a second
and 4k+1 frames; LTX 8k+1. A model with no family here takes the nearest, its numbers
set by hand in the step's settings. Models whose weights are not published cannot be
trained on a computer at all, whichever family they resemble.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from boorulab.i18n import msg


@dataclass(frozen=True)
class Family:
    name: str
    label: str
    #: "image" or "video".
    kind: str
    #: The side of the square whose area each picture is trained at.
    resolution: int
    #: Frame counts videos are cut to (1 for pictures), the model's own rule.
    frames: tuple[int, ...] = ()
    #: The frame rate its videos should have, when it has one.
    fps: int | None = None
    #: Its frame counts are this many at a time, plus one (4: 17, 21, 25...).
    step: int | None = None
    #: "tags" or "sentences": what its text encoder was trained on.
    captions: str = "tags"
    #: What it is, for the notes: the models it covers.
    models: str = ""
    #: The trainers known to take it, best first.
    trainers: tuple[str, ...] = ()

    @property
    def choice(self) -> str:
        """The family in a form's list: nobody knows theirs but by a model's name."""
        return f"{self.label}: {self.models}" if self.kind == "image" else self.label

    def counted(self, frames: Iterable[int]) -> tuple[int, ...]:
        """``frames`` as the model can take them: each rounded down to one its rule
        allows, as musubi-tuner does too; none for a picture model."""
        if self.kind == "image":
            return ()
        step = self.step or 1
        return tuple(sorted({1 + (n - 1) // step * step for n in frames}))


FAMILIES: dict[str, Family] = {
    f.name: f
    for f in (
        Family(
            "tag_image",
            msg("Pictures, tag-trained models"),
            "image",
            1024,
            captions="tags",
            models="SDXL, Illustrious, NoobAI, Anima, SD 1.5",
            trainers=("kohya_sd_scripts", "diffusion_pipe", "ai_toolkit", "simpletuner"),
        ),
        Family(
            "text_image",
            msg("Pictures, models reading sentences"),
            "image",
            1024,
            captions="sentences",
            models="FLUX.1, FLUX.2, Krea, Chroma, Qwen-Image, Z-Image, HiDream",
            trainers=(
                "ai_toolkit",
                "musubi_tuner",
                "diffusion_pipe",
                "simpletuner",
                "kohya_sd_scripts",
            ),
        ),
        Family(
            "wan_video",
            msg("Videos, Wan"),
            "video",
            480,
            frames=(1, 17, 33, 49, 81),
            fps=16,
            step=4,
            captions="sentences",
            models="Wan 2.1, Wan 2.2",
            trainers=("musubi_tuner", "diffusion_pipe", "ai_toolkit", "simpletuner"),
        ),
        Family(
            "ltx_video",
            msg("Videos, LTX"),
            "video",
            512,
            frames=(1, 25, 49, 97),
            fps=24,
            step=8,
            captions="sentences",
            models="LTX-Video, LTX-2",
            trainers=("diffusion_pipe", "ai_toolkit", "simpletuner"),
        ),
        Family(
            "hunyuan_video",
            msg("Videos, HunyuanVideo"),
            "video",
            512,
            frames=(1, 25, 45, 65),
            fps=24,
            step=4,
            captions="sentences",
            models="HunyuanVideo",
            trainers=("musubi_tuner", "diffusion_pipe", "simpletuner"),
        ),
        Family(
            "other_video",
            msg("Videos, another model"),
            "video",
            512,
            frames=(1, 33),
            fps=None,
            captions="sentences",
            models="",
            trainers=("diffusion_pipe", "musubi_tuner"),
        ),
    )
}
