"""Every extension here (``<name>/``) is whole: a package of
its name that loads on its own, a ``pyproject.toml`` whose entry point names it, a README,
a template of its texts that is current, and each language it ships complete -- so one
added later cannot leave any of it out.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from boorulab.i18n import tools

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = sorted(p.name for p in ROOT.iterdir() if (p / p.name / "__init__.py").is_file())


def test_there_are_extensions_and_each_is_listed():
    listing = (ROOT / "README.md").read_text(encoding="utf-8")
    assert len(SHIPPED) >= 10
    assert all(f"[{name}]({name}/)" in listing for name in SHIPPED), "README.md lists each"


@pytest.mark.parametrize("name", SHIPPED)
def test_an_extension_is_whole(name):
    folder = ROOT / name
    package = folder / name
    project = (folder / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(
        rf'^\[project\.entry-points\."boorulab\.extensions"\]\n{name} = "{name}"$', project, re.M
    )
    assert re.search(rf'^packages = \["{name}"\]$', project, re.M)
    assert (folder / "README.md").is_file() and any((folder / "tests").glob("test_*.py"))
    template = json.loads((package / "locales" / "template.json").read_text(encoding="utf-8"))
    keys = {k: v for k, v in template.items() if not k.startswith("@")}
    assert set(keys) == set(tools.extension_texts(package)), "locale update --extension"
    languages = sorted(p.stem for p in (package / "locales").glob("*.json") if p.stem != "template")
    assert languages == ["ja", "ru", "zh-Hans"]
    for code in languages:
        data = json.loads((package / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        assert tools.check(code, data, keys) == [], f"{name}: {code}"


def test_the_type_check_covers_every_extension():
    import tomllib

    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    checked = set(config["tool"]["mypy"]["files"])
    assert {f"{name}/{name}" for name in SHIPPED} <= checked


@pytest.mark.parametrize("name", SHIPPED)
def test_each_wheel_carries_the_licence_and_links_home(name):
    folder = ROOT / name
    for file in ("LICENSE", "NOTICE"):
        assert (folder / file).read_bytes() == (ROOT / file).read_bytes(), f"{name}/{file}"
    project = (folder / "pyproject.toml").read_text(encoding="utf-8")
    assert 'license-files = ["LICENSE", "NOTICE"]' in project
    readme = (folder / "README.md").read_text(encoding="utf-8")
    # A link out of this repository is an address: nothing outside it is here.
    assert "../../" not in readme
    assert re.search(r'^version = "\d+\.\d+\.\d+"$', project, re.M)
    assert f"`{name}`" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def _section(text: str, heading: str) -> str:
    start = text.index(f"\n{heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start : end if end > 0 else len(text)].strip()


#: The sections every extension's README ends with, kept in one place: the README listing
#: them all holds the help section too, so a reader finds it wherever they land.
SHARED = {
    "## Installing": "## Installing\n\nSee [the extensions' README](../README.md#installing-one).",
    "## Problems and questions": _section(
        (ROOT / "README.md").read_text(encoding="utf-8"), "## Problems and questions"
    ).split("\nReport security problems", 1)[0],
}
LANGUAGES = "English, Japanese, Simplified Chinese and Russian"


@pytest.mark.parametrize("name", SHIPPED)
def test_each_readme_ends_with_the_shared_sections(name):
    readme = (ROOT / name / "README.md").read_text(encoding="utf-8")
    for heading, text in SHARED.items():
        # An extension may add what it alone needs after the shared words.
        assert _section(readme, heading).startswith(text), f"{name}: {heading} differs"
    assert _section(readme, "## Languages").startswith(f"## Languages\n\n{LANGUAGES}")
    # Help is the last section; only the line naming what it was checked against follows.
    body = re.sub(r"\n+Checked against BooruLab [^\n]+\s*$", "", readme.rstrip())
    assert body.endswith(SHARED["## Problems and questions"]), "help comes last"


@pytest.mark.parametrize("name", SHIPPED)
def test_an_extension_says_of_itself_what_its_package_says(name):
    """The app shows, and compares with the latest release, the version the code says
    (``__version__``, which its manifest carries); a release is tagged by the one in
    ``pyproject.toml`` (release.yml). They are one number. And it says it is published
    where its package says, under a tag a check for a newer version reads as its own."""
    import tomllib

    from boorulab.extension_updates import read_tag, repository_of

    text = (ROOT / name / "pyproject.toml").read_text(encoding="utf-8")
    project = tomllib.loads(text)["project"]
    code = (ROOT / name / name / "__init__.py").read_text(encoding="utf-8")
    said = re.search(r'^__version__ = "([^"]+)"$', code, re.M)
    assert said and said[1] == project["version"], "__version__ and pyproject.toml's version"
    assert '    "version": __version__,\n' in code
    where = re.search(r'^    "repository": "([^"]+)",$', code, re.M)
    assert where and where[1] == project["urls"]["Repository"]
    assert repository_of(where[1]) is not None
    assert read_tag(f"{name}-v{said[1]}") == (name, said[1])


def test_the_repository_says_how_to_report_and_checks_itself():
    assert "Report a vulnerability" in (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for step in ("secret_scan.py --history", "pip-audit", "windows-latest", "macos-latest"):
        assert step in ci
    assert "github-actions" in (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")


def test_ci_keeps_boorulab_beside_this_repository():
    """Checked out inside it, BooruLab's own source is one more extension to the tests here,
    and to mypy its folder is the package ``boorulab``, without what the package holds."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    places = re.findall(r"^ +path: (\S+)$", ci, re.M)
    assert len(places) == ci.count("uses: actions/checkout@"), "each checkout says where"
    assert set(places) == {"boorulab-extensions", "boorulab"}
    assert "working-directory: boorulab-extensions\n" in ci


def test_a_release_installs_boorulab_before_the_extension():
    """Every extension depends on ``boorulab``, which is on no package index: without it
    installed first, pip looks for it there and the release stops."""
    release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    places = re.findall(r"^ +path: (boorulab\S*)$", release, re.M)
    assert places == ["boorulab-extensions", "boorulab", "boorulab-extensions/dist/"]
    assert "working-directory: boorulab-extensions\n" in release
    own = release.index('pip install "../boorulab[images]"')
    assert own < release.index("pip install dist/*.whl")
