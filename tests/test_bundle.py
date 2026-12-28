"""Check the built files that the package ships."""

import json
from pathlib import Path

BUNDLE = Path(__file__).parents[1] / "cast_svelte/static/cast_svelte"


def test_no_file_imports_the_main_script():
    """Django adds a hash to the main script's name in pages only, so an import would run it a second time."""
    entry = json.loads((BUNDLE / "manifest.json").read_text())["js/main.ts"]

    assert (BUNDLE / entry["file"]).exists()
    assert [path.name for path in BUNDLE.glob("*.js") if entry["file"] in path.read_text()] == []


def test_main_script_has_no_static_imports():
    """Django-vite would preload them under their hashed names, which the script does not ask for."""
    entry = json.loads((BUNDLE / "manifest.json").read_text())["js/main.ts"]

    assert "imports" not in entry
