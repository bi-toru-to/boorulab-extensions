"""Smallest of several formats: each image written in every format named, the smallest
kept, at the save's size; done again, nothing is made twice."""

from __future__ import annotations

from pathlib import Path

import pytest

from boorulab import i18n
from boorulab.extensions import load_extensions
from boorulab.file_handlers import HANDLERS
from boorulab.images import resize_images
from boorulab.options import ImagePolicy

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"file handlers": ["smallest_format"]}, ext.error
    yield ext
    HANDLERS.discard("smallest_format")
    i18n.remove_folder(ext.locales)


def test_the_smallest_of_several_formats_is_kept(extension, tmp_path):
    pyvips = pytest.importorskip("pyvips")
    src = tmp_path / "src"
    src.mkdir()
    # Noise compresses badly and a flat colour well, so they may end in different formats.
    pyvips.Image.gaussnoise(96, 64).cast("uchar").write_to_file(str(src / "noise.png"))
    (pyvips.Image.black(96, 64) + 200).cast("uchar").write_to_file(str(src / "flat.png"))
    out = tmp_path / "out"
    policy = ImagePolicy(
        output_dir=str(out),
        max_short_side=32,
        handlers=[{"handler": "smallest_format", "formats": ["png", "webp"]}],
    )
    report = resize_images(src, policy).df
    assert set(report["status"]) == {"resized"}, report["reason"].to_list()
    for row in report.to_dicts():
        made = Path(row["output"])
        assert made.suffix in (".png", ".webp") and (row["out_width"], row["out_height"]) == (
            48,
            32,
        )
        sizes = dict(
            part.split(" ", 1) for part in row["reason"].removeprefix("smallest of ").split(", ")
        )
        smallest = min(sizes, key=lambda fmt: int(sizes[fmt].removesuffix(" B").replace(",", "")))
        assert made.suffix == f".{smallest}"
    assert set(resize_images(src, policy).df["status"]) == {"skipped"}
