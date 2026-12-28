"""The ways to subscribe to and follow a blog or podcast."""

import re
from typing import Any
from urllib.parse import urlsplit

from cast.blog_index import public_posts
from cast.follow_links import get_follow_links
from cast.models import Episode
from django.db.models import Count, Q
from django.urls import NoReverseMatch, reverse
from django.utils.translation import pgettext

# Preference order for the recommended feed. M4A (AAC) sounds better than MP3
# at the same size and plays in every common podcast app.
PODCAST_FORMATS = ("m4a", "mp3", "oga", "opus")
PLATFORMS = (
    ("apple_podcasts", "Apple Podcasts"),
    ("overcast", "Overcast"),
    ("pocket_casts", "Pocket Casts"),
    ("spotify", "Spotify"),
    ("youtube", "YouTube"),
    ("castro", "Castro"),
)
FOLLOW_LINKS = (
    ("mastodon", "Mastodon", "me"),
    ("github", "GitHub", ""),
    ("bluesky", "Bluesky", ""),
    ("linkedin", "LinkedIn", ""),
    ("email", "", ""),
)


def safe_link(value: Any, *, allow_mailto: bool = False) -> str:
    """Return a web address or a path on this site, else ""."""
    if not isinstance(value, str) or "\\" in value or any(char.isspace() or ord(char) < 32 for char in value):
        return ""
    try:
        url = urlsplit(value)
    except ValueError:
        return ""
    if url.scheme in {"https", "http"} and url.hostname:
        return value
    if allow_mailto and url.scheme == "mailto" and url.path:
        return value
    return value if value.startswith("/") and not value.startswith("//") else ""


def feed_url(name: str, slug: str, **kwargs: str) -> str:
    try:
        return reverse(f"cast:{name}", kwargs={"slug": slug, **kwargs})
    except NoReverseMatch:
        return ""


def podcast_formats(podcast: Any) -> list[str]:
    """The audio formats of the published episodes, the recommended one first.

    The recommended feed is the most complete one, so subscribers get the whole
    back catalogue; among equally complete feeds the preference order decides.
    """
    episodes = public_posts(Episode.objects.using(podcast._state.db).live()).descendant_of(podcast)
    counts = episodes.filter(podcast_audio__isnull=False).aggregate(
        **{
            audio_format: Count(f"podcast_audio__{audio_format}", filter=~Q(**{f"podcast_audio__{audio_format}": ""}))
            for audio_format in PODCAST_FORMATS
        }
    )
    available = [audio_format for audio_format in PODCAST_FORMATS if counts[audio_format]]
    if not available:
        return []
    recommended = max(available, key=lambda audio_format: counts[audio_format])
    return [recommended, *(audio_format for audio_format in available if audio_format != recommended)]


def is_public(blog: Any) -> bool:
    """Whether the feeds of the blog answer: django-cast hides those of restricted pages."""
    return bool(getattr(blog, "pk", None) and blog.slug) and not blog.get_view_restrictions().exists()


def subscribe_options(blog: Any, follow_links: dict[str, str] | None, *, all_formats: bool = False) -> dict[str, Any]:
    """Everything the theme shows about subscribing. ``all_formats`` costs a query."""
    # A post can carry the base Blog page instead of its Podcast subtype.
    if getattr(blog, "content_type_id", None):
        blog = blog.specific
    is_podcast = bool(getattr(blog, "is_podcast", False))
    public = is_public(blog)
    links = get_follow_links(None) if follow_links is None else follow_links

    platforms: dict[str, str] = {}
    if is_podcast and public:
        platforms = {key: safe_link(links.get(key)) for key in ("apple_podcasts", "spotify", "youtube")}
        # The number of a show in Apple's directory also opens it in these apps.
        if match := re.search(r"/id([0-9]+)(?:/|$)", urlsplit(platforms["apple_podcasts"]).path):
            platforms["overcast"] = f"https://overcast.fm/itunes{match[1]}"
            platforms["pocket_casts"] = f"https://pca.st/itunes/{match[1]}"
            platforms["castro"] = f"https://castro.fm/itunes/{match[1]}"

    return {
        "is_podcast": is_podcast,
        "page_url": feed_url("feed_detail", blog.slug) if public else "",
        "rss_url": feed_url("latest_entries_feed", blog.slug) if public else "",
        "formats": podcast_formats(blog) if all_formats and is_podcast and public else [],
        "platforms": [
            {"id": key, "label": label, "url": platforms[key]} for key, label in PLATFORMS if platforms.get(key)
        ],
        "follow": [
            {"id": key, "label": label or pgettext("cast-svelte", "Email"), "url": url, "rel": rel}
            for key, label, rel in FOLLOW_LINKS
            if (url := safe_link(links.get(key), allow_mailto=key == "email"))
        ],
    }


def ways_to_subscribe(options: dict[str, Any], *, has_newsletter: bool, has_blog_feed: bool) -> list[dict[str, Any]]:
    """The sections of the page to subscribe, each with the weight and the short label of its leaf."""
    is_podcast = options["is_podcast"]
    ways = [
        (
            "app",
            options["platforms"],
            6,
            pgettext("cast-svelte", "App"),
            pgettext("cast-svelte", "Listen in your podcast app"),
        ),
        (
            "feed",
            options["formats"],
            4,
            pgettext("cast-svelte", "Feed"),
            pgettext("cast-svelte", "Use the feed in any other app"),
        ),
        ("email", has_newsletter, 3, pgettext("cast-svelte", "Email"), pgettext("cast-svelte", "By email")),
        (
            "reader",
            has_blog_feed,
            2 if is_podcast else 4,
            pgettext("cast-svelte", "Reader"),
            pgettext("cast-svelte", "In a feed reader"),
        ),
        (
            "follow",
            options["follow"],
            3,
            pgettext("cast-svelte", "Social"),
            pgettext("cast-svelte", "Follow us") if is_podcast else pgettext("cast-svelte", "Follow"),
        ),
    ]
    return [
        {"id": key, "weight": weight, "label": label, "title": title}
        for key, is_there, weight, label, title in ways
        if is_there
    ]
