"""Similar pictures: the hash keeps a picture resized, converted or re-compressed close
and a different one far; the job hashes what the saves put in their folders, each with
its post, again only what changed; the search finds what looks like a post or a file,
with every other term; what is missing is said before it runs; and its words in every
language it ships.

Runs with BooruLab's suite (its fixtures are borrowed from there).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import polars as pl
import pytest

from boorulab import Workspace, i18n, syntax
from boorulab.db import build_database
from boorulab.errors import ConfigError, message_of
from boorulab.extensions import load_extensions
from boorulab.operations import OPERATIONS
from boorulab.options import query_model
from boorulab.registry import POST, REGISTRY
from tests import fixtures

pyvips = pytest.importorskip("pyvips")

HERE = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {
        "filters": ["similar_to", "similar_within"],
        "operations": [
            "similar_hash_file",
            "similar_hash_post",
            "similar_index",
            "similar_status",
        ],
    }
    assert ext.web is not None
    yield ext
    for name in ("similar_to", "similar_within"):
        REGISTRY.discard(name, POST)
    for name in ("similar_index", "similar_hash_file", "similar_hash_post", "similar_status"):
        OPERATIONS.discard(name)
    i18n.remove_folder(ext.locales)


def Query(**values):  # noqa: N802 -- the query class, with the filters the extension added
    return query_model(POST)(**values)


@pytest.fixture(scope="module")
def index(extension):
    return sys.modules["boorulab_extension_similar_images.index"]


def picture(k: int) -> pyvips.Image:
    """A picture of stripes and waves, a different one for each ``k``."""
    waves = pyvips.Image.sines(320, 240, hfreq=k, vfreq=k + 1)
    blobs = (
        pyvips.Image.sines(320, 240, hfreq=1, vfreq=k % 3 + 1)
        .rot90()
        .resize(240 / 320, vscale=320 / 240)
    )
    grey = ((waves + blobs * 0.7) * 70 + 128).cast("uchar")
    return grey.bandjoin([grey.flipver(), (grey * 0.5 + 60).cast("uchar")])


def bits(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def test_a_picture_resized_or_saved_again_stays_close_and_another_is_far(index, tmp_path):
    original = tmp_path / "a.png"
    picture(3).write_to_file(str(original))
    variants = {
        "small.jpg": picture(3).resize(0.4),
        "q40.jpg": picture(3),
        "lossy.webp": picture(3).resize(0.75),
        "brighter.png": (picture(3) * 1.08).cast("uchar"),
    }
    for name, image in variants.items():
        options = (
            {"Q": 40}
            if name.endswith(".jpg")
            else {"lossless": False, "Q": 50}
            if name.endswith(".webp")
            else {}
        )
        image.write_to_file(str(tmp_path / name), **options)
    base = index.dhash(original)
    for name in variants:
        assert bits(base, index.dhash(tmp_path / name)) <= 8, name
    for k in (2, 5, 7):
        picture(k).write_to_file(str(tmp_path / f"other{k}.png"))
        assert bits(base, index.dhash(tmp_path / f"other{k}.png")) >= 16
    # Transparency and 16 bits a channel are read too.
    picture(3).bandjoin(255).write_to_file(str(tmp_path / "alpha.png"))
    (picture(3).cast("ushort") * 257).copy(interpretation="rgb16").write_to_file(
        str(tmp_path / "deep.png")
    )
    assert bits(base, index.dhash(tmp_path / "alpha.png")) <= 2
    assert bits(base, index.dhash(tmp_path / "deep.png")) <= 2


@pytest.fixture()
def saved(extension, tmp_path):
    """A database with two folders saved into: posts 1-3 in one (an original matched by
    its md5, the rest by name, resized), 4 in another; 1 and 2 the same picture."""
    root = tmp_path / "ws"
    fixtures.write_all(root / "samples")
    build_database(root)
    ws = Workspace(root).load_db()
    first, second = root / "downloads" / "one", tmp_path / "elsewhere"
    first.mkdir(parents=True)
    second.mkdir()
    picture(3).write_to_file(str(first / "1.png"))
    picture(3).resize(0.5).write_to_file(str(first / "cat_2.jpg"), Q=60)
    picture(5).write_to_file(str(first / "3.webp"))
    picture(7).write_to_file(str(second / "4.png"))
    (first / "5.mp4").write_bytes(b"not a picture")  # passed over
    (first / "stray.png").write_bytes(b"no post")
    ws.history("refs").record(
        pl.DataFrame({"id": [1, 2, 3, 5], "status": ["ok"] * 4}), run="downloads/one"
    )
    ws.history("other").record(pl.DataFrame({"id": [4], "status": ["ok"]}), run=str(second))
    return ws


def test_the_job_hashes_what_the_saves_put_in_their_folders(saved, index):
    done = index.build(saved)
    assert (done["folders"], done["pictures"], done["posts"], done["hashed"], done["kept"]) == (
        2,
        4,
        4,
        4,
        0,
    )
    assert done["unmatched"] == 1  # stray.png
    again = index.build(saved)
    assert (again["hashed"], again["kept"]) == (0, 4)
    time.sleep(0.05)
    picture(2).write_to_file(str(Path(saved.paths.root) / "downloads" / "one" / "3.webp"))
    assert index.build(saved)["hashed"] == 1


def test_a_search_finds_what_looks_like_a_post_or_a_file(saved, index, tmp_path):
    index.build(saved)
    ids = lambda q: sorted(saved.collect(q).ids())  # noqa: E731
    assert ids(Query(similar_to="1")) == [1, 2]
    assert ids(Query(similar_to="1", similar_within=0)) == [1]
    assert ids(Query(similar_to="1", skip_ids=[2])) == [1]  # with any other term
    hashed = (
        f"hash:{index.to_hex(index.dhash(Path(saved.paths.root) / 'downloads' / 'one' / '3.webp'))}"
    )
    assert ids(Query(similar_to=hashed)) == [3]
    parsed = syntax.parse("similar_to:1 similar_within:3")
    assert not parsed.problems and parsed.query == {"similar_to": "1", "similar_within": 3}
    # Hashed again after a change, the answer follows: no cached answer is reused.
    picture(3).write_to_file(str(Path(saved.paths.root) / "downloads" / "one" / "3.webp"))
    index.build(saved)
    assert ids(Query(similar_to="1")) == [1, 2, 3]


def test_what_is_missing_is_said_before_it_runs(saved, index):
    from boorulab.engine import context, validate

    with pytest.raises(ConfigError, match="no saved pictures are hashed") as none:
        validate(Query(similar_to="1"), context(saved))
    with i18n.using("ja"):
        assert message_of(none.value) != str(none.value)
    index.build(saved)
    with pytest.raises(ConfigError, match="post 7 has no saved picture") as unsaved:
        validate(Query(similar_to="7"), context(saved))
    assert unsaved.value.field_path == ("similar_to",)
    with pytest.raises(ConfigError, match="16 hex digits"):
        validate(Query(similar_to="cat"), context(saved))


@pytest.fixture()
def two_sites(extension, index, tmp_path):
    """Two databases, each numbering its own posts, with saved and hashed pictures.
    Post 1 is one picture on "one" and another on "two"; "two"'s post 3 looks like
    "one"'s post 1."""
    out = {}
    for name, saved_pictures in {"one": {1: 3, 2: 5}, "two": {1: 7, 3: 3}}.items():
        root = tmp_path / name
        fixtures.write_overlap_exports(root / "samples", name)
        build_database(root, site="e621")
        ws = Workspace(root).load_db()
        folder = root / "downloads" / "kept"
        folder.mkdir(parents=True)
        for post, k in saved_pictures.items():
            picture(k).resize(0.5 if name == "two" else 1).write_to_file(
                str(folder / f"{post}.png")
            )
        ws.history("refs").record(
            pl.DataFrame({"id": list(saved_pictures), "status": ["ok"] * len(saved_pictures)}),
            run="downloads/kept",
        )
        index.build(ws)
        out[name] = ws
    return out


def test_across_sites_a_post_id_names_the_home_sites_post(two_sites, index):
    """Searched over several databases, ``similar_to:1`` is what looks like the home
    database's post 1 on every one of them. Each site read the id as its own post: the
    second showed what looks like its own post 1, another picture."""
    from boorulab.catalog import Catalog

    cat = Catalog(two_sites)
    query = Query(similar_to="1")
    its_hash = index.to_hex(
        index.dhash(Path(two_sites["one"].paths.root) / "downloads" / "kept" / "1.png")
    )
    assert cat.translate(query, "one").query.similar_to == "1"
    elsewhere = cat.translate(query, "two").query
    assert elsewhere.similar_to == f"hash:{its_hash}"
    assert sorted(two_sites["two"].collect(elsewhere).ids()) == [3]
    assert sorted(cat.assign(query).rows.select("db", "id").iter_rows()) == [("one", 1), ("two", 3)]
    assert [(c.db, c.count) for c in cat.counts(query)] == [("one", 1), ("two", 1)]
    # A hash is no site's own: asked of every database as it is.
    hashed = Query(similar_to=f"hash:{its_hash}")
    assert cat.translate(hashed, "two").query.similar_to == f"hash:{its_hash}"
    # The home database's trouble is said, not another picture searched for.
    with pytest.raises(ConfigError, match="post 2 has no saved picture"):
        Catalog({"two": two_sites["two"], "one": two_sites["one"]}).translate(
            Query(similar_to="2"), "one"
        )


def test_a_posts_hash_is_an_operation(two_sites, tmp_path):
    """What the right-click entry asks for a row of a several-site search: the hash of
    that database's own post, since the id alone would name the home database's."""
    from boorulab.service import Service, ServiceError

    svc = Service(
        {name: ws.paths.root for name, ws in two_sites.items()}, config_dir=tmp_path / "config"
    )
    try:
        one = svc.call("similar_hash_post", {"db": "one", "id": 1})["value"]
        two = svc.call("similar_hash_post", {"db": "two", "id": 1})["value"]
        assert one.startswith("hash:") and len(one) == 21 and one != two
        with pytest.raises(ServiceError, match="post 4 has no saved picture"):
            svc.call("similar_hash_post", {"db": "two", "id": 4})
    finally:
        svc.close()


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
def test_the_right_click_entry():
    done = subprocess.run(
        [NODE, "--test", str(HERE / "tests" / "entry.test.mjs")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=HERE,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_the_operations(saved, index, tmp_path):
    from boorulab.service import Service, ServiceError

    svc = Service({"main": saved.paths.root}, config_dir=tmp_path / "config")
    try:
        assert svc.call("similar_status", {}) == {"pictures": 0, "posts": 0}
        job = svc.call("similar_index", {})
        for _ in range(200):
            job = svc.call("job", {"id": job["id"]})
            if job["state"] not in ("queued", "running"):
                break
            time.sleep(0.05)
        assert job["state"] == "done" and job["result"]["pictures"] == 4, job.get("error")
        assert svc.call("similar_status", {}) == {"pictures": 4, "posts": 4}
        found = svc.call(
            "similar_hash_file",
            {"path": str(Path(saved.paths.root) / "downloads" / "one" / "1.png")},
        )
        assert found["value"].startswith("hash:") and len(found["value"]) == 21
        with pytest.raises(ServiceError, match="no file"):
            svc.call("similar_hash_file", {"path": str(tmp_path / "gone.png")})
        not_a_picture = tmp_path / "notes.png"
        not_a_picture.write_bytes(b"text")
        with pytest.raises(ServiceError, match="could not be read"):
            svc.call("similar_hash_file", {"path": str(not_a_picture)})
    finally:
        svc.close()
