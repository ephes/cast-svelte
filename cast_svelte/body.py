"""Prepare the HTML of a post body for the page it appears on.

Editors write posts without knowing where they are shown: the same body appears
in a list below an ``<h2>`` and on its own page below the ``<h1>``, and its
images come from django-cast's shared image template. This module adjusts the
rendered HTML:

- headings continue the outline of the page without skipping a level,
- the image or video a reader sees first loads at once, all others and embedded pages
  while scrolling, and every image names the width it really gets,
- a link that only contains an image without alternative text gets a name, and so does
  an embedded page,
- code blocks can be scrolled with the keyboard,
- the sections of a post get an address and the color of their leaf in its mobile,
- on the page of a post, posters of videos and the image a phone shows first are small copies.
"""

import re
from html import unescape
from typing import Any
from urllib.parse import urlsplit

from django.utils.html import escape, strip_tags
from django.utils.text import slugify
from django.utils.translation import pgettext

try:
    from cast import page_pictures
except ImportError:  # django-cast before 0.2.71
    page_pictures = None

ATTRIBUTES = r"""(?:[^<>"']|"[^"]*"|'[^']*')*"""
HEADING = re.compile(rf"<(/?)h([1-6])\b({ATTRIBUTES})>", re.IGNORECASE)
IMAGE = re.compile(rf"<(img|source)\b({ATTRIBUTES})>", re.IGNORECASE)
MEDIA = re.compile(rf"<(img|source|video|iframe)\b({ATTRIBUTES})>", re.IGNORECASE)
IMAGE_LINK = re.compile(
    rf"<a\b({ATTRIBUTES})>(\s*(?:<picture\b{ATTRIBUTES}>\s*)?(?:<source\b{ATTRIBUTES}>\s*)*"
    rf"<img\b({ATTRIBUTES})>\s*(?:</picture>\s*)?</a>)",
    re.IGNORECASE,
)
FRAME = re.compile(rf"<iframe\b({ATTRIBUTES})>", re.IGNORECASE)
CODE_BLOCK = re.compile(r'(<div class="highlight"><pre)(?=>)', re.IGNORECASE)
EMPTY_ALT = re.compile(r"""\balt\s*=\s*(?:""|'')""", re.IGNORECASE)

# Width of an image in the reading column, see --sv-measure in the stylesheet.
IMAGE_SIZES = "(min-width: 46rem) 42rem, 100vw"
# An image behind more text than this starts below the first screen of a phone.
FIRST_SCREEN_CHARACTERS = 350


def attribute(attributes: str, name: str) -> re.Match[str] | None:
    return re.search(rf"""(?<![\w-]){name}\s*=\s*(?:"([^"]*)"|'([^']*)')""", attributes, re.IGNORECASE)


def without_attribute(attributes: str, name: str) -> str:
    match = attribute(attributes, name)
    return attributes[: match.start()].rstrip() + attributes[match.end() :] if match else attributes


def outline_headings(html: str, first_level: int) -> str:
    """Let the headings start at ``first_level`` and never skip a level on the way down."""
    levels = [int(match[2]) for match in HEADING.finditer(html) if not match[1]]
    if not levels:
        return html
    shift = first_level - min(levels)
    previous = first_level - 1
    current = first_level

    def replace(match: re.Match[str]) -> str:
        nonlocal previous, current
        if match[1]:
            return f"</h{current}>"
        current = min(int(match[2]) + shift, previous + 1, 6)
        previous = current
        return f"<h{current}{match[3]}>"

    return HEADING.sub(replace, html)


def mark_sections(html: str, colors: list[str]) -> tuple[str, list[str]]:
    """Give the headings of the top level an id and the color of their leaf; also returns the ids."""
    top = min((int(match[2]) for match in HEADING.finditer(html) if not match[1]), default=0)
    taken = {*re.findall(r"""\bid\s*=\s*["']([^"']+)""", html), "comments"}
    ids: list[str] = []

    def replace(match: re.Match[str]) -> str:
        if match[1] or int(match[2]) != top:
            return match[0]
        attributes, own = match[3], attribute(match[3], "id")
        if own:
            address = own[1] or own[2]
        else:
            title = re.split(r"</h[1-6]", html[match.end() :], maxsplit=1, flags=re.IGNORECASE)[0]
            base = address = slugify(strip_tags(title)) or "section"
            count = 1
            while address in taken:
                count += 1
                address = f"{base}-{count}"
            taken.add(address)
            attributes = f' id="{address}"{attributes}'
        classes = attribute(attributes, "class")
        names = f"{classes[1] or classes[2]} " if classes else ""
        color = colors[len(ids)] if len(ids) < len(colors) else "a"
        ids.append(address)
        return f'<h{match[2]}{without_attribute(attributes, "class")} class="{names}sv-section {color}">'

    return HEADING.sub(replace, html), ids


def is_on_first_screen(html: str, position: int) -> bool:
    return len(strip_tags(html[:position]).strip()) < FIRST_SCREEN_CHARACTERS


def place_small_pictures(html: str, page: Any, *, first_image_leads: bool) -> str:
    """Use the small copies of django-cast for posters and, if it leads the page, for the first image on phones."""
    if page_pictures is None:
        return html
    image = IMAGE.search(html) if first_image_leads else None
    phone_picture = page_pictures.phone_picture(page) if image and is_on_first_screen(html, image.start()) else ""
    return page_pictures.place_pictures(html, phone_picture=phone_picture, posters=page_pictures.small_posters(page))


def load_images(html: str, *, first_image_is_visible: bool, sizes: str = IMAGE_SIZES) -> str:
    """Set the loading order of images, videos and embedded pages in the text, and the rendered width of the images."""
    seen = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal seen
        tag, attributes = match[1].lower(), match[2].rstrip(" \n\t/")
        is_first = not seen and first_image_is_visible and is_on_first_screen(html, match.start())
        if tag in {"video", "iframe"}:
            seen += tag == "video"
            is_late = not attribute(attributes, "loading") and (tag == "iframe" or not is_first)
            return f'<{match[1]} loading="lazy"{match[2]}>' if is_late else match[0]
        # Gallery thumbnails name their own width.
        in_text = "cast-gallery" not in attributes and "sv-" not in attributes
        if in_text and attribute(attributes, "sizes"):
            attributes = f'{without_attribute(attributes, "sizes")} sizes="{sizes}"'
        if tag == "source":
            return f"<source{attributes}>"
        seen += 1
        attributes = without_attribute(without_attribute(attributes, "loading"), "fetchpriority")
        # Browsers read the attributes in order: a lazy image must say so before its address.
        if is_first:
            return f'<img fetchpriority="high"{attributes}>'
        return f'<img loading="lazy" decoding="async"{without_attribute(attributes, "decoding")}>'

    return MEDIA.sub(replace, html)


def name_image_links(html: str) -> str:
    """Name links around an image without alternative text, for example to the full-size file."""

    def replace(match: re.Match[str]) -> str:
        link, rest, image = match[1], match[2], match[3]
        named = attribute(link, "aria-label") or attribute(link, "title") or attribute(link, "aria-labelledby")
        if named or (attribute(image, "alt") and not EMPTY_ALT.search(image)):
            return match[0]
        return f'<a{link} aria-label="{escape(pgettext("cast-svelte", "Open the image"))}">{rest}'

    return IMAGE_LINK.sub(replace, html)


def name_frames(html: str) -> str:
    """Name embedded pages after the site they come from: screen readers announce them by their title."""

    def replace(match: re.Match[str]) -> str:
        attributes = match[1]
        names = (attribute(attributes, name) for name in ("title", "aria-label", "aria-labelledby"))
        if any(name and (name[1] or name[2]) for name in names):
            return match[0]
        source = attribute(attributes, "src")
        try:
            host = urlsplit(unescape(source[1] or source[2] or "")).hostname if source else None
        except ValueError:  # An address with a stray bracket.
            host = None
        if host:
            title = pgettext("cast-svelte", "Embedded page from %(host)s") % {"host": host}
        else:
            title = pgettext("cast-svelte", "Embedded page")
        return f'<iframe title="{escape(title)}"{without_attribute(attributes, "title")}>'

    return FRAME.sub(replace, html)


def prepare_body(html: str, *, first_level: int, first_image_is_visible: bool) -> str:
    html = outline_headings(html, first_level)
    html = load_images(html, first_image_is_visible=first_image_is_visible)
    html = name_image_links(html)
    html = name_frames(html)
    return CODE_BLOCK.sub(r'\1 tabindex="0"', html)
