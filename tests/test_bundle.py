"""Check the built files that the package ships."""

import json
import re
from pathlib import Path

import pytest

PACKAGE = Path(__file__).parents[1] / "cast_svelte"
BUNDLE = PACKAGE / "static/cast_svelte"


def test_no_file_imports_the_main_script():
    """Django adds a hash to the main script's name in pages only, so an import would run it a second time."""
    entry = json.loads((BUNDLE / "manifest.json").read_text())["js/main.ts"]

    assert (BUNDLE / entry["file"]).exists()
    assert [path.name for path in BUNDLE.glob("*.js") if entry["file"] in path.read_text()] == []


def test_main_script_has_no_static_imports():
    """Django-vite would preload them under their hashed names, which the script does not ask for."""
    entry = json.loads((BUNDLE / "manifest.json").read_text())["js/main.ts"]

    assert "imports" not in entry


def test_only_the_main_script_loads_others_on_demand():
    """See the comment in main.ts: an `import()` elsewhere would run the main script a second time."""
    scripts = {path.name: path.read_text() for path in (PACKAGE / "static/src/js").iterdir()}
    users = {name for name, text in scripts.items() if re.search(r"(?<!typeof )\bimport\(", text)}
    assert users == {"main.ts"}


def test_package_contains_no_tests_and_caches():
    """The build puts every file below the package into the wheel, also those Git ignores."""
    unwanted = [path for path in PACKAGE.rglob("*") if path.name == "node_modules" or ".test." in path.name]
    assert unwanted == []


@pytest.mark.parametrize(
    ("selector", "declaration"),
    [
        (".sv-pages ol", "flex-wrap:wrap"),
        (".sv-intro--mobile", "grid-template-columns:minmax(0,1fr)"),
        (".sv-header", "overflow-wrap:anywhere"),
        (".sv-byline", "overflow-wrap:anywhere"),
        (".sv-active", "overflow-wrap:anywhere"),
        (".sv-options", "overflow-wrap:anywhere"),
        (".sv-suggestions", "overflow-wrap:anywhere"),
        (".sv-turn__head", "overflow-wrap:anywhere"),
        (".episode-contributors__list", "overflow-wrap:anywhere"),
        (".comment-item h3", "overflow-wrap:anywhere"),
        (".sv-intro--mobile h1", "overflow-wrap:anywhere"),
        (".sv-page h1", "overflow-wrap:anywhere"),
        (".sv-lightbox figcaption", "overflow-wrap:anywhere"),
        (".sv-lightbox figure", "grid-template-columns:minmax(0,1fr)"),
    ],
)
def test_long_rows_and_names_do_not_widen_the_page(selector, declaration):
    """Without them, 18 pages of posts or one long word ran past the edge of a phone."""
    assert_styled(selector, declaration)


@pytest.mark.parametrize(
    ("selector", "declaration"),
    [
        # The button for the previous picture covered the start of a caption.
        (".sv-lightbox figcaption", "padding-inline:3.75rem"),
        # The name of another blog lost its last letter to the next line.
        (".sv-header__links a", "hyphens:auto"),
        # Nothing showed that a slow page was on its way during playback.
        (".sv-main[aria-busy=true]", "opacity:.5"),
        # Also with reduced motion only a slow page is dimmed, or each tap would flicker.
        (".sv-main[aria-busy=true]", "transition:opacity 0s .4s!important"),
    ],
)
def test_text_and_waiting_are_seen_on_phones(selector, declaration):
    assert_styled(selector, declaration)


def assert_styled(selector: str, declaration: str) -> None:
    css = (BUNDLE / json.loads((BUNDLE / "manifest.json").read_text())["js/main.ts"]["css"][0]).read_text()
    rules = re.findall(r"([^{}]+){([^{}]*)}", css)
    assert any(selector in names.split(",") and declaration in body.split(";") for names, body in rules)
