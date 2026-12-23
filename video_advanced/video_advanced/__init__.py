"""Videos, with FFmpeg (advanced): every setting a video's re-encoding has.

Where ``video_ffmpeg`` keeps to the save's shorter side, in the format a video came
in, this one also converts between mp4 and webm; chooses the codec (H.264, H.265, VP9,
AV1) and how hard it tries; limits the longer side, the frame rate and the bit rate;
chooses how a smaller size is resampled; writes 10-bit colour; cuts a long video short;
encodes or leaves out the sound; and leaves out the file's metadata. A video nothing
asks a change of is kept as it came -- or, with only its metadata to leave out, copied
without encoding.

It is a file handler, so the resize step does the rest: an output made before is kept,
the file moves into place whole, its tag file goes with it. While a video encodes, the
save's progress says how far along it is. It needs FFmpeg and FFprobe: on PATH, or
their paths in its settings; a save says before fetching anything if either is missing,
or lacks an encoder asked for.

In the Save dialog under Images, with resizing on, as "Videos, with FFmpeg (advanced)"
under "Other code"; a profile takes it as ``{"handler": "ffmpeg_video_advanced",
"format": "mp4", "codec": "h265", "max_fps": 30}`` in ``images.handlers``.
"""

from __future__ import annotations

import json
import queue
import subprocess
import tempfile
import threading
import time
from functools import lru_cache
from typing import Any

from boorulab.errors import ConfigError
from boorulab.file_handlers import HandlerJob, file_handler
from boorulab.i18n import msg
from boorulab.programs import find_program, where_to_set

from .plan import ENCODERS, FITS, AUDIO, AdvancedVideoOptions, Source, codec_for, plan

__version__ = "1.0.0"

BOORULAB_EXTENSION = {
    "name": "Videos, with FFmpeg (advanced)",
    "version": __version__,
    "api": 1,
    "repository": "https://github.com/bi-toru-to/boorulab-extensions",
    "description": "Converts, resamples and re-encodes webm and mp4 videos "
    "with FFmpeg, with every setting.",
}

__all__ = ["BOORULAB_EXTENSION", "AdvancedVideoOptions", "ffmpeg_video_advanced"]

#: Seconds an FFprobe or an encoder list may take.
PROBE_SECONDS = 60
#: Seconds an encode may go without a word of progress before it is taken for hung.
STALL_SECONDS = 600

CODEC_NAMES = {"h264": "H.264", "h265": "H.265", "vp9": "VP9", "av1": "AV1"}


@lru_cache(maxsize=8)
def encoders(program: str) -> frozenset[str]:
    """The encoders an FFmpeg has, by name."""
    said = subprocess.run(  # noqa: S603 -- FFmpeg as find_program found it, never a saved setting
        [program, "-hide_banner", "-encoders"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=PROBE_SECONDS,
        check=False,
    ).stdout
    return frozenset(
        line.split()[1]
        for line in said.splitlines()
        if len(line.split()) > 1 and len(line.split()[0]) == 6
    )


def _check(options: AdvancedVideoOptions, policy: Any) -> None:
    for program in ("ffmpeg", "ffprobe"):
        if find_program(program) is None:
            raise ConfigError(
                msg(
                    "{tool} was not found: install FFmpeg, and {how}",
                    tool=program.replace("ff", "FF", 1),
                    how=where_to_set(program),
                ),
                field_path=(program,),
            )
    formats = ("mp4", "webm") if options.format == "same" else (options.format,)
    fits = (
        set(FITS["mp4"]) & set(FITS["webm"])
        if options.format == "same"
        else set(FITS[options.format])
    )
    if options.codec != "auto" and options.codec not in fits:
        raise ConfigError(
            msg(
                "{codec} does not go in {format}: choose the format {fits}",
                codec=CODEC_NAMES[options.codec],
                format=options.format
                if options.format != "same"
                else msg("the format each video came in"),
                fits=" or ".join(f for f, codecs in FITS.items() if options.codec in codecs),
            ),
            field_path=("codec",),
            input_value=options.codec,
        )
    if options.ten_bit and options.codec in ("auto", "h264") and "mp4" in formats:
        raise ConfigError(
            msg("10-bit colour needs H.265, VP9 or AV1: choose one of them as the video codec"),
            field_path=("ten_bit",),
        )
    have = encoders(find_program("ffmpeg"))
    needed = {codec_for(options, f) for f in formats}
    for codec in sorted(needed):
        if not have & set(ENCODERS[codec]):
            raise ConfigError(
                msg(
                    "this FFmpeg cannot encode {codec} (it has none of {encoders})",
                    codec=CODEC_NAMES[codec],
                    encoders=", ".join(ENCODERS[codec]),
                ),
                field_path=("codec",),
                input_value=options.codec,
            )
    if options.audio == "keep":
        for fmt in formats:
            if AUDIO[fmt] not in have:
                raise ConfigError(
                    msg(
                        "this FFmpeg cannot encode the sound for {format} ({encoder})",
                        format=fmt,
                        encoder=AUDIO[fmt],
                    ),
                    field_path=("audio",),
                )


def _outputs(ext: str, options: AdvancedVideoOptions) -> tuple[str, ...]:
    return (ext if options.format == "same" else options.format,)


def probe(program: str, path: str) -> Source:
    said = subprocess.run(  # noqa: S603 -- FFmpeg as find_program found it, never a saved setting
        [
            program,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,pix_fmt:"
            "format=duration,bit_rate",
            "-of",
            "json",
            path,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=PROBE_SECONDS,
        check=False,
    )
    if said.returncode:
        raise RuntimeError(f"ffprobe: {(said.stderr.strip().splitlines() or ['?'])[-1]}")
    return Source.from_probe(json.loads(said.stdout or "{}"))


@file_handler(
    "ffmpeg_video_advanced",
    exts=("webm", "mp4"),
    label="Videos, with FFmpeg (advanced)",
    options=AdvancedVideoOptions,
    check=_check,
    outputs=_outputs,
    threads=1,
)
def ffmpeg_video_advanced(job: HandlerJob) -> dict[str, Any] | None:
    """Convert, resample and re-encode webm and mp4 videos with FFmpeg: format, codec,
    size, frame rate, bit rate, length and sound, as chosen."""
    options = job.options
    ffmpeg, ffprobe = find_program("ffmpeg"), find_program("ffprobe")
    if ffmpeg is None or ffprobe is None:  # found when the save was checked; gone since
        raise RuntimeError("FFmpeg or FFprobe is no longer where it was found")
    source = probe(ffprobe, str(job.source))
    out_ext = job.ext if options.format == "same" else options.format
    out = job.temp(out_ext)
    made = plan(
        source,
        job.ext,
        options,
        job.policy.max_short_side,
        str(job.source),
        str(out),
        encoders(ffmpeg),
        ffmpeg,
    )
    if made.command is None:
        return None
    _run(made.command, job, made.seconds)
    what = f"ffmpeg {made.encoder}" if made.encoder else "ffmpeg"
    return {
        "path": out,
        "width": source.width,
        "height": source.height,
        "out_width": made.width,
        "out_height": made.height,
        "reason": f"{what}: {', '.join(made.changes)}",
    }


def _run(command: list[str], job: HandlerJob, seconds: float | None) -> None:
    """Run FFmpeg, saying how far along it is and stopping with the save."""
    lines: queue.Queue[str | None] = queue.Queue()
    with tempfile.TemporaryFile() as said:  # what it says goes to a file, not a full pipe
        process = subprocess.Popen(  # noqa: S603 -- FFmpeg as find_program found it, never a saved setting
            command,
            stdout=subprocess.PIPE,
            stderr=said,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        def read() -> None:
            for line in process.stdout or ():
                lines.put(line)
            lines.put(None)

        threading.Thread(target=read, daemon=True).start()
        heard = time.monotonic()
        while True:
            if job.cancel.is_cancelled:
                process.kill()
                process.wait()
                raise RuntimeError("stopped")
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                # FFmpeg says how far it is twice a second; silence this long is a hang.
                if time.monotonic() - heard > STALL_SECONDS:
                    process.kill()
                    process.wait()
                    raise RuntimeError(
                        f"ffmpeg said nothing for {STALL_SECONDS // 60} minutes and was stopped"
                    ) from None
                continue
            heard = time.monotonic()
            if line is None:
                break
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and seconds and value.isdigit():
                job.progress(int(value) / 1e6 / seconds)
        process.wait()
        if process.returncode:
            said.seek(0)
            last = said.read().decode(errors="replace").strip().splitlines() or ["?"]
            raise RuntimeError(f"ffmpeg: {last[-1]}")
