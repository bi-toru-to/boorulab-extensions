"""Videos, with FFmpeg: a real clip resized to the save's shorter side, in its own
format; and a missing FFmpeg named before anything is fetched."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from boorulab import i18n
from boorulab.errors import ConfigError
from boorulab.extensions import load_extensions
from boorulab.file_handlers import HANDLERS
from boorulab.images import resize_images
from boorulab.options import ImagePolicy

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"file handlers": ["ffmpeg_video"]}, ext.error
    yield ext
    HANDLERS.discard("ffmpeg_video")
    i18n.remove_folder(ext.locales)


def test_a_missing_ffmpeg_is_named(extension, tmp_path, monkeypatch):
    clip = tmp_path / "a.webm"
    clip.write_bytes(b"abc")
    monkeypatch.setenv("BOORULAB_FFMPEG", str(tmp_path / "no-such-ffmpeg.exe"))
    with pytest.raises(ConfigError) as missing:
        resize_images(
            [clip],
            ImagePolicy(
                output_dir=str(tmp_path / "o"),
                max_short_side=120,
                handlers=[{"handler": "ffmpeg_video"}],
            ),
        )
    assert missing.value.field_path == ("handlers", 0, "ffmpeg")
    assert "BOORULAB_FFMPEG names" in str(missing.value)
    from boorulab.errors import message_of

    with i18n.using("ja"):
        assert message_of(missing.value).startswith("FFmpeg が見つかりません")


def test_a_collection_cannot_choose_the_program_that_runs(extension, tmp_path):
    """A collection may come from anyone: one naming a program is refused before
    anything runs. One saved with the program's own name, as every form wrote, still
    reads."""
    from boorulab.errors import message_of

    handler = HANDLERS.get("ffmpeg_video")
    assert handler.options_for({"ffmpeg": "ffmpeg", "crf": 28}).crf == 28
    with pytest.raises(ConfigError) as chosen:
        handler.options_for({"ffmpeg": str(tmp_path / "anything.bat")}, ("handlers", 0))
    assert chosen.value.field_path == ("handlers", 0, "ffmpeg")
    assert "BOORULAB_FFMPEG" in str(chosen.value)
    with i18n.using("ja"):
        assert "BOORULAB_FFMPEG" in message_of(chosen.value)
        assert message_of(chosen.value) != str(chosen.value)  # translated


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="FFmpeg is not installed",
)
@pytest.mark.parametrize("ext, codec", [("mp4", "libx264"), ("webm", "libvpx-vp9")])
def test_a_video_is_resized(extension, tmp_path, ext, codec):
    src = tmp_path / "src"
    src.mkdir()
    clip = src / f"clip.{ext}"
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
            "testsrc=size=320x240:rate=10",
            "-t",
            "1",
            "-c:v",
            codec,
            *(["-pix_fmt", "yuv420p"] if ext == "mp4" else []),
            str(clip),
        ],
        check=True,
    )
    out = tmp_path / "out"
    row = resize_images(
        [clip],
        ImagePolicy(
            output_dir=str(out),
            max_short_side=120,
            handlers=[{"handler": "ffmpeg_video", "crf": 35}],
        ),
        root=src,
    ).df.to_dicts()[0]
    assert row["status"] == "resized", row["reason"]
    size = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(out / f"clip.{ext}"),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert size == "160,120"
