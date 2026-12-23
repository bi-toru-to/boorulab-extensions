"""Videos, with FFmpeg: videos resized as the Save dialog resizes images.

Deliberately simple: a video's shorter side follows the save's own "Shorter side at
most", in the format it came in (VP9 and Opus for webm, H.264 and AAC for mp4), at a
quality and speed you choose. It is a file handler -- code that makes a file's output
in place of the resize step's copy -- so the step still does the rest: an output made
before is kept, the file moves into place whole, its tag file goes with it, and the
original is deleted only if asked.

In the Save dialog under Images, with resizing on, as "Videos, with FFmpeg" under
"Other code"; a profile takes it as ``{"handler": "ffmpeg_video", "crf": 30}`` in
``images.handlers``. It needs FFmpeg: on PATH, or its whole path in ``BOORULAB_FFMPEG``
(never a saved setting, so a collection cannot choose what runs); a save says so before
fetching anything if it is missing.
"""

from __future__ import annotations

import subprocess
import tempfile
import time
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from boorulab.errors import ConfigError
from boorulab.file_handlers import HandlerJob, file_handler
from boorulab.i18n import msg
from boorulab.programs import find_program, no_chosen_program, where_to_set

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Videos, with FFmpeg",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Resizes webm and mp4 videos with FFmpeg.",
}


class VideoOptions(BaseModel):
    crf: int = Field(
        default=30,
        ge=0,
        le=51,
        title="Quality (CRF)",
        description="Lower is better and larger. Around 23 to 32 is usual.",
    )
    preset: Literal["veryfast", "fast", "medium", "slow"] = Field(
        default="medium", title="Speed (mp4)", description="For mp4: slower makes a smaller file."
    )
    always: bool = Field(
        default=False,
        title="Encode every video",
        description="Encode every video again, even with no size limit, to "
        "shrink them by quality alone.",
    )
    audio: bool = Field(default=True, title="Keep the sound", description="Keep the sound.")

    @model_validator(mode="before")
    @classmethod
    def _no_program(cls, values: Any) -> Any:
        return no_chosen_program(values, "ffmpeg")


#: Seconds an encode may go without its output growing before it is taken for hung.
STALL_SECONDS = 600

CODECS = {
    "webm": (["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1"], ["-c:a", "libopus"]),
    "mp4": (["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"], ["-c:a", "aac"]),
}


def _check(options: VideoOptions, policy: Any) -> None:
    if find_program("ffmpeg") is None:
        raise ConfigError(
            msg("FFmpeg was not found: install it, and {how}", how=where_to_set("ffmpeg")),
            field_path=("ffmpeg",),
        )


@file_handler(
    "ffmpeg_video",
    exts=tuple(CODECS),
    label="Videos, with FFmpeg",
    options=VideoOptions,
    check=_check,
    threads=1,
)
def ffmpeg_video(job: HandlerJob) -> dict[str, Any] | None:
    """Resize webm and mp4 videos with FFmpeg: the shorter side at most the save's own
    limit, never enlarged, in the same format."""
    options, short = job.options, job.policy.max_short_side
    if not short and not options.always:
        return None  # nothing asked of it: kept as it came
    video, audio = CODECS[job.ext]
    quality = ["-crf", str(options.crf)] + (["-preset", options.preset] if job.ext == "mp4" else [])
    # The shorter side at most `short`, the other in proportion (even, as encoders want).
    fit = f"'if(gt(iw,ih),-2,min({short},iw))':'if(gt(iw,ih),min({short},ih),-2)'"
    scale = ["-vf", f"scale={fit}"] if short else []
    out = job.temp()
    command = [
        find_program("ffmpeg"),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-i",
        str(job.source),
        *scale,
        *video,
        *quality,
        *(audio if options.audio else ["-an"]),
        str(out),
    ]
    # What it says goes to a file, not a pipe nobody reads while it runs.
    with tempfile.TemporaryFile() as said:
        process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=said)  # noqa: S603 -- FFmpeg as find_program found it, never a saved setting
        size, grew = -1, time.monotonic()
        while process.poll() is None:  # stopped with the save, not after the whole video
            if job.cancel.is_cancelled:
                process.kill()
                process.wait()
                raise RuntimeError("stopped")
            now_size = out.stat().st_size if out.exists() else 0
            if now_size != size:
                size, grew = now_size, time.monotonic()
            elif time.monotonic() - grew > STALL_SECONDS:  # its output stopped growing: hung
                process.kill()
                process.wait()
                raise RuntimeError(
                    f"ffmpeg wrote nothing for {STALL_SECONDS // 60} minutes and was stopped"
                )
            time.sleep(0.2)
        if process.returncode:
            said.seek(0)
            last = said.read().decode(errors="replace").strip().splitlines() or ["?"]
            raise RuntimeError(f"ffmpeg: {last[-1]}")
    return {"path": out, "reason": f"ffmpeg, crf {options.crf}"}
