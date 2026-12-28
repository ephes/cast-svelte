"""The catalog is complete, and every text of the scripts is in it."""

import re
from pathlib import Path

from django.utils import translation

import cast_svelte
from cast_svelte.texts import CONTEXT, TEXTS, translated_texts

PACKAGE = Path(cast_svelte.__file__).parent


def test_every_message_is_translated_and_keeps_its_placeholders():
    catalog = (PACKAGE / "locale/de/LC_MESSAGES/django.po").read_text()
    entries = [block for block in catalog.split("\n\n")[1:] if "msgid" in block]
    assert len(entries) > 90
    for entry in entries:
        assert "#, fuzzy" not in entry and "#~" not in entry
        assert f'msgctxt "{CONTEXT}"' in entry, entry
        source, target = entry.split("msgstr", 1)
        assert "".join(re.findall(r'"(.*)"', target)), entry
        assert sorted(re.findall(r"%\(\w+\)s", source)) == sorted(re.findall(r"%\(\w+\)s", target)), entry


def test_the_scripts_use_only_listed_texts():
    used = set()
    for path in (PACKAGE / "static/src/js").iterdir():
        for call in re.findall(r'\bt\(\s*((?:active \? )?"[^"]*"(?: : "[^"]*")?)', path.read_text()):
            used |= set(re.findall(r'"([^"]*)"', call))
    assert used == set(TEXTS)


def test_an_english_page_carries_no_translations():
    with translation.override("en"):
        assert translated_texts() == {}
    with translation.override("de"):
        assert translated_texts()["Now playing"] == "Läuft gerade"
