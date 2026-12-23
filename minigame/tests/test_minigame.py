"""Games while you wait: the extension loads with its web part, its games' rules pass
their own tests and the games are played through with no browser (in Node, where there
is one), and it speaks every language it ships.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from boorulab import i18n
from boorulab.extensions import load_extensions
from boorulab.i18n import tools

HERE = Path(__file__).resolve().parents[1]
PACKAGE = HERE / "minigame"
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def extension():
    (ext,) = load_extensions(directory=HERE, entry_points=False)
    assert ext.loaded, ext.error
    assert ext.contributed == {} and ext.web == (PACKAGE / "web").resolve()
    yield ext
    i18n.remove_folder(ext.locales)


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
def test_the_games_rules_and_the_games_played_through():
    done = subprocess.run(
        [
            NODE,
            "--test",
            str(HERE / "tests" / "logic.test.mjs"),
            str(HERE / "tests" / "games.test.mjs"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=HERE,
    )
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]


def test_its_web_part_holds_the_games_and_the_switch():
    index = (PACKAGE / "web" / "index.js").read_text(encoding="utf-8")
    for part in ("app.openPoint(VIEW", "app.registerView(", "app.registerSetting(", 'type: "bool"'):
        assert part in index, part
    games = (PACKAGE / "web" / "games.js").read_text(encoding="utf-8")
    assert 'kind: "long"' in games and 'kind: "short"' in games


def test_it_speaks_every_language_it_ships(extension):
    template = json.loads((PACKAGE / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    for path in sorted((PACKAGE / "locales").glob("*.json")):
        if path.stem != "template":
            data = json.loads(path.read_text(encoding="utf-8"))
            assert tools.check(path.stem, data, keys) == [], path.name
    assert i18n.translate("Progress Runner", "ja") == "プログレス・ランナー"
