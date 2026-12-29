"""The shipped player in Chromium and WebKit: missing, damaged and interrupted audio files, and its use on a site.

CAST_RUN_BROWSER=1 uv run --with playwright pytest tests/test_player_browser.py
"""

import json
import mimetypes
import os
import re
import threading
from contextlib import contextmanager
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from cast import devdata
from cast.models import Audio
from django.contrib.staticfiles import finders

if os.environ.get("CAST_RUN_BROWSER") != "1":
    pytest.skip("Set CAST_RUN_BROWSER=1 to test the player in browsers", allow_module_level=True)

from playwright.sync_api import expect, sync_playwright

BYTES_PER_SECOND = 417 * 44100 // 1152
DURATION = 900
FAILED = "The audio could not be loaded. Check your connection and press play again."


def silence() -> bytes:
    """An MP3 file of silent frames (128 kbit/s, 44.1 kHz). WebKit loads a WAV file as a whole before it plays."""
    frame = bytes.fromhex("fffb9000").ljust(417, b"\0")
    return frame * (DURATION * 44100 // 1152)


class MediaSite(ThreadingHTTPServer):
    """Serves the page, static files and audio. WebKit only plays audio from a server that knows ranges."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.files = {"/good.mp3": silence(), "/damaged.mp3": b"damaged" * 1000}
        # Requests for these files get no answer.
        self.unreachable = {"/interrupted.mp3"}
        # The transfer of "/long.mp3" stops here until the connection breaks.
        self.pause_at = 200 * BYTES_PER_SECOND
        self.broken = threading.Event()


class Handler(BaseHTTPRequestHandler):
    server: MediaSite

    def log_message(self, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path in self.server.unreachable:
            self.close_connection = True
            return
        body = self.server.files.get(path)
        if body is None and path.startswith("/static/") and (found := finders.find(path.removeprefix("/static/"))):
            body = Path(found).read_bytes()
        requested = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        start = int(requested[1]) if requested else 0
        if body is None:
            self.send_response(404)
            body = b"missing"
        elif requested:
            end = min(int(requested[2] or len(body)), len(body) - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(body)}")
            body = body[start : end + 1]
        else:
            self.send_response(200)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            if path == "/long.mp3" and not self.server.broken.is_set():
                sent = max(0, self.server.pause_at - start)
                self.wfile.write(body[:sent])
                if len(body) > sent:
                    self.server.broken.wait(60)
            else:
                self.wfile.write(body)
        except OSError:
            pass  # The browser has read enough.


@pytest.fixture
def media_site():
    site = MediaSite()
    threading.Thread(target=site.serve_forever, daemon=True).start()
    yield site
    site.broken.set()
    site.shutdown()
    site.server_close()


def with_sources(html: str, *names: str) -> bytes:
    """The page with these audio files for each of its players."""
    sources = json.dumps([{"type": "audio/mpeg", "src": f"/{name}.mp3"} for name in names])
    changed, count = re.subn(r'"sources": \[.*?\]', lambda _: f'"sources": {sources}', html)
    assert count
    return changed.encode()


@contextmanager
def open_browser(name: str, site: MediaSite):
    with sync_playwright() as playwright:
        browser = getattr(playwright, name).launch()
        try:
            page = browser.new_page()
            page.route(lambda url: not url.startswith(site.url), lambda route: route.abort())
            page.add_init_script(
                """const NativeAudio = Audio;
                window.Audio = function () { return (window.audio = new NativeAudio()); };"""
            )
            yield page
        finally:
            browser.close()


# Django refuses the database once Playwright runs, so the pages come first.
@pytest.fixture(params=["chromium", "webkit"])
def open_episode(request, client, episode, media_site):
    """Open the page of an episode with these audio files."""
    html = client.get(episode.get_url()).content.decode()

    with open_browser(request.param, media_site) as page:

        def open_page(*names: str, query: str = ""):
            media_site.files["/episode/"] = with_sources(html, *names)
            page.goto(f"{media_site.url}/episode/{query}")
            return page

        yield open_page


@pytest.fixture(params=["chromium", "webkit"])
def site_page(request, client, episode, media_site):
    """A browser on a copy of the site: the list, and an episode with a further audio in its text."""
    extra = Audio(user=episode.owner, title="Bonus", mp3=devdata.create_mp3_file())
    extra.save(duration=False, cache_file_sizes=False)
    episode.body = json.dumps(devdata.add_audio_to_body(body=devdata.create_python_body(), audio=extra))
    episode.save()
    Audio.objects.update(duration=timedelta(seconds=DURATION))
    for path in (episode.blog.get_url(), episode.get_url()):
        html = client.get(path).content.decode().replace("http://testserver", media_site.url)
        media_site.files[path] = with_sources(html, "good")
    suggestions = [{"id": 1, "title": "Fractions", "url": episode.get_url(), "visible_date": "2026-01-02T10:00:00Z"}]
    answer = json.dumps({"suggestions": suggestions})

    with open_browser(request.param, media_site) as page:
        page.route(
            "**/search-suggestions/**", lambda route: route.fulfill(body=answer, content_type="application/json")
        )
        page.site = SimpleNamespace(
            url=media_site.url, list=episode.blog.get_url(), episode=episode.get_url(), extra=extra.pk
        )
        yield page


def press(page, label: str) -> None:
    page.locator(".sv-player").get_by_role("button", name=re.compile(f"^{label} ")).click()


def expect_failure(page) -> None:
    expect(page.locator(".sv-player__status")).to_contain_text(FAILED, timeout=30000)
    expect(page.locator(".sv-player__controls .sv-play")).to_have_attribute("aria-label", re.compile("^Play "))


def expect_playback(page, *, after: float = 0) -> None:
    page.wait_for_function("after => window.audio.currentTime > after && !audio.paused", arg=after, timeout=30000)
    expect(page.locator(".sv-player__status")).not_to_contain_text(FAILED)
    expect(page.locator(".sv-player__controls .sv-play")).to_have_attribute("aria-label", re.compile("^Pause "))


@pytest.mark.parametrize("names", [["missing"], ["damaged"], ["interrupted"], ["damaged", "missing"]])
def test_player_says_that_no_file_works_and_tries_again(open_episode, media_site, names):
    page = open_episode(*names, query="?t=7")
    press(page, "Play")
    expect_failure(page)

    # The file is back: the message promises that another try helps.
    media_site.files[f"/{names[-1]}.mp3"] = media_site.files["/good.mp3"]
    media_site.unreachable.clear()
    press(page, "Play")
    expect_playback(page, after=7)


@pytest.mark.parametrize("broken", ["missing", "damaged", "interrupted"])
@pytest.mark.parametrize("query", ["", "?t=7"])
def test_player_goes_on_with_the_second_file(open_episode, broken, query):
    page = open_episode(broken, "good", query=query)
    press(page, "Play")
    expect_playback(page, after=7 if query else 0)
    assert page.evaluate("audio.currentTime") < 12
    press(page, "Pause")
    expect(page.locator(".sv-player__controls .sv-play")).to_have_attribute("aria-label", re.compile("^Play "))


@pytest.mark.parametrize("skip", [False, True])
def test_player_continues_after_the_connection_broke(open_episode, media_site, skip):
    media_site.files["/long.mp3"] = media_site.files["/good.mp3"]
    page = open_episode("long", "good", query="?t=190")
    press(page, "Play")
    expect_playback(page, after=190)
    del media_site.files["/long.mp3"]  # without any answer Chromium would try for half a minute
    media_site.broken.set()
    expect_failure(page)

    media_site.files["/long.mp3"] = media_site.files["/good.mp3"]
    if skip:
        press(page, "Forward")
    press(page, "Play")
    expect_playback(page, after=220 if skip else 190.5)
    assert page.evaluate("audio.currentTime") < (235 if skip else 205)
    assert page.evaluate("audio.src").endswith("/long.mp3")


def test_the_title_in_the_bar_leads_back_to_the_player_and_keeps_a_comment(site_page):
    page = site_page
    page.goto(page.site.url + page.site.episode)
    page.locator(".sv-player").first.get_by_role("button", name=re.compile("^Play ")).click()
    page.wait_for_function("window.audio.currentTime > 0", timeout=30000)
    entries = page.evaluate("history.length")
    comment = page.locator("#comments textarea").first
    comment.click()
    comment.fill("A draft")
    page.locator(".sv-bar__title").click()

    expect(page.locator(".sv-player .sv-play").first).to_be_focused()
    expect(page.locator(".sv-player__controls").first).to_be_in_viewport(ratio=1)
    expect(page.locator(".sv-bar")).to_have_count(0)
    expect(comment).to_have_value("A draft")
    assert page.evaluate("history.length") == entries
    assert not page.evaluate("audio.paused")


def test_the_title_in_the_bar_counts_more_than_a_page_on_its_way(site_page):
    page = site_page
    page.goto(page.site.url + page.site.episode)
    page.locator(".sv-player").first.get_by_role("button", name=re.compile("^Play ")).click()
    page.wait_for_function("window.audio.currentTime > 0", timeout=30000)
    comment = page.locator("#comments textarea").first
    comment.click()
    comment.fill("A draft")
    # The answer arrives when the test says so, also after the request was given up.
    page.evaluate(
        """() => {
            const answered = new Promise((resolve) => (window.answer = resolve));
            window.fetch = async () => {
                await answered;
                return new Response(document.documentElement.outerHTML, { headers: { "Content-Type": "text/html" } });
            };
        }"""
    )
    page.locator(f"#sv-header a[href*='{page.site.list}']").first.evaluate("link => link.click()")
    expect(page.locator("#sv-main")).to_have_attribute("aria-busy", "true")
    page.locator(".sv-bar__title").click()
    expect(page.locator("#sv-main")).to_have_attribute("aria-busy", "false")
    page.evaluate("window.answer()")
    page.wait_for_timeout(500)

    expect(page.locator(".sv-player .sv-play").first).to_be_focused()
    expect(comment).to_have_value("A draft")
    assert page.url == page.site.url + page.site.episode
    assert not page.evaluate("audio.paused")


def test_playback_goes_on_during_a_search(site_page):
    page = site_page
    page.goto(page.site.url + page.site.list)
    page.locator("[data-sv-play]").first.click()
    page.wait_for_function("window.audio.currentTime > 0", timeout=30000)
    page.evaluate("window.isSamePage = true")
    page.locator("#sv-search").fill("nothing & more")
    page.keyboard.press("Enter")

    page.wait_for_url("**/?search=nothing+%26+more")
    before = page.evaluate("audio.currentTime")
    page.wait_for_function("before => window.isSamePage && !audio.paused && audio.currentTime > before", arg=before)


def test_a_link_to_a_moment_of_a_further_audio_opens_that_one(site_page):
    page = site_page
    page.add_init_script("navigator.clipboard.writeText = async (text) => { window.copied = text; };")
    page.goto(page.site.url + page.site.episode)
    main, extra = page.locator(".sv-player").all()
    slider = extra.locator("input[type=range]")
    slider.fill("81")
    slider.dispatch_event("change")
    page.wait_for_function("window.audio?.currentTime > 80", timeout=30000)
    extra.get_by_role("button", name=re.compile("^Pause ")).click()
    extra.get_by_role("button", name="Copy link to this moment").click()
    link = page.evaluate("window.copied")
    assert re.fullmatch(rf"{re.escape(page.site.url + page.site.episode)}\?t=8\d&audio={page.site.extra}", link)

    page.evaluate("localStorage.clear()")
    page.goto("about:blank")
    page.goto(link)
    expect(extra.locator(".sv-player__times span").first).to_have_text(re.compile(r"1:2\d"))
    expect(main.locator(".sv-player__times span").first).to_have_text("0:00")


def test_a_shared_start_names_the_further_audio_and_counts_once_it_plays(site_page):
    page = site_page
    page.add_init_script("navigator.clipboard.writeText = async (text) => { window.copied = text; };")
    page.goto(page.site.url + page.site.episode)
    main, extra = page.locator(".sv-player").all()
    extra.get_by_role("button", name="Copy link to this moment").click()
    link = page.evaluate("window.copied")
    assert link == f"{page.site.url}{page.site.episode}?t=0&audio={page.site.extra}"

    remembered = {"positions": [[page.site.extra, 130]]}
    page.evaluate("saved => localStorage.setItem('cast-svelte:player', JSON.stringify(saved))", remembered)
    shown = extra.locator(".sv-player__times span").first
    page.goto("about:blank")
    page.goto(link)
    expect(shown).to_have_text("0:00")
    # Opening the link alone is no progress.
    page.goto(page.site.url + page.site.episode)
    expect(shown).to_have_text("2:10")
    page.goto(link)
    expect(shown).to_have_text("0:00")
    play = extra.locator(".sv-play")
    play.click()
    expect(play).to_have_attribute("aria-label", re.compile("^Pause "))
    play.click()
    page.goto(page.site.url + page.site.episode)
    expect(extra.get_by_role("button", name="Copy link to this moment")).to_be_visible()
    expect(shown).to_have_text(re.compile(r"0:0\d"))


def test_enter_searches_after_the_text_of_a_suggestion_was_shortened(site_page):
    page = site_page
    page.goto(page.site.url + page.site.list)
    field = page.locator("#sv-search")
    field.focus()
    expect(field).to_have_role("combobox")
    field.press_sequentially("ra")
    expect(field).to_have_attribute("aria-expanded", "true")
    field.press("ArrowDown")
    expect(field).to_have_attribute("aria-activedescendant", "sv-suggestions-0")
    field.press("Backspace")
    expect(field).to_have_attribute("aria-expanded", "false")
    field.press("Enter")
    page.wait_for_url("**/?search=r")


def test_a_jump_to_the_start_counts_when_the_player_is_closed(site_page):
    page = site_page
    page.goto(page.site.url + page.site.episode + "?t=130")
    main = page.locator(".sv-player").first
    main.get_by_role("button", name=re.compile("^Play ")).click()
    page.wait_for_function("window.audio.currentTime > 130", timeout=30000)
    main.get_by_role("button", name=re.compile("^Pause ")).click()
    slider = main.locator("input[type=range]")
    slider.focus()
    slider.press("Home")
    expect(main.locator(".sv-player__times span").first).to_have_text("0:00")
    page.locator("#comments").scroll_into_view_if_needed()
    page.get_by_role("button", name="Stop and close the player").click()

    page.goto(page.site.url + page.site.episode)
    expect(main.get_by_role("button", name=re.compile("^Play "))).to_be_visible()
    expect(main.get_by_role("button", name="Copy link to this moment")).to_be_visible()
    expect(main.locator(".sv-player__times span").first).to_have_text("0:00")
