"""The pages of the theme as the server sends them: complete without JavaScript."""

import json
import re
from datetime import UTC, datetime
from html import unescape

import pytest
from cast import devdata
from cast.models import Audio, ChapterMark, Contributor, Episode, EpisodeContributor, Podcast, Post, Video
from cast.models.theme import get_required_template_names, get_template_base_dir_choices
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.template import Context, Template
from django.template.loader import get_template, render_to_string
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import translation
from wagtail.images import get_image_model
from wagtail.images.tests.utils import get_test_image_file

from cast_svelte.csp import COLOR_SCHEME_SCRIPT_HASH
from cast_svelte.subscribe import safe_link
from cast_svelte.templatetags.cast_svelte_tags import svelte_link

THEME = "svelte"
Image = get_image_model()


def get(client, url, **data):
    response = client.get(url, data)
    assert response.status_code == 200, response.status_code
    return response.content.decode()


def one(pattern: str, html: str) -> str:
    found = re.findall(pattern, html, re.DOTALL)
    assert len(found) == 1, f"{len(found)} × {pattern}"
    return found[0]


def test_theme_is_complete_and_selectable():
    assert (THEME, "Svelte") in get_template_base_dir_choices()
    names = [name if name.endswith(".html") else f"{name}.html" for name in get_required_template_names()]
    assert names
    for name in names:
        assert get_template(f"cast/{THEME}/{name}").origin.name


def test_overview_has_its_content_in_the_html(client, episode):
    html = get(client, episode.blog.url)

    assert one(r"<h1>(.*?)</h1>", html) == episode.blog.title
    assert "About the <b>show</b>" in html
    entry = one(r"<article class=\"sv-entry.*?</article>", html)
    assert episode.title in one(r"<h2[^>]*>(.*?)</h2>", entry)
    assert f'data-sv-play="{episode.podcast_audio_id}"' in entry
    payload = json.loads(one(rf'<script id="sv-audio-{episode.podcast_audio_id}"[^>]*>(.*?)</script>', html))
    assert payload["title"] == episode.title
    assert payload["show"] == episode.blog.title
    assert payload["permalink"].endswith(episode.url)
    assert one(r'<link rel="canonical" href="([^"]*)"', html).endswith(episode.blog.url)
    assert 'content="index, follow"' in html


def test_an_episode_whose_text_has_no_audio_block_can_be_played_from_the_list(client, episode):
    episode.body = json.dumps(devdata.create_python_body())
    episode.save()

    assert f'data-sv-play="{episode.podcast_audio_id}"' in get(client, episode.blog.url)
    assert f'data-sv-player="{episode.podcast_audio_id}"' in get(client, episode.url)


def test_episode_has_one_player_with_chapters_and_transcript(client, episode):
    html = get(client, episode.url)

    assert one(r"<h1>(.*?)</h1>", html) == episode.title
    one(r'data-sv-player="(\d+)"', html)
    chapters = one(r"<ol data-sv-chapters.*?</ol>", html)
    assert re.findall(r'href="\?t=(\d+)"', chapters) == ["0", "70"]
    assert "Second chapter" in chapters
    assert re.findall(r'datetime="(\w*)"', chapters) == ["PT0S", "PT70S"]
    transcript = one(r"<div data-sv-transcript.*?</div>", html)
    assert reverse("cast:episode-transcript", args=[episode.blog.slug, episode.slug]) in transcript
    assert "<noscript>" in html and "<audio controls" in html
    assert '"@type": "PodcastEpisode"' in html


def test_feed_carries_no_player(client, episode):
    url = reverse("cast:podcast_feed_rss", kwargs={"slug": episode.blog.slug, "audio_format": "mp3"})
    feed = client.get(url).content.decode()
    assert episode.title in feed
    assert "sv-player" not in feed


def test_transcript_page_links_each_turn_to_its_moment(client, episode):
    html = get(client, reverse("cast:episode-transcript", args=[episode.blog.slug, episode.slug]))
    assert "Second part." in html
    assert f'href="{episode.url}?t=1"' in html


def test_search_and_filters_work_as_links_and_a_form(client, episode):
    html = get(client, episode.blog.url, search="nothing like this")
    assert "No post matches" in html
    assert "“nothing like this”" in html
    month = f"{episode.visible_date:%Y-%m}"
    html = get(client, episode.blog.url, date_facets=month, page=1)
    assert f'<input type="hidden" name="date_facets" value="{month}">' in html
    assert 'name="page"' not in html
    assert 'aria-current="true"' in one(r"<h2>Months</h2>.*?</section>", html)


def test_a_month_without_a_match_keeps_the_list_and_can_be_removed(client, episode):
    month = f"{episode.visible_date:%Y-%m}"
    html = get(client, episode.blog.url, date_facets=month, search="nothing like this")
    assert "No post matches" in html
    assert f'<input type="hidden" name="date_facets" value="{month}">' in html
    active = one(r'<p class="sv-active">.*?</p>', html)
    assert 'href="?search=nothing+like+this"' in active and f'href="?date_facets={month}"' in active

    html = get(client, episode.blog.url, date_facets="2019-02")
    assert "No post matches" in html
    assert re.search(r'href="\?"[^>]*><span class="sv-hidden">Remove: </span>February 2019</a>', html)


def test_overview_needs_the_same_queries_for_more_episodes(client, episode):
    def count():
        client.get(episode.blog.url)
        with CaptureQueriesContext(connection) as queries:
            get(client, episode.blog.url)
        return len(queries)

    before = count()
    for number in range(3):
        devdata.create_episode(
            blog=episode.blog,
            num=number + 2,
            body=json.dumps(devdata.create_python_body()),
            podcast_audio=episode.podcast_audio,
        )
    assert count() <= before + 1


def test_subscribe_page_has_copyable_feeds(client, episode):
    html = get(client, reverse("cast:feed_detail", args=[episode.blog.slug]))
    addresses = re.findall(r'<input[^>]*type="text"[^>]*value="([^"]*)"', html)
    assert len(addresses) == 2
    assert all(address.startswith("http://testserver/") for address in addresses)
    assert "https://podcasts.apple.com/" in html


def test_the_mobile_of_the_subscribe_page_leads_to_each_way(client, episode):
    html = get(client, reverse("cast:feed_detail", args=[episode.blog.slug]))
    nav = one(r'<nav class="sv-archive sv-archive--ways".*?</nav>', html)
    leaves = dict(re.findall(r'<a class="(?:\w)" href="#(\w+)" aria-label="([^"]+)"', nav))
    assert {"app", "feed", "reader"} <= set(leaves)
    assert leaves["reader"] == "In a feed reader"
    assert leaves["follow"] == "Social: Follow us"
    for address in leaves:
        assert html.count(f'<h2 id="{address}" class="sv-section') == 1
    # The first way stands beside the mobile, all others below.
    header = one(r'<header class="sv-intro.*?</header>', html)
    assert re.findall(r'<h2 id="(\w+)"', header) == ["app"]


def test_a_blog_hidden_from_search_engines_says_so(client, episode):
    blog = episode.blog
    blog.noindex = True
    blog.save()
    assert 'content="noindex, nofollow"' in get(client, blog.url)
    assert 'content="noindex, nofollow"' in get(client, episode.url)


def test_comments_are_rendered_and_styled_by_the_theme(client, episode):
    html = get(client, episode.url)
    assert "js-comments-form" in html
    assert "fluent_comments/js/ajaxcomments.js" in html
    assert "ajaxcomments.css" not in html


def test_the_theme_can_be_changed_and_a_preview_kept(client, podcast):
    html = get(client, podcast.url)
    form = one(r'<form class="sv-theme".*?</form>', html)
    assert "Change" in form
    assert '<option value="svelte" selected>' in form

    podcast.template_base_dir = "plain"
    podcast.save()
    preview = get(client, podcast.url, theme=THEME, search="a")
    form = one(r'<form class="sv-theme".*?</form>', preview)
    assert "Keep this theme" in form
    assert f'name="next" value="{podcast.url}?search=a"' in form
    assert f'href="{podcast.url}?theme=svelte"' in preview


def test_a_preview_stays_in_the_theme(client, episode):
    """Every link of these pages to another page of the site keeps the theme, except feeds and the switch."""
    blog = episode.blog
    blog.template_base_dir = "plain"
    blog.save()
    second = Podcast(title="Second", slug="second", owner=blog.owner)
    blog.get_parent().add_child(instance=second)
    transcript = reverse("cast:episode-transcript", args=[blog.slug, episode.slug])
    for url in (blog.url, episode.url, transcript):
        html = get(client, url, theme=THEME)
        links = [unescape(link) for link in re.findall(r'<a [^>]*href="([^"]*)"', html)]
        pages = [link for link in links if link.startswith(("/", "http://testserver", "?"))]
        assert len(pages) > 3
        assert [link for link in pages if "theme=svelte" not in link] == []
    assert f"{episode.url}?theme=svelte&t=1" in links
    assert f"{second.url}?theme=svelte" in get(client, blog.url, theme=THEME)
    assert f'href="http://testserver{transcript}?theme=svelte"' in get(client, episode.url, theme=THEME)


def test_links_in_a_text_keep_the_previewed_theme(rf):
    text = '<a class="x" href="/a/?b=1&amp;c=2#d">1</a><a href="https://example.com/?a=1&amp;b">2</a><a name="n">3</a>'
    template = Template("{% load cast_svelte_tags %}{% svelte_body %}" + text + "{% endsvelte_body %}")
    assert template.render(Context({"request": rf.get("/")})) == text
    preview = template.render(Context({"request": rf.get("/", {"theme": THEME})}))
    assert preview == text.replace("c=2#d", "c=2&amp;theme=svelte#d")


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("/show/", "/show/?theme=svelte"),
        ("/show/?a=b#c", "/show/?a=b&theme=svelte#c"),
        ("http://testserver/show/", "http://testserver/show/?theme=svelte"),
        ("https://example.com/show/", "https://example.com/show/"),
        ("//example.com/", "//example.com/"),
        ("/show/?theme=vue", "/show/?theme=vue"),
        ("mailto:a@example.com", "mailto:a@example.com"),
        ("#text", "#text"),
        ("", ""),
    ],
)
def test_only_links_of_this_site_keep_the_theme(rf, link, expected):
    assert svelte_link({"request": rf.get("/", {"theme": THEME})}, link) == expected
    assert svelte_link({"request": rf.get("/")}, link) == link


@pytest.mark.parametrize("name", ["400", "403", "403_csrf", "404", "500"])
def test_error_pages_need_no_context(name):
    html = render_to_string(f"cast/svelte/{name}.html")
    assert one(r"<h1>(.*?)</h1>", html) == one(r"<title>(.*?)</title>", html)
    assert "noindex" in html


def test_the_one_inline_script_matches_the_published_hash(client, podcast):
    import base64
    import hashlib

    html = get(client, podcast.url)
    script = one(r"<script data-sv-script>(.*?)</script>", html)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert COLOR_SCHEME_SCRIPT_HASH == f"'sha256-{digest}'"


@pytest.mark.parametrize(("language", "button"), [("de", "Abonnieren"), ("en", "Subscribe")])
def test_the_newsletter_form_names_its_language(client, episode, language, button):
    newsletter = pytest.importorskip("cast.models.newsletter")
    feeds = reverse("cast:feed_detail", args=[episode.blog.slug])
    assert "cast-newsletter-form" not in get(client, feeds)
    settings = newsletter.NewsletterSettings.for_site(episode.blog.get_site())
    settings.enabled, settings.language = True, language
    settings.save()

    form = one(r'<div lang="(\w+)">\s*(<form class="cast-newsletter-form".*?</form>)', get(client, feeds))
    assert form[0] == language and button in form[1]


@pytest.mark.parametrize(
    ("value", "is_safe"),
    [
        ("https://example.com/@me", True),
        ("/contact/", True),
        ("//example.com/", False),
        ("javascript:alert(1)", False),
        ("https:///path", False),
        ("https://[broken/", False),
        ("https://example.com/a b", False),
        ("/\\example.com", False),
        ("mailto:a@example.com", False),
        (None, False),
    ],
)
def test_only_safe_addresses_become_links(value, is_safe):
    assert safe_link(value) == (value if is_safe else "")
    assert safe_link("mailto:a@example.com", allow_mailto=True) == "mailto:a@example.com"


def test_newsletter_pages_are_never_indexed():
    html = render_to_string("cast/svelte/newsletter/base.html")
    assert 'content="noindex, nofollow"' in html


def test_a_written_post_with_audio_plays_from_list_and_page(client, episode):
    post = Post(title="A note", slug="note", owner=episode.owner, body=episode.body.raw_data and episode.body)
    episode.blog.add_child(instance=post)
    assert not Episode.objects.filter(pk=post.pk).exists()
    assert get(client, episode.blog.url).count('data-sv-play="') == 2
    assert get(client, post.url).count('data-sv-player="') == 1


def test_german_pages(client, episode, settings):
    settings.LANGUAGE_CODE = "de"
    with translation.override("de"):
        html = get(client, episode.url)
    assert '<html lang="de"' in html
    assert "Kapitel" in html
    texts = json.loads(one(r'<script id="sv-texts"[^>]*>(.*?)</script>', html))
    assert texts["Follow playback"]
    with translation.override("de"):
        assert "„Überblick“</a>" in get(client, episode.blog.url, search="Überblick")


def test_a_bonus_track_in_the_text_keeps_its_own_player(client, episode):
    bonus = Audio(user=episode.owner, title="Bonus", mp3=devdata.create_mp3_file())
    bonus.save(duration=False, cache_file_sizes=False)
    devdata.create_transcript(audio=bonus, podlove={"transcripts": []})
    ChapterMark.objects.create(audio=bonus, start="00:01:21", title="Bonus chapter")
    body = devdata.add_audio_to_body(body=devdata.create_python_body(), audio=bonus)
    episode.body = json.dumps(devdata.add_audio_to_body(body=body, audio=episode.podcast_audio))
    episode.save()

    for url in (episode.blog.url, episode.url):
        html = get(client, url)
        assert html.count(f'data-sv-player="{bonus.pk}"') == 1
        assert html.count(f'id="sv-audio-{episode.podcast_audio_id}"') == 1
        # Links to its moments name it, those of the episode need no name.
        assert f'<a href="?t=81&amp;audio={bonus.pk}" data-sv-seek="81">' in html
        for audio, is_extra in ((bonus, True), (episode.podcast_audio, False)):
            payload = json.loads(one(rf'<script id="sv-audio-{audio.pk}"[^>]*>(.*?)</script>', html))
            assert payload["isExtra"] is is_extra
    # Only the episode has a page for its transcript.
    page_url = reverse("cast:episode-transcript", args=[episode.blog.slug, episode.slug])
    assert get(client, episode.url).count(page_url) == 1


def test_the_mobile_of_a_post_leads_to_its_sections(client, episode):
    text = "<p>Start</p><h3>What was hard</h3><p>A lot</p><h3>Comments</h3><p>Few</p>"
    body = [{"type": "overview", "value": [{"type": "paragraph", "value": text}]}]
    post = Post(title="A note", slug="a-note", owner=episode.owner, body=json.dumps(body))
    episode.blog.add_child(instance=post)

    html = get(client, post.url)
    nav = one(r'<nav class="sv-post__mobile".*?</nav>', html)
    links = re.findall(r'<a class="(\w)" href="#([^"]+)" aria-label="([^"]+)"', nav)
    assert {(address, name) for _, address, name in links} == {
        ("sv-text", "Beginning"),
        ("what-was-hard", "1 What was hard"),
        ("comments-2", "2 Comments"),
    }
    for color, address, _ in links:
        if address != "sv-text":
            assert f'<h2 id="{address}" class="sv-section {color}">' in html
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert len(ids) == len(set(ids))


def test_the_months_are_a_calendar(client, episode):
    for month in (5, 5, 5, 5, 8):
        day = datetime(2020, month, 4, tzinfo=UTC)
        slug = f"note-{Post.objects.count()}"
        episode.blog.add_child(instance=Post(title="Note", slug=slug, owner=episode.owner, visible_date=day))

    html = get(client, episode.blog.url, date_after="2020-01-01", date_before="2020-12-31")
    table = one(r'<table class="sv-calendar">.*?</table>', html)
    assert table.count("<abbr") == 12
    row = one(r'<tr class="\w">.*?</tr>', table)
    cells = re.findall(r"<td>(.*?)</td>", row)
    assert [number for number, cell in enumerate(cells, 1) if cell] == [5, 8]
    assert 'class="s5"' in cells[4] and 'aria-label="May 2020: 4"' in cells[4]
    assert 'class="s3"' in cells[7]
    assert '<span class="sv-active__count">5 episodes</span>' in html
    assert "sv-intro--results" in html


def test_the_head_is_small_where_the_reader_came_for_the_posts(client, episode, settings):
    """On a phone, the second page began with the same full screen as the first one."""
    settings.POST_LIST_PAGINATION = 1
    episode.blog.add_child(
        instance=Post(title="Note", slug="note", owner=episode.owner, visible_date=datetime(2020, 5, 4, tzinfo=UTC))
    )
    url = episode.blog.url
    assert "sv-intro--results" not in get(client, url)
    assert "sv-intro--results" not in get(client, url, page=1)
    assert "sv-intro--results" in get(client, url, page=2)
    assert "sv-intro--results" in get(client, url, o="visible_date")


def test_the_archive_mobile_leads_to_a_year_and_then_to_its_months(client, episode):
    older = Post(title="Old note", slug="old", owner=episode.owner, visible_date=datetime(2020, 5, 4, tzinfo=UTC))
    episode.blog.add_child(instance=older)

    html = get(client, episode.blog.url)
    archive = one(r'<nav class="sv-archive".*?</nav>', html)
    assert 'aria-label="2020 (1)"' in archive
    assert "?date_after=2020-01-01&amp;date_before=2020-12-31" in archive

    year = get(client, episode.blog.url, date_after="2020-01-01", date_before="2020-12-31")
    assert "Old note" in year and episode.title not in one(r'<div class="sv-entries">(.*?)</main>', year)
    assert re.search(r"Remove: </span>2020</a>", year)
    assert 'aria-label="May (1)"' in one(r'<nav class="sv-archive".*?</nav>', year)


def test_the_leaves_of_an_episode_play_its_chapters(client, episode):
    mobile = one(r'<div class="sv-player__mobile".*?</div>', get(client, episode.url))
    assert re.findall(r'data-sv-seek="(\d+)"', mobile) == ["0", "70"]
    assert 'aria-hidden="true"' in mobile


def test_chapters_share_number_color_and_moment_with_their_leaves(client, episode):
    ChapterMark.objects.filter(title="Second chapter").update(start="00:20:34.567")
    html = get(client, episode.url)

    leaves = {
        seek: (color, number)
        for color, seek, number in re.findall(
            r'<a class="(\w)"[^>]*data-sv-seek="([\d.]+)"><title>.*?</title>.*?<text[^>]*>(\d+)</text>', html
        )
    }
    chapters = re.findall(r'<li class="(\w)"><a href="[^"]*" data-sv-seek="([\d.]+)">', html)
    assert len(chapters) == 2
    # The script finds the leaf of a chapter by this text.
    assert leaves == {seek: (color, str(n)) for n, (color, seek) in enumerate(chapters, 1)}


def test_list_names_the_people_of_an_episode_and_shows_the_cover(client, episode):
    names = ["Mara", "Tobias"]
    for order, name in enumerate(names):
        contributor = Contributor.objects.create(display_name=name, slug=name.lower())
        EpisodeContributor.objects.create(episode=episode, contributor=contributor, sort_order=order)
    hidden = Contributor.objects.create(display_name="Nobody", slug="nobody", visible=False)
    EpisodeContributor.objects.create(episode=episode, contributor=hidden, sort_order=2)
    image = Image.objects.create(title="Cover", file=get_test_image_file(size=(1500, 1500)))
    blog = episode.blog
    blog.cover_image, blog.cover_alt_text = image, "Two microphones"
    blog.save()

    html = get(client, blog.url)

    assert "<span>Mara, Tobias</span>" in html
    cover = one(r'<p class="sv-cover">(.*?)</p>', html)
    assert 'alt="Two microphones" width="512" height="512"' in cover and ".webp" in cover


class StorageError(Exception):
    """Like the errors of botocore, no ``OSError``."""


@pytest.mark.parametrize("error", [FileNotFoundError, StorageError])
def test_the_list_works_while_its_cover_cannot_be_made(client, podcast, monkeypatch, error):
    def fail(*args, **kwargs):
        raise error("no answer")

    cache.clear()  # It knows renditions by the number of the image, which other tests use too.
    podcast.cover_image = Image.objects.create(title="Cover", file=get_test_image_file())
    podcast.save()
    with monkeypatch.context() as storage:
        storage.setattr(podcast.cover_image.file.storage.__class__, "_open", fail)
        assert "sv-cover" not in get(client, podcast.url)

    cache.clear()  # django-cast waits ten minutes before it tries again.
    assert "sv-cover" in get(client, podcast.url)


def add_photo_and_video(post):
    """Let the text begin with a photo, followed by a video whose poster is a photo."""
    image = Image.objects.create(title="Photo", file=get_test_image_file(size=(1500, 1000)))
    video = Video(user=post.owner, title="Video", original=SimpleUploadedFile("video.mp4", b"video"))
    video.poster = get_test_image_file("poster.png", size=(3000, 2000))
    video.save(poster=False)
    blocks = [{"type": "image", "value": image.pk}, {"type": "video", "value": video.pk}]
    post.body = json.dumps([{"type": "overview", "value": blocks}])
    return video


@pytest.mark.urls("tests.picture_urls")
def test_a_post_shows_small_pictures_from_the_site(client, episode):
    pytest.importorskip("cast.page_pictures")
    post = Post(title="A note", slug="note", owner=episode.owner)
    video = add_photo_and_video(post)
    episode.blog.add_child(instance=post)
    add_photo_and_video(episode)
    episode.save()

    html = get(client, post.url)
    small = one(r'<source media="\(max-width: 480px\)" srcset="(/pictures/picture/[^"]*)" type="image/webp">', html)
    assert client.get(small)["Content-Type"] == "image/webp"
    poster = one(r'poster="(/pictures/poster/[^"]*)"', html)
    assert client.get(poster)["Content-Type"] == "image/webp"
    assert 'width="3000" height="2000"' in one(r"<video ([^>]*)>", html)  # keeps the place until the poster is there

    # The player leads the page of an episode, so its first image is not the first thing on a phone.
    html = get(client, episode.url)
    assert len(re.findall(r'poster="/pictures/poster/', html)) == 1
    assert "max-width: 480px" not in html

    feed = client.get(reverse("cast:latest_entries_feed", args=[episode.blog.slug])).content.decode()
    for other in (get(client, episode.blog.url), feed):
        assert video.poster.url in other
        assert "/pictures/" not in other


def test_an_older_django_cast_keeps_the_pictures_of_the_storage(client, episode, monkeypatch):
    monkeypatch.setattr("cast_svelte.body.page_pictures", None)
    video = add_photo_and_video(episode)
    episode.save()
    assert f'poster="{video.poster.url}"' in get(client, episode.url)
