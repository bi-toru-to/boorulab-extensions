"""What a video needs, and the FFmpeg command that does it -- from what ffprobe says of
the source and the settings, with no FFmpeg run here, so it is tested without one."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import AbstractSet, Any, Literal

from pydantic import BaseModel, Field, model_validator

from boorulab.programs import no_chosen_program

Format = Literal["same", "mp4", "webm"]
Codec = Literal["auto", "h264", "h265", "vp9", "av1"]
Speed = Literal["fastest", "fast", "medium", "slow", "slowest"]
Scaler = Literal["lanczos", "bicubic", "spline", "area", "bilinear"]

#: Codecs each format holds; "auto" is the first.
FITS = {"mp4": ("h264", "h265", "av1"), "webm": ("vp9", "av1")}
#: The encoder of each codec, the first FFmpeg has; AV1 has two.
ENCODERS = {
    "h264": ("libx264",),
    "h265": ("libx265",),
    "vp9": ("libvpx-vp9",),
    "av1": ("libsvtav1", "libaom-av1"),
}
AUDIO = {"mp4": "aac", "webm": "libopus"}
#: The quality each encoder is usually run at: a CRF, lower being better.
CRF = {"libx264": 23, "libx265": 28, "libvpx-vp9": 32, "libsvtav1": 35, "libaom-av1": 32}
#: Each encoder's own word for how hard it tries.
SPEEDS: dict[str, dict[str, str | int]] = {
    "x26x": {
        "fastest": "veryfast",
        "fast": "fast",
        "medium": "medium",
        "slow": "slow",
        "slowest": "veryslow",
    },
    "libvpx-vp9": {"fastest": 5, "fast": 4, "medium": 2, "slow": 1, "slowest": 0},
    "libsvtav1": {"fastest": 10, "fast": 8, "medium": 6, "slow": 4, "slowest": 2},
    "libaom-av1": {"fastest": 8, "fast": 6, "medium": 4, "slow": 2, "slowest": 1},
}


class AdvancedVideoOptions(BaseModel):
    format: Format = Field(
        default="same", title="Format", description="mp4 or webm, or the one each video came in."
    )
    codec: Codec = Field(
        default="auto",
        title="Video codec",
        description="auto: H.264 in mp4, VP9 in webm. H.265 and AV1 make "
        "smaller files, more slowly; H.264 and H.265 go in mp4, VP9 in "
        "webm, AV1 in either.",
    )
    crf: int | None = Field(
        default=None,
        ge=0,
        le=63,
        title="Quality (CRF)",
        description="Lower is better and larger. Empty: the codec's "
        "usual (23 for H.264, 28 for H.265, 32 for VP9, 35 for AV1).",
    )
    speed: Speed = Field(
        default="medium",
        title="Speed",
        description="Slower makes a smaller file at the same quality.",
    )
    max_long_side: int | None = Field(
        default=None,
        ge=16,
        title="Longer side at most",
        description="Beside the save's shorter side: the longer one at most this, in pixels.",
    )
    scaler: Scaler = Field(
        default="lanczos",
        title="Resampling",
        description="How a smaller size is drawn: lanczos is sharpest, "
        "area softest; bicubic and spline between.",
    )
    max_fps: float | None = Field(
        default=None,
        gt=0,
        le=240,
        title="Frame rate at most",
        description="A higher frame rate is lowered to this; a lower one is kept.",
    )
    max_kbps: int | None = Field(
        default=None,
        ge=50,
        title="Bit rate at most (kbit/s)",
        description="A ceiling on the video's bit rate, for a "
        "place that limits it. Empty: quality alone decides.",
    )
    ten_bit: bool = Field(
        default=False,
        title="10-bit colour",
        description="Smoother gradients, for H.265, VP9 and AV1; some players cannot show it.",
    )
    audio: Literal["keep", "drop"] = Field(
        default="keep", title="Sound", description="Kept (encoded again) or left out."
    )
    audio_kbps: int = Field(
        default=128,
        ge=32,
        le=512,
        title="Sound bit rate (kbit/s)",
        description="AAC in mp4, Opus in webm.",
    )
    max_seconds: float | None = Field(
        default=None,
        gt=0,
        title="Longest kept (seconds)",
        description="A longer video is cut to its first this many seconds.",
    )
    keep_metadata: bool = Field(
        default=True,
        title="Keep metadata",
        description="The title, dates and other tags in the file; off, they are left out.",
    )
    always: bool = Field(
        default=False,
        title="Encode every video",
        description="Encode a video again even when nothing above asks "
        "for it, to shrink it by quality alone.",
    )

    @model_validator(mode="before")
    @classmethod
    def _no_program(cls, values: Any) -> Any:
        # Which FFmpeg runs is the user's (PATH, BOORULAB_FFMPEG), never a collection's.
        return no_chosen_program(values, "ffmpeg", "ffprobe")


@dataclass(frozen=True)
class Source:
    """What ffprobe says of a video."""

    width: int
    height: int
    fps: float | None = None
    codec: str = ""
    pix_fmt: str = ""
    duration: float | None = None
    kbps: float | None = None
    audio: bool = False

    @classmethod
    def from_probe(cls, data: dict[str, Any]) -> Source:
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        if video is None:
            raise ValueError("no video stream")
        rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
        fps = float(Fraction(rate)) if rate not in ("0/0", "0/1") else None
        fmt = data.get("format", {})
        number = lambda v: float(v) if v not in (None, "N/A", "") else None  # noqa: E731
        bit_rate = number(fmt.get("bit_rate"))
        return cls(
            width=int(video["width"]),
            height=int(video["height"]),
            fps=fps,
            codec={"hevc": "h265"}.get(video.get("codec_name", ""), video.get("codec_name", "")),
            pix_fmt=video.get("pix_fmt", ""),
            duration=number(fmt.get("duration")),
            kbps=bit_rate / 1000 if bit_rate else None,
            audio=any(s.get("codec_type") == "audio" for s in streams),
        )


@dataclass
class Plan:
    """The output: its format, size, frame rate and length, the command making it, and
    what was changed and why -- or ``command`` None when nothing is."""

    ext: str
    width: int
    height: int
    fps: float | None
    seconds: float | None
    encoder: str = ""
    command: list[str] | None = None
    changes: list[str] = field(default_factory=list)


def codec_for(options: AdvancedVideoOptions, ext: str) -> str:
    """The codec an output in ``ext`` gets."""
    return FITS[ext][0] if options.codec == "auto" else options.codec


def encoder_for(codec: str, have: AbstractSet[str]) -> str:
    """The first of the codec's encoders FFmpeg has, else its first."""
    return next((e for e in ENCODERS[codec] if e in have), ENCODERS[codec][0])


def even(n: float) -> int:
    """A size encoders take: even, at least 2."""
    return max(2, int(round(n / 2)) * 2)


def fit(width: int, height: int, short: int | None, long: int | None) -> tuple[int, int]:
    """The size within the shorter- and longer-side limits, proportions kept, never
    enlarged."""
    scale = 1.0
    if short and min(width, height) > short:
        scale = min(scale, short / min(width, height))
    if long and max(width, height) > long:
        scale = min(scale, long / max(width, height))
    if scale >= 1.0:
        return width, height
    return even(width * scale), even(height * scale)


def plan(  # noqa: C901 -- the FFmpeg command, built option by option
    source: Source,
    ext: str,
    options: AdvancedVideoOptions,
    short: int | None,
    src: str,
    out: str,
    have: AbstractSet[str],
    ffmpeg: str = "ffmpeg",
) -> Plan:
    """What ``source`` (a ``ext`` file) becomes, and the command that makes it."""
    out_ext = ext if options.format == "same" else options.format
    width, height = fit(source.width, source.height, short, options.max_long_side)
    fps = source.fps
    seconds = source.duration
    changes: list[str] = []
    if (width, height) != (source.width, source.height):
        changes.append(f"{source.width}x{source.height} -> {width}x{height}")
    if options.max_fps and source.fps and source.fps > options.max_fps + 0.01:
        fps = options.max_fps
        changes.append(f"{source.fps:g} -> {fps:g} fps")
    if options.max_seconds and (source.duration is None or source.duration > options.max_seconds):
        seconds = options.max_seconds
        changes.append(f"cut to {seconds:g} s")
    if out_ext != ext:
        changes.append(f"{ext} -> {out_ext}")
    codec = codec_for(options, out_ext)
    if options.codec != "auto" and source.codec != codec:
        changes.append(f"{source.codec or '?'} -> {codec}")
    ten = "10" in source.pix_fmt
    if options.ten_bit != ten and (options.ten_bit or options.codec != "auto" or changes):
        changes.append("10-bit" if options.ten_bit else "8-bit")
    if options.max_kbps and (source.kbps is None or source.kbps > options.max_kbps):
        changes.append(f"at most {options.max_kbps} kbit/s")
    if options.audio == "drop" and source.audio:
        changes.append("no sound")
    result = Plan(ext=out_ext, width=width, height=height, fps=fps, seconds=seconds)
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", src]
    meta = [] if options.keep_metadata else ["-map_metadata", "-1"]
    if not changes and not options.always:
        if options.keep_metadata:
            return result  # nothing asked of it: kept as it came
        # Only the metadata to leave out: the streams copied as they are.
        result.changes = ["metadata left out"]
        result.command = [*base, "-map", "0", "-c", "copy", *meta, out]
        return result
    encoder = encoder_for(codec, have)
    filters = []
    if fps != source.fps and fps:
        filters.append(f"fps={fps:g}")
    if (width, height) != (source.width, source.height):
        filters.append(f"scale={width}:{height}:flags={options.scaler}")
    crf = options.crf if options.crf is not None else CRF[encoder]
    video = ["-c:v", encoder, "-pix_fmt", "yuv420p10le" if options.ten_bit else "yuv420p"]
    speed = SPEEDS["x26x" if encoder in ("libx264", "libx265") else encoder][options.speed]
    if encoder in ("libx264", "libx265"):
        video += ["-crf", str(crf), "-preset", str(speed)]
        if options.max_kbps:
            video += ["-maxrate", f"{options.max_kbps}k", "-bufsize", f"{options.max_kbps * 2}k"]
        if encoder == "libx265":
            video += ["-tag:v", "hvc1", "-x265-params", "log-level=error"]
    elif encoder == "libsvtav1":
        video += ["-crf", str(crf), "-preset", str(speed)]
        if options.max_kbps:
            video += ["-svtav1-params", f"mbr={options.max_kbps}"]
    else:  # libvpx-vp9, libaom-av1: constrained quality with a ceiling, else quality alone
        video += [
            "-crf",
            str(crf),
            "-b:v",
            f"{options.max_kbps}k" if options.max_kbps else "0",
            "-cpu-used",
            str(speed),
            "-row-mt",
            "1",
        ]
        if encoder == "libvpx-vp9":
            video += ["-deadline", "good"]
    audio = (
        ["-map", "0:a:0?", "-c:a", AUDIO[out_ext], "-b:a", f"{options.audio_kbps}k"]
        if options.audio == "keep"
        else ["-an"]
    )
    result.encoder = encoder
    result.changes = changes or ["encoded again"]
    result.command = [
        *base,
        "-map",
        "0:v:0",
        *audio,
        *(["-vf", ",".join(filters)] if filters else []),
        *video,
        *(["-t", f"{seconds:g}"] if seconds != source.duration and seconds else []),
        *(["-movflags", "+faststart"] if out_ext == "mp4" else []),
        *meta,
        "-progress",
        "pipe:1",
        "-nostats",
        out,
    ]
    return result
