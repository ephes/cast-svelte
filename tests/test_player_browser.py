"""Playback of the shipped player with missing, damaged and interrupted audio files, in Chromium and WebKit.

CAST_RUN_BROWSER=1 uv run --with playwright pytest tests/test_player_browser.py
"""

import json
import mimetypes
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest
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


# Django refuses the database once Playwright runs, so the page of the episode comes first.
@pytest.fixture(params=["chromium", "webkit"])
def open_episode(request, client, episode, media_site):
    """Open the page of an episode with these audio files."""
    html = client.get(episode.get_url()).content.decode()

    def open_page(*names: str, query: str = ""):
        sources = json.dumps([{"type": "audio/mpeg", "src": f"/{name}.mp3"} for name in names])
        changed, count = re.subn(r'"sources": \[.*?\]', lambda _: f'"sources": {sources}', html)
        assert count == 1
        media_site.files["/episode/"] = changed.encode()
        page.goto(f"{media_site.url}/episode/{query}")
        return page

    with sync_playwright() as playwright:
        browser = getattr(playwright, request.param).launch()
        try:
            page = browser.new_page()
            page.route(lambda url: not url.startswith(media_site.url), lambda route: route.abort())
            page.add_init_script(
                """const NativeAudio = Audio;
                window.Audio = function () { return (window.audio = new NativeAudio()); };"""
            )
            yield open_page
        finally:
            browser.close()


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
