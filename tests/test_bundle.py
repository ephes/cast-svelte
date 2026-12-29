"""Check the built files that the package ships."""

import json
import re
from pathlib import Path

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
