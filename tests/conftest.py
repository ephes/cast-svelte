import json

import pytest
from cast import devdata
from cast.models import Audio, ChapterMark
from wagtail.models import Site

THEME = "svelte"


@pytest.fixture
def podcast(db):
    """A podcast in this theme with one episode that has audio, chapters and a transcript."""
    user = devdata.create_user(name="mara")
    podcast = devdata.create_podcast(owner=user, site=Site.objects.get(is_default_site=True))
    podcast.template_base_dir = THEME
    podcast.description = "<p>About the <b>show</b></p>"
    podcast.save()
    return podcast


@pytest.fixture
def episode(podcast):
    audio = Audio(user=podcast.owner, title="Test audio", mp3=devdata.create_mp3_file())
    audio.save(duration=False, cache_file_sizes=False)
    ChapterMark.objects.create(audio=audio, start="00:00:00", title="First chapter")
    ChapterMark.objects.create(audio=audio, start="00:01:10", title="Second chapter")
    transcripts = [
        {"start": "00:00:01.000", "start_ms": 1000, "end_ms": 3000, "text": "Hello."},
        {"start": "00:01:12.000", "start_ms": 72000, "end_ms": 75000, "text": "Second part."},
    ]
    devdata.create_transcript(audio=audio, podlove={"transcripts": transcripts})
    body = devdata.add_audio_to_body(body=devdata.create_python_body(), audio=audio)
    return devdata.create_episode(blog=podcast, body=json.dumps(body), podcast_audio=audio)
