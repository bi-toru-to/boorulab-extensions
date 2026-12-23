"""Keep only these tags: a tag-file step the Save dialog offers -- by its label, in the
user's language -- and a profile holds, writing only the tags named."""

from __future__ import annotations

from pathlib import Path

import pytest

from boorulab import Query, Workspace, i18n
from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.options import TagFileOptions
from boorulab.tagfiles import OPS, tag_op_rows
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"tag ops": ["keep_only"]}, ext.error
    yield ext
    OPS.discard("keep_only")
    i18n.remove_folder(ext.locales)


def test_it_is_offered_by_its_label(extension):
    row = next(r for r in tag_op_rows() if r["name"] == "keep_only")
    assert row["label"] == "Keep only these tags" and row["schema"]["required"] == ["names"]
    assert i18n.translate(row["label"], "ru") == "Оставить только эти теги"
    options = TagFileOptions(steps=[{"op": "keep_only", "names": ["cat"]}])
    assert [s["op"] for s in options.to_pipeline().steps()][-3:] == ["keep_only", "dedupe", "join"]


def test_only_the_tags_named_are_written(extension, tmp_path):
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    ws = Workspace(root).load_db()
    pipeline = TagFileOptions(steps=[{"op": "keep_only", "names": ["cat", "solo"]}]).to_pipeline()
    lines = dict(pipeline.lines(ws.collect(Query()), ws.vocab).iter_rows())
    assert lines and all(set(line.split(", ")) <= {"cat", "solo", ""} for line in lines.values())
    assert any("cat" in line for line in lines.values())
    # As a tag file shows them, and with a wildcard.
    steps = [{"op": "keep_only", "names": ["Cat", "*olo"]}]
    again = TagFileOptions(steps=steps).to_pipeline()
    assert dict(again.lines(ws.collect(Query()), ws.vocab).iter_rows()) == lines
