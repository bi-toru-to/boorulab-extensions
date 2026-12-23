"""Videos, with FFmpeg (advanced): what a video needs and the command for it, from what
ffprobe says (no FFmpeg needed); what cannot work named before anything is fetched, in
the user's language; and real clips converted, resampled, cut and encoded, the save
saying how far along each is.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from boorulab import i18n
from boorulab.errors import ConfigError, message_of
from boorulab.events import CollectingReporter, Progress
from boorulab.extensions import load_extensions
from boorulab.file_handlers import HANDLERS
from boorulab.images import resize_images
from boorulab.options import ImagePolicy

HERE = Path(__file__).resolve().parents[1]
FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not FFMPEG, reason="FFmpeg is not installed")


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"file handlers": ["ffmpeg_video_advanced"]}, ext.error
    yield ext
    HANDLERS.discard("ffmpeg_video_advanced")
    i18n.remove_folder(ext.locales)


@pytest.fixture(scope="module")
def plan(extension):
    return sys.modules["boorulab_extension_video_advanced.plan"]


def source(plan, **over):
    values = dict(
        width=1920,
        height=1080,
        fps=60.0,
        codec="h264",
        pix_fmt="yuv420p",
        duration=20.0,
        kbps=4000.0,
        audio=True,
    )
    return plan.Source(**{**values, **over})


def made(
    plan,
    src,
    ext="mp4",
    short=None,
    have=("libx264", "libx265", "libvpx-vp9", "libsvtav1"),
    **options,
):
    return plan.plan(src, ext, plan.AdvancedVideoOptions(**options), short, "in", "out", set(have))


def test_a_video_nothing_asks_a_change_of_is_kept(plan):
    assert made(plan, source(plan)).command is None
    assert (
        made(plan, source(plan), short=1080, max_fps=60, max_seconds=30, max_long_side=1920).command
        is None
    )
    # Only its metadata to leave out: copied, not encoded.
    copy = made(plan, source(plan), keep_metadata=False).command
    assert copy[copy.index("-c") + 1] == "copy" and "-map_metadata" in copy


def test_what_is_asked_is_what_the_command_does(plan):
    result = made(
        plan,
        source(plan),
        short=720,
        max_long_side=1000,
        max_fps=30,
        max_seconds=5,
        format="webm",
        codec="av1",
        max_kbps=1500,
        scaler="bicubic",
        speed="fast",
    )
    command = " ".join(result.command)
    assert (result.ext, result.width, result.height, result.fps) == ("webm", 1000, 562, 30)
    assert "-vf fps=30,scale=1000:562:flags=bicubic" in command
    assert "-c:v libsvtav1" in command and "-preset 8" in command and "mbr=1500" in command
    assert "-c:a libopus" in command and "-t 5" in command and command.endswith("out")
    assert result.changes == [
        "1920x1080 -> 1000x562",
        "60 -> 30 fps",
        "cut to 5 s",
        "mp4 -> webm",
        "h264 -> av1",
        "at most 1500 kbit/s",
    ]


def test_each_encoder_gets_its_own_words(plan):
    h265 = made(plan, source(plan), codec="h265", ten_bit=True, crf=24, speed="slowest").command
    assert ["-crf", "24", "-preset", "veryslow"] == h265[
        h265.index("-crf") : h265.index("-crf") + 4
    ]
    assert "yuv420p10le" in h265 and "hvc1" in h265 and "+faststart" in h265
    vp9 = made(plan, source(plan), ext="webm", always=True, max_kbps=900).command
    assert vp9[vp9.index("-c:v") + 1] == "libvpx-vp9" and "900k" in vp9 and "-row-mt" in vp9
    # The AV1 encoder FFmpeg has: libaom when it lacks SVT-AV1.
    aom = made(plan, source(plan), codec="av1", have=("libaom-av1",)).command
    assert aom[aom.index("-c:v") + 1] == "libaom-av1" and aom[aom.index("-crf") + 1] == "32"
    sound = made(plan, source(plan), audio="drop").command
    assert "-an" in sound and made(plan, source(plan, audio=False), audio="drop").command is None
    # A frame rate already low enough is kept, and a size never enlarged.
    slow = made(
        plan, source(plan, fps=24.0, width=640, height=360), max_fps=30, short=720, always=True
    )
    assert "-vf" not in slow.command and (slow.width, slow.height, slow.fps) == (640, 360, 24.0)


def test_sizes_stay_even_and_in_proportion(plan):
    assert plan.fit(1921, 1081, 720, None) == (1280, 720)
    assert plan.fit(1080, 1920, None, 1280) == (720, 1280)
    assert plan.fit(333, 333, 100, None) == (100, 100)
    assert plan.fit(640, 360, 720, 1000) == (640, 360)


def test_what_ffprobe_says_is_read(plan):
    data = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "width": 1280,
                "height": 720,
                "avg_frame_rate": "30000/1001",
                "pix_fmt": "yuv420p10le",
            },
            {"codec_type": "audio", "codec_name": "aac"},
        ],
        "format": {"duration": "12.5", "bit_rate": "2500000"},
    }
    got = plan.Source.from_probe(data)
    assert (got.codec, got.width, round(got.fps, 2), got.duration, got.kbps, got.audio) == (
        "h265",
        1280,
        29.97,
        12.5,
        2500.0,
        True,
    )
    with pytest.raises(ValueError, match="no video"):
        plan.Source.from_probe({"streams": [{"codec_type": "audio"}]})


def check(extension, **options):
    from boorulab.file_handlers import HANDLERS

    handler = HANDLERS.get("ffmpeg_video_advanced")
    handler.check(handler.options_for(options), ImagePolicy())


def test_a_collection_cannot_choose_the_programs_that_run(extension, tmp_path):
    from boorulab.file_handlers import HANDLERS

    # Saved with the programs' own names, as every form wrote: still read.
    HANDLERS.get("ffmpeg_video_advanced").options_for(
        {"ffmpeg": "ffmpeg", "ffprobe": "ffprobe.exe"}
    )
    for setting in ("ffmpeg", "ffprobe"):
        with pytest.raises(ConfigError) as chosen:
            check(extension, **{setting: str(tmp_path / "anything.exe")})
        assert chosen.value.field_path == (setting,)
        assert f"BOORULAB_{setting.upper()}" in str(chosen.value)


def test_what_cannot_work_is_said_before_anything_runs(extension, tmp_path, monkeypatch):
    with monkeypatch.context() as patched:
        patched.setenv("BOORULAB_FFMPEG", sys.executable)  # some program, found
        patched.setenv("BOORULAB_FFPROBE", str(tmp_path / "no-such-ffprobe"))
        with pytest.raises(ConfigError) as missing:
            check(extension)
    assert missing.value.field_path == ("ffprobe",)
    with i18n.using("ja"):
        assert "FFprobe" in message_of(missing.value) and "見つかりません" in message_of(
            missing.value
        )
    if not FFMPEG:
        return
    with pytest.raises(ConfigError) as wrong:
        check(extension, format="webm", codec="h265")
    assert wrong.value.field_path == ("codec",) and "mp4" in str(wrong.value)
    with pytest.raises(ConfigError) as same:
        check(extension, codec="vp9")  # each in the format it came in: an mp4 cannot hold VP9
    assert same.value.field_path == ("codec",)
    with pytest.raises(ConfigError) as ten:
        check(extension, ten_bit=True)
    assert ten.value.field_path == ("ten_bit",)
    check(extension, codec="av1")  # AV1 fits either
    check(extension, format="mp4", codec="h265", ten_bit=True)


def clip(folder: Path, name: str, size="320x240", rate=60, seconds=2) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    codec = (
        ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac"]
        if name.endswith(".mp4")
        else ["-c:v", "libvpx-vp9", "-deadline", "realtime", "-c:a", "libopus"]
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size={size}:rate={rate}",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            str(seconds),
            *codec,
            "-shortest",
            str(path),
        ],
        check=True,
    )
    return path


def probe(path: Path) -> dict:
    said = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate,pix_fmt:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(said.stdout)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    return {
        "codec": video["codec_name"],
        "size": (video["width"], video["height"]),
        "fps": video["avg_frame_rate"],
        "pix_fmt": video["pix_fmt"],
        "audio": [s["codec_name"] for s in data["streams"] if s["codec_type"] == "audio"],
        "duration": float(data["format"]["duration"]),
    }


@needs_ffmpeg
def test_a_video_is_converted_resampled_and_cut(extension, tmp_path):
    src = tmp_path / "src"
    clip(src, "clip.mp4", seconds=3)
    out = tmp_path / "out"
    reporter = CollectingReporter()
    policy = ImagePolicy(
        output_dir=str(out),
        max_short_side=120,
        handlers=[
            {
                "handler": "ffmpeg_video_advanced",
                "format": "webm",
                "max_fps": 30,
                "max_seconds": 1.5,
                "speed": "fastest",
                "audio_kbps": 64,
            }
        ],
    )
    row = resize_images(src, policy, reporter=reporter).df.to_dicts()[0]
    assert row["status"] == "resized" and row["output"].endswith("clip.webm"), row["reason"]
    assert "60 -> 30 fps" in row["reason"] and "mp4 -> webm" in row["reason"]
    got = probe(out / "clip.webm")
    assert got["codec"] == "vp9" and got["size"] == (160, 120) and got["fps"] == "30/1"
    assert got["audio"] == ["opus"] and 1.3 < got["duration"] < 1.7
    said = [e.detail for e in reporter.of_type(Progress) if e.detail]
    assert said and all(d.startswith("clip.mp4: ") for d in said)
    # Asked again, the output made before is kept.
    assert resize_images(src, policy).df["status"].to_list() == ["skipped"]


@needs_ffmpeg
def test_codecs_and_what_is_kept(extension, tmp_path):
    src = tmp_path / "src"
    clip(src, "a.mp4", seconds=1)
    out = tmp_path / "out"
    handler = {
        "handler": "ffmpeg_video_advanced",
        "format": "mp4",
        "codec": "h265",
        "ten_bit": True,
        "audio": "drop",
        "speed": "fastest",
        "keep_metadata": False,
    }
    resize_images(src, ImagePolicy(output_dir=str(out), handlers=[handler]))
    got = probe(out / "a.mp4")
    assert (got["codec"], got["pix_fmt"], got["audio"], got["size"]) == (
        "hevc",
        "yuv420p10le",
        [],
        (320, 240),
    )
    # Nothing asked of it: kept as it came.
    kept = resize_images(
        src,
        ImagePolicy(
            output_dir=str(tmp_path / "kept"), handlers=[{"handler": "ffmpeg_video_advanced"}]
        ),
    ).df.to_dicts()[0]
    assert kept["status"] == "copied"
    assert (tmp_path / "kept" / "a.mp4").read_bytes() == (src / "a.mp4").read_bytes()


@needs_ffmpeg
def test_the_save_dialog_says_what_is_wrong_in_the_users_language(extension, tmp_path):
    from boorulab.db import build_database
    from boorulab.service import Service, ServiceError
    from tests import fixtures

    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    svc = Service({"main": root}, config_dir=tmp_path / "config")
    try:
        with i18n.using("ja"), pytest.raises(ServiceError) as wrong:
            svc.call(
                "save_plan",
                {
                    "query": {},
                    "dest": str(tmp_path / "out"),
                    "images": {
                        "max_short_side": 720,
                        "output_dir": str(tmp_path / "resized"),
                        "handlers": [{"handler": "ffmpeg_video_advanced", "codec": "h265"}],
                    },
                },
            )
    finally:
        svc.close()
    payload = wrong.value.payload
    assert payload["field_path"][-1] == "codec"
    assert (
        payload["message"].startswith("ステップ 'resize'：H.265 は") and "mp4" in payload["message"]
    )
