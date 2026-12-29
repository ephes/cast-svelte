import logging
import re
from html import unescape
from types import SimpleNamespace
from typing import Any

from cast.models.theme import get_template_base_dir_choices
from cast.player import build_player_payload
from django import template
from django.template import Context, NodeList, TemplateDoesNotExist
from django.template.base import FilterExpression, Parser, Token, token_kwargs
from django.template.loader import get_template
from django.utils.encoding import escape_uri_path
from django.utils.html import escape, format_html, json_script
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import pgettext

from cast_svelte.body import ATTRIBUTES, mark_sections, place_small_pictures, prepare_body
from cast_svelte.facets import filter_options, month_names
from cast_svelte.mobile import Leaf, leaf_colors, mobile, seek_value, shapes
from cast_svelte.parts import chapter_parts, rendered_parts, text_parts
from cast_svelte.subscribe import subscribe_options, ways_to_subscribe
from cast_svelte.texts import translated_texts

logger = logging.getLogger(__name__)

try:
    from cast.renditions import get_rendition_or_none
except ImportError:  # django-cast 0.2.70

    def get_rendition_or_none(image: Any, filter_spec: str) -> Any:
        try:
            return image.get_rendition(filter_spec)
        except Exception:  # Every storage has errors of its own.
            logger.warning("Could not create the rendition %s of image %s", filter_spec, image.pk, exc_info=True)
            return None


THEME = "svelte"
# Leaves of the mobile of an episode or a post. Beyond that, short chapters or sections share one.
MAX_LEAVES = 40

# The address of a link in the text of a post.
ADDRESS = re.compile(rf'(<a\b{ATTRIBUTES}?\shref=")([^"]*)"', re.IGNORECASE)

register = template.Library()


class BodyNode(template.Node):
    def __init__(self, nodelist: NodeList, options: dict[str, FilterExpression]) -> None:
        self.nodelist = nodelist
        self.options = options

    def render(self, context: Context) -> SafeString:
        options = {name: value.resolve(context) for name, value in self.options.items()}
        html = self.nodelist.render(context)
        if context.get("render_for_feed"):
            return html
        if page := options.get("small_pictures_of"):
            # Without sections, a player stands above the text and leads the page.
            html = place_small_pictures(html, page, first_image_leads=bool(options.get("sections")))
        html = prepare_body(
            html,
            first_level=int(options.get("first_level") or 2),
            first_image_is_visible=bool(options.get("first_image_is_visible")),
        )
        if is_theme_preview(context.get("request")):
            html = ADDRESS.sub(lambda match: f'{match[1]}{escape(svelte_link(context, unescape(match[2])))}"', html)
        if not options.get("sections"):
            return mark_safe(html)
        context["post_text"] = text_with_sections(html)
        return mark_safe("")


def text_with_sections(html: str) -> dict[str, Any]:
    """The text of a post and the mobile of its sections, which is its table of contents."""
    parts = rendered_parts(html)
    # One scale for all posts: a short one has a small mobile, a long one fills the column.
    scale = max(20, 14000 / sum(part.length for part in parts))
    drawing = {"large": True, "centered": True, "font_size": 24, "limit": MAX_LEAVES, "scale": scale}
    colors = leaf_colors([Leaf(part.length) for part in parts], MAX_LEAVES)
    has_sections = any(part.number for part in parts)
    if not has_sections:
        svg = mobile([Leaf(part.length) for part in parts], 620, element_id="sv-sections", **drawing)
        return {"html": mark_safe(html), "mobile": mark_safe(svg), "has_sections": False}
    html, ids = mark_sections(html, [color for part, color in zip(parts, colors, strict=True) if part.number])
    leaves = [
        Leaf(part.length, f"{part.number} {part.title}", f"#{ids[part.number - 1]}", str(part.number))
        if part.number
        else Leaf(part.length, pgettext("cast-svelte", "Beginning"), "#sv-text")
        for part in parts
    ]
    svg = mobile(leaves, 620, element_id="sv-sections", name=pgettext("cast-svelte", "Sections"), **drawing)
    return {"html": mark_safe(html), "mobile": mark_safe(svg), "has_sections": True}


@register.tag
def svelte_body(parser: Parser, token: Token) -> BodyNode:
    """Adjust the HTML of a post body to its place on the page, see ``cast_svelte.body``.

    ``{% svelte_body first_level=3 first_image_is_visible=True %}…{% endsvelte_body %}``

    With ``sections=True`` it shows nothing, but sets ``post_text`` for the page:
    the text, its mobile, and whether it has sections.

    With ``small_pictures_of=page`` posters and the first image come as small copies, see
    ``cast.page_pictures``. That is for the page of a post, not for lists.
    """
    options = token_kwargs(token.split_contents()[1:], parser)
    nodelist = parser.parse(("endsvelte_body",))
    parser.delete_first_token()
    return BodyNode(nodelist, options)


def is_theme_preview(request: Any) -> bool:
    params = getattr(request, "GET", {})
    return (params.get("template_base_dir") or params.get("theme")) == THEME


@register.simple_tag(takes_context=True)
def svelte_link(context: Context, url: Any) -> str:
    """Keep ``?theme=svelte`` on a link of this site while the reader previews the theme."""
    url = str(url or "")
    request = context.get("request")
    if not is_theme_preview(request):
        return url
    # django-cast also gives complete addresses of this site, such as the one of a transcript.
    if not url_has_allowed_host_and_scheme(url, {request.get_host()}) or not url.startswith(("/", "http")):
        return url
    address, separator, fragment = url.partition("#")
    if re.search(r"[?&]theme=", address):
        return url
    return f"{address}{'&' if '?' in address else '?'}theme={THEME}{separator}{fragment}"


@register.simple_tag
def svelte_themes() -> list[tuple[str, str]]:
    return get_template_base_dir_choices()


@register.simple_tag(takes_context=True)
def svelte_is_preview(context: Context) -> bool:
    """Whether the address and not the saved choice selected this theme."""
    return is_theme_preview(context.get("request"))


@register.simple_tag(takes_context=True)
def svelte_return_path(context: Context) -> str:
    """The current page without a theme preview, to come back to after choosing a theme."""
    request = context.get("request")
    if request is None:
        return "/"
    params = request.GET.copy()
    params.pop("theme", None)
    params.pop("template_base_dir", None)
    path = escape_uri_path(request.path)
    return f"{path}?{params.urlencode()}" if params else path


@register.simple_tag(takes_context=True)
def svelte_subscribe(context: Context, all_formats: bool = False) -> dict[str, Any]:
    return subscribe_options(context.get("blog"), context.get("follow_links"), all_formats=all_formats)


@register.simple_tag(takes_context=True)
def svelte_filters(context: Context) -> dict[str, Any]:
    """The filters of the blog list, each option with its address."""
    return filter_options(context["filterset"], context["request"].GET)


def body_audio_ids(page: Any) -> list[int]:
    """The audio blocks outside the detail section; a block's value is an audio or its id."""
    return [
        getattr(child.value, "pk", child.value)
        for section in getattr(page, "body", None) or []
        if section.block_type != "detail"
        for child in section.value or []
        if child.block_type == "audio" and child.value is not None
    ]


def main_audio_id(page: Any) -> int | None:
    """The audio a page is about: that of the episode, or the first one in the overview of a written post."""
    return getattr(page, "podcast_audio_id", None) or next(iter(body_audio_ids(page)), None)


def load_audios(ids: set[int]) -> dict[int, Any]:
    from cast.models import Audio

    if not ids:
        return {}
    return Audio.objects.select_related("transcript").prefetch_related("chaptermarks").in_bulk(ids)


@register.simple_tag
def svelte_audios(posts: Any) -> dict[int, Any]:
    """The audio of each post in a list, by the id of the post.

    The list has plain ``Post`` objects, and the audio of an episode is a field
    of ``Episode``, so both come from here with two queries for all of them.
    """
    from cast.models import Episode

    posts = list(posts)
    ids = dict(Episode.objects.filter(pk__in=[post.pk for post in posts]).values_list("pk", "podcast_audio_id"))
    ids = {post.pk: ids.get(post.pk) or main_audio_id(post) for post in posts}
    audios = load_audios({audio_id for audio_id in ids.values() if audio_id})
    return {pk: audios[audio_id] for pk, audio_id in ids.items() if audio_id in audios}


@register.simple_tag
def svelte_main_audio(page: Any, audios: dict[int, Any] | None = None) -> Any:
    if isinstance(audios, dict):
        return audios.get(page.pk)
    audio_id = main_audio_id(page)
    return load_audios({audio_id}).get(audio_id) if audio_id else None


@register.simple_tag
def svelte_speakers(posts: Any) -> dict[int, list[str]]:
    """The names of the people heard in each episode of a list, by the id of the episode."""
    from cast.models import EpisodeContributor

    assignments = (
        EpisodeContributor.objects.filter(episode__in=[post.pk for post in posts], contributor__visible=True)
        .order_by("sort_order")
        .values_list("episode_id", "contributor__display_name")
    )
    speakers: dict[int, list[str]] = {}
    for pk, name in assignments:
        if name not in speakers.setdefault(pk, []):
            speakers[pk].append(name)
    return speakers


@register.simple_tag
def svelte_names(assignments: Any) -> list[str]:
    return list(dict.fromkeys(assignment.display_name for assignment in assignments or []))


@register.filter
def svelte_item(items: dict[Any, Any], key: Any) -> Any:
    return items.get(key) if isinstance(items, dict) else None


@register.simple_tag
def svelte_cover(blog: Any) -> dict[str, Any] | None:
    """The cover of a blog in the size of this theme, or None if there is none or it cannot be made."""
    image = getattr(blog, "cover_image", None)
    rendition = get_rendition_or_none(image, "max-512x512|format-webp") if image else None
    if rendition is None:
        return None
    alt = blog.cover_alt_text or ""
    return {"url": rendition.url, "width": rendition.width, "height": rendition.height, "alt": alt}


@register.simple_tag
def svelte_is_main_audio(page: Any, audio: Any, audios: dict[int, Any] | None = None) -> bool:
    """Whether the page shows this audio above the text already, so the block in the text stays empty.

    A list passes its ``audios``: only they know the audio of an episode there.
    """
    if audio is None:
        return False
    main = getattr(audios.get(page.pk), "pk", None) if isinstance(audios, dict) else main_audio_id(page)
    return main == getattr(audio, "pk", audio)


@register.filter
def svelte_duration(seconds: Any) -> str:
    """``3725`` as ``1:02:05``, for display."""
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return ""
    hours, rest = divmod(max(seconds, 0), 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"


@register.filter
def svelte_iso_duration(seconds: Any) -> str:
    """``3725`` as ``PT3725S``, for the ``datetime`` attribute."""
    return "" if seconds in (None, "") else f"PT{int(seconds)}S"


@register.filter
def svelte_minutes(seconds: Any) -> int:
    """Whole minutes, rounded, at least one."""
    return max(1, round(int(seconds) / 60)) if seconds else 0


@register.simple_tag(takes_context=True)
def svelte_player(context: Context, audio: Any, page: Any, is_main: bool = False) -> dict[str, Any]:
    """The data of the audio player: django-cast's payload, named after the page it belongs to.

    Pages of a list are plain posts without a content type, which django-cast's
    payload cannot resolve, so it gets only what it needs.
    """
    request = context.get("request")
    post = SimpleNamespace(pk=getattr(page, "pk", None))
    payload = build_player_payload(audio, post=post, request=request, permalink=getattr(page, "page_url", "") or "")
    if is_main or not payload["title"]:
        payload["title"] = page.title
    # Links to moments of a further audio name it, because `?t=` alone means the main one of the page.
    payload["isExtra"] = not is_main
    payload["show"] = getattr(context.get("blog"), "title", "")
    payload["poster"] = svelte_absolute(context, context.get("cover_image_url") or "")
    # Without an id the transcript endpoint cannot check who may read it: a preview of an unsaved page.
    if post.pk is None:
        payload["transcript"] = None
    return payload


@register.filter
def svelte_audio_element_id(audio_id: str) -> str:
    return f"sv-audio-{audio_id}"


@register.simple_tag(takes_context=True)
def svelte_moment(context: Context, seconds: float | str, url: str = "", payload: dict[str, Any] | None = None) -> str:
    """A link to this moment of the episode, on this page or on another one: ``?t=754``, also in a preview."""
    if not url:
        preview = f"theme={THEME}&" if is_theme_preview(context.get("request")) else ""
        extra = f"&audio={payload['audioId']}" if payload and payload["isExtra"] else ""
        return f"?{preview}t={int(seconds)}{extra}"
    address = svelte_link(context, url)
    # A line of a transcript can come without a time.
    return address if seconds == "" else f"{address}{'&' if '?' in address else '?'}t={int(seconds)}"


@register.simple_tag(takes_context=True)
def svelte_absolute(context: Context, url: str) -> str:
    request = context.get("request")
    return request.build_absolute_uri(url) if request and url else url or ""


@register.simple_tag
def svelte_json(value: Any, element_id: str) -> SafeString:
    return json_script(value, element_id)


@register.filter
def svelte_timestamp(segment: Any) -> str:
    """The start of a transcript segment for display."""
    if not isinstance(segment, dict):
        return ""
    milliseconds = segment.get("start_ms")
    if type(milliseconds) is int and milliseconds >= 0:
        return svelte_duration(milliseconds // 1000)
    start = segment.get("start")
    if isinstance(start, str) and (match := re.fullmatch(r"(\d+):(\d\d):(\d\d)(?:[.,]\d+)?", start)):
        return svelte_duration(int(match[1]) * 3600 + int(match[2]) * 60 + int(match[3]))
    return str(start) if isinstance(start, (str, int, float)) and type(start) is not bool else ""


@register.filter
def svelte_seconds(segment: Any) -> int | str:
    """The start of a transcript segment in whole seconds, for ``?t=`` links."""
    milliseconds = segment.get("start_ms") if isinstance(segment, dict) else None
    if type(milliseconds) is int and milliseconds >= 0:
        return milliseconds // 1000
    start = segment.get("start") if isinstance(segment, dict) else None
    if isinstance(start, str) and (match := re.match(r"(\d+):(\d\d):(\d\d)", start)):
        return int(match[1]) * 3600 + int(match[2]) * 60 + int(match[3])
    return ""


@register.simple_tag
def svelte_turns(transcript: Any) -> list[dict[str, Any]]:
    """The transcript in turns: consecutive segments of one speaker belong together."""
    turns: list[dict[str, Any]] = []
    for segment in (transcript or {}).get("transcripts") or []:
        if not isinstance(segment, dict) or not str(segment.get("text") or "").strip():
            continue
        speaker = segment.get("speaker") or ""
        if not turns or turns[-1]["speaker"] != speaker or len(turns[-1]["segments"]) >= 12:
            turns.append({"speaker": speaker, "start": segment, "segments": []})
        turns[-1]["segments"].append(segment)
    return turns


@register.simple_tag
def svelte_texts() -> str:
    """The texts of the scripts in the page's language as JSON, or "" on an English page."""
    texts = translated_texts()
    return json_script(texts, "sv-texts") if texts else ""


# django-cast renders a newsletter template from cast/newsletter/<language>/
# and falls back to English when the language has no such template.
NEWSLETTER_TEMPLATE = re.compile(r"^cast/newsletter/([^/]+)/")


@register.simple_tag(takes_context=True)
def svelte_newsletter_form(context: Context) -> str:
    """django-cast's signup form in an element that names its language, or "" without a newsletter.

    The newsletter arrived in django-cast 0.2.71.
    """
    try:
        from cast.newsletter.mail import enabled_newsletter_site_for
        from cast.templatetags.cast_newsletter import newsletter_signup_form
    except ModuleNotFoundError as exc:
        if not (exc.name or "").startswith("cast."):
            raise
        return ""
    blog = context.get("blog")
    newsletter_site = enabled_newsletter_site_for(blog) if blog is not None else None
    form = newsletter_signup_form(context, blog) if newsletter_site is not None else ""
    if not form:
        return ""
    language = newsletter_site.language
    try:
        get_template(f"cast/newsletter/{language}/form.html")
    except TemplateDoesNotExist:
        language = "en"
    return format_html('<div lang="{}">{}</div>', language, form)


@register.simple_tag(takes_context=True)
def svelte_newsletter_language(context: Context) -> str:
    """The language of the newsletter page django-cast rendered."""
    origin = getattr(context.template, "origin", None)
    match = NEWSLETTER_TEMPLATE.match(getattr(origin, "template_name", None) or "")
    return match[1] if match else context.get("LANGUAGE_CODE") or "en"


@register.simple_tag
def svelte_leaf_shapes() -> SafeString:
    """The shapes of all leaves, once per page before the first mobile."""
    return mark_safe(shapes())


@register.simple_tag
def svelte_small_mobile(page: Any, payload: dict[str, Any] | None = None) -> SafeString:
    """The mobile of a post in a list: a leaf for each chapter or section, as decoration."""
    parts = chapter_parts(payload["chapters"], payload["duration"]) if payload else text_parts(page.body)
    # One scale for all seconds and one for all words: a short episode has a small mobile, a long one a large.
    # Very short ones stay visible.
    scale = max(2.3 if payload else 9, 4000 / sum(part.length for part in parts))
    leaves = [Leaf(part.length) for part in parts]
    return mark_safe(
        mobile(leaves, 320, element_id=f"sv-m{getattr(page, 'pk', None) or 0}", centered=True, scale=scale)
    )


@register.simple_tag(takes_context=True)
def svelte_chapter_mobile(context: Context, payload: dict[str, Any]) -> SafeString:
    """The mobile of an episode, whose leaves play their chapters.

    It has no name, so screen readers and the keyboard use the list of chapters
    with the same links instead.
    """
    leaves = [
        Leaf(part.length, part.title, svelte_moment(context, part.start or 0), str(part.number), start=part.start or 0)
        for part in chapter_parts(payload["chapters"], payload["duration"])
    ]
    element_id = f"sv-chapters-{payload['audioId']}"
    return mark_safe(
        mobile(leaves, 620, element_id=element_id, large=True, centered=True, font_size=24, limit=MAX_LEAVES)
    )


@register.simple_tag
def svelte_chapters(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """The chapters in the order of their leaves, each with the color of its leaf."""
    parts = chapter_parts(payload["chapters"], payload["duration"])
    colors = leaf_colors([Leaf(part.length) for part in parts], MAX_LEAVES)
    color_of = {part.number: color for part, color in zip(parts, colors, strict=True)}
    chapters = sorted(payload["chapters"], key=lambda chapter: chapter["start"])
    return [
        {**chapter, "color": color_of.get(number, "c"), "seek": seek_value(chapter["start"])}
        for number, chapter in enumerate(chapters, 1)
    ]


@register.simple_tag(takes_context=True)
def svelte_ways(context: Context, options: dict[str, Any], newsletter_form: str) -> dict[str, Any]:
    """The ways to subscribe, and the mobile that leads to them when there are several."""
    ways = ways_to_subscribe(
        # The feeds come from django-cast's view, and only podcasts have them.
        options if context.get("podcast_feeds") else {**options, "formats": []},
        has_newsletter=bool(newsletter_form),
        has_blog_feed=bool(context.get("blog_feed_url")),
    )
    leaves = []
    for way in ways:
        # Who speaks the visible label of a leaf reaches it, so its name contains the label.
        name = (
            way["title"]
            if way["label"].casefold() in way["title"].casefold().split()
            else f"{way['label']}: {way['title']}"
        )
        leaves.append(Leaf(way["weight"], name, f"#{way['id']}", way["label"]))
    for way, color in zip(ways, leaf_colors(leaves, limit=0), strict=True):
        way["color"] = color
    result = {
        "first": ways[:1],
        "others": ways[1:],
        "name": pgettext("cast-svelte", "Ways to subscribe"),
        "mobile": "",
    }
    if len(ways) > 1:
        drawing = {"large": True, "centered": True, "font_size": 30, "limit": 0, "scale": 3300, "shape": 1.6}
        result["mobile"] = mark_safe(mobile(leaves, 620, element_id="sv-ways", name=result["name"], **drawing))
    return result


@register.simple_tag
def svelte_calendar(years: list[dict[str, Any]]) -> dict[str, Any]:
    """Years below each other, months side by side, in the colors of the years in the archive mobile."""
    colors = leaf_colors([Leaf(year["count"]) for year in reversed(years)], limit=0)[::-1]
    rows = []
    for year, color in zip(years, colors, strict=True):
        months = {month["number"]: month for month in year["months"]}
        rows.append({**year, "color": color, "months": [months.get(number) for number in range(1, 13)]})
    return {"names": month_names(), "years": rows}


@register.simple_tag
def svelte_archive_mobile(filters: dict[str, Any], name: str) -> SafeString:
    """The way into the archive: a leaf for each year of the list, or for each month of a single year."""
    years = filters["years"]
    if len(years) == 1:
        parts = [(month, month["name"], month["short_name"]) for month in years[0]["months"]]
    else:
        parts = [(year, year["year"], year["year"]) for year in years]
    if not parts:
        return mark_safe("")
    leaves = [
        Leaf(part["count"], f"{title} ({part['count']})", part["url"], label, part["selected"])
        for part, title, label in reversed(parts)
    ]
    return mark_safe(
        mobile(leaves, 620, element_id="sv-archive", name=name, large=True, centered=True, font_size=30, limit=0)
    )
