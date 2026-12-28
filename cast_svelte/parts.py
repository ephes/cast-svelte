"""The parts of an episode or a post, whose lengths become the leaves of its mobile.

An episode consists of its chapters, a written post of its sections. The length
is seconds or words; `cast_svelte.mobile` only compares them with each other.
"""

import re
from collections.abc import Iterable
from typing import Any, NamedTuple

from django.utils.html import strip_tags

HEADING = re.compile(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", re.IGNORECASE | re.DOTALL)
PARAGRAPH = re.compile(r"</(?:p|li|blockquote|pre)>", re.IGNORECASE)
# What an image, a gallery or a video weighs compared with words.
MEDIA_WORDS = 40


class Part(NamedTuple):
    length: float
    title: str = ""
    start: float | None = None
    number: int = 0


def chapter_parts(chapters: list[dict[str, Any]], duration: float | None) -> list[Part]:
    """One part for each chapter, from its start to the next one."""
    chapters = sorted(chapters, key=lambda chapter: chapter["start"])
    if not chapters:
        return [Part(duration or 1)]
    starts = [chapter["start"] for chapter in chapters]
    end = duration if duration and duration > starts[-1] else starts[-1] + (starts[-1] / len(starts) or 1)
    lengths = [following - start for start, following in zip(starts, [*starts[1:], end], strict=True)]
    parts = [
        Part(length, chapter["title"], chapter["start"], number)
        for number, (length, chapter) in enumerate(zip(lengths, chapters, strict=True), 1)
    ]
    return [part for part in parts if part.length > 0]


def count_words(html: str) -> int:
    return len(strip_tags(html).split())


def texts(blocks: Iterable[dict[str, Any]]) -> Iterable[tuple[str, str]]:
    """Kind and text of the blocks of a body, in reading order, from the stored data."""
    for block in blocks:
        kind, value = block.get("type"), block.get("value")
        if kind in {"overview", "detail"} and isinstance(value, list):
            yield from texts(value)
        elif isinstance(value, str):
            yield str(kind), value
        elif isinstance(value, dict) and isinstance(value.get("source"), str):
            yield "code", value["source"]
        elif kind != "audio" and value:
            yield "media", ""


def text_parts(body: Any) -> list[Part]:
    """One part for each section of a post, or for each paragraph when it has no sections."""
    sections: list[Part] = []
    paragraphs: list[Part] = []

    def add(words: int, title: str | None = None) -> None:
        if title is not None or not sections:
            sections.append(Part(words, title or ""))
        else:
            sections[-1] = sections[-1]._replace(length=sections[-1].length + words)

    for kind, text in texts(getattr(body, "raw_data", None) or []):
        if kind == "heading":
            add(0, strip_tags(text))
            continue
        if kind == "media":
            add(MEDIA_WORDS)
            paragraphs.append(Part(MEDIA_WORDS))
            continue
        # Text, heading, text, heading, text …
        for index, piece in enumerate(HEADING.split(text)):
            if index % 2:
                add(0, strip_tags(piece).strip())
            else:
                add(count_words(piece))
        paragraphs += [Part(words) for piece in PARAGRAPH.split(text) if (words := count_words(piece))]
    sections = [part for part in sections if part.length > 0]
    parts = sections if len(sections) > 1 else paragraphs
    return parts or [Part(1)]
