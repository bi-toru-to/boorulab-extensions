"""Checksum file: a save step writing a checksum of every saved file, as sha256sum does,
offered in the Save dialog with its settings and said in the plan."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from boorulab import Query, i18n
from boorulab.db import build_database
from boorulab.extensions import load_extensions
from boorulab.options import Profile
from boorulab.options.profile import Batch
from boorulab.runner import STAGES
from tests import fixtures

HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded and ext.contributed == {"stages": ["checksums"]}, ext.error
    yield ext
    STAGES.discard("checksums")
    i18n.remove_folder(ext.locales)


@pytest.fixture()
def svc(extension, tmp_path):
    from boorulab.service import Service

    root = tmp_path / "db"
    fixtures.write_all(root / "samples")
    build_database(root)
    service = Service({"main": root}, config_dir=tmp_path / "config", extensions=[extension])
    yield service
    service.close()


def test_the_step_writes_the_checksums(svc, tmp_path):
    out = tmp_path / "saved"
    (out / "sub").mkdir(parents=True)
    (out / "sub" / "a.png").write_bytes(b"one")
    (out / "b.webm").write_bytes(b"two")
    profile = Profile(
        name="sums",
        output_dir=str(out),
        query=Query(require="cat"),
        batches={"all": Batch(dest=".")},
        stages=("checksums",),
        stage_options={"checksums": {"algorithm": "md5"}},
    )
    report = svc.workspace("main").run(profile)
    assert report["all"]["checksums"] == {"files": 2}
    lines = (out / "checksums.txt").read_text(encoding="utf-8").splitlines()
    assert lines == [
        f"{hashlib.md5(b'two').hexdigest()}  b.webm",
        f"{hashlib.md5(b'one').hexdigest()}  sub/a.png",
    ]


def test_the_plan_says_it_in_the_language_asked(svc, tmp_path):
    base = {
        "query": {"require": "cat"},
        "dest": str(tmp_path / "out"),
        "stages": {"checksums": {"algorithm": "md5"}},
    }
    with i18n.using("ja"):
        steps = {s["name"]: s for s in svc.call("save_plan", base)["stages"]}
    assert steps["checksums"]["label"] == "チェックサムファイル"
    assert steps["checksums"]["summary"] == "保存した各ファイルの md5 を checksums.txt に"
