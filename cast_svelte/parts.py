"""The parts of an episode or a post, whose lengths become the leaves of its mobile.

An episode consists of its chapters, a written post of its sections. The length
is seconds or words; `cast_svelte.mobile` only compares them with each other.
"""

import re
from collections.abc import Iterable
from html import unescape
from typing import Any, NamedTuple

from django.utils.html import strip_tags

HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h[1-6]>", re.IGNORECASE | re.DOTALL)
# What the page adds for its scripts, not for its readers.
UNSEEN = re.compile(r"<(script|style|template|noscript)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
MEDIA = re.compile(r"<(?:img|video|iframe)\b", re.IGNORECASE)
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


def _sections(pieces: Iterable[tuple[int, str, int]]) -> list[Part]:
    """Join level, title and words of what follows each heading into the sections of the top level.

    A text before the first heading has level 0. Smaller headings belong to their section.
    """
    pieces = list(pieces)
    top = min((level for level, _, _ in pieces if level), default=0)
    parts: list[Part] = []
    number = 0
    for level, title, words in pieces:
        if level and level == top:
            number += 1
            parts.append(Part(words, title, number=number))
        elif parts:
            parts[-1] = parts[-1]._replace(length=parts[-1].length + words)
        else:
            parts.append(Part(words))
    # A section is there, even if only its heading is.
    return [part._replace(length=part.length or 1) for part in parts if part.length or part.number]


def text_parts(body: Any) -> list[Part]:
    """One part for each section of a post, or for each paragraph when it has no sections."""
    pieces: list[tuple[int, str, int]] = [(0, "", 0)]
    paragraphs: list[Part] = []

    def add(words: int) -> None:
        level, title, before = pieces[-1]
        pieces[-1] = (level, title, before + words)

    for kind, text in texts(getattr(body, "raw_data", None) or []):
        if kind == "heading":
            pieces.append((2, strip_tags(text), 0))
        elif kind == "media":
            add(MEDIA_WORDS)
            paragraphs.append(Part(MEDIA_WORDS))
        else:
            # Text, level, heading, text, level, heading, text …
            start, *rest = HEADING.split(text)
            add(count_words(start))
            for level, title, following in zip(rest[::3], rest[1::3], rest[2::3], strict=True):
                pieces.append((int(level), strip_tags(title).strip(), count_words(following)))
            paragraphs += [Part(words) for piece in PARAGRAPH.split(text) if (words := count_words(piece))]
    sections = _sections(pieces)
    return (sections if len(sections) > 1 else paragraphs) or [Part(1)]


def rendered_parts(html: str) -> list[Part]:
    """The same for the finished HTML of a text, whose numbered parts are its top headings in their order."""

    def weigh(piece: str) -> int:
        return count_words(piece) + MEDIA_WORDS * len(MEDIA.findall(piece))

    html = UNSEEN.sub("", html)
    start, *rest = HEADING.split(html)
    pieces = [(0, "", weigh(start))]
    for level, title, following in zip(rest[::3], rest[1::3], rest[2::3], strict=True):
        pieces.append((int(level), unescape(strip_tags(title)).strip(), weigh(following)))
    sections = _sections(pieces)
    if len(sections) > 1:
        return sections
    return [Part(words) for piece in PARAGRAPH.split(html) if (words := weigh(piece))] or [Part(1)]
