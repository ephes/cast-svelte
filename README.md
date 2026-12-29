# cast-svelte

A theme for [django-cast](https://github.com/ephes/django-cast), the blog and podcast app for Django and Wagtail.

Django renders every page completely: lists, posts, episodes, chapters, transcripts, filters and comments are in the
HTML and work without JavaScript. Svelte 5 adds only what needs a script: the audio player, the transcript that follows
playback, the picture view and the suggestions of the search field. The overview of a blog loads 4 KB of script, a post
whose mobile follows the reader 24 KB, an episode 40 KB. There is no Node service on the server.

Every post hangs on the wall as a mobile. Each leaf is a chapter of the episode or a section of the text, as large as it
is long, and the arms are balanced by its weight. The mobile at the top is the archive, with a leaf for each year.
Django draws the mobiles as small SVGs. Springs of Svelte make them move: a leaf swings when it is touched, and during
playback the mobile leans with the running chapter. In a written post the mobile is the table of contents: its leaves lead
to the sections, and it leans towards the one being read.

## What it has

- Blog and podcast overviews with search, categories, tags, months and order as plain links
- Posts with images, galleries, code and video; episodes with player, chapters, transcript and contributors
- An episode keeps playing while the reader moves through the site or searches it
- Links to a moment (`?t=754`, `?t=12:34`), also of a further audio in the text (`?t=754&audio=8`)
- Playback speed, remembered positions, media keys and lock screen
- A page to subscribe: podcast apps, feeds, newsletter
- Comments of django-cast, including replies, editing and the moderation notice
- Light, dark or the device's setting; the choice is shared with django-cast's other themes
- English and German
- Fonts and scripts come from your own server

## Installation

Install the package and add the apps:

```sh
pip install "cast-svelte @ git+https://github.com/ephes/cast-svelte"
```

```python
INSTALLED_APPS = [
    # …
    "cast_svelte.apps.CastSvelteConfig",
    "django_vite",
]

CAST_CUSTOM_THEMES = [("svelte", "Svelte")]

DJANGO_VITE = {
    "cast_svelte": {
        "dev_mode": False,
        "static_url_prefix": "cast_svelte/",
        "manifest_path": STATIC_ROOT / "cast_svelte" / "manifest.json",
    },
}
```

Run `collectstatic` and select "Svelte" in the Wagtail settings (Template base directory), for one blog in its page
settings, or look at any page with `?theme=svelte` first. The bundle is part of the package, so no Node.js is needed.

### Small pictures from your own site

The poster of a video can be a photo of several megabytes, and pictures on another host, such as a CDN, wait for a
connection of their own. With django-cast 0.2.71 or later, include these addresses in your `urls.py`, above
those of Wagtail:

```python
urlpatterns = [
    path("page-pictures/", include("cast.picture_urls")),
    # …
]
```

The page of a post then takes small copies of its posters from your site, and phones also the picture its text begins
with. Without this line, the pictures come from the storage.

### Content-Security-Policy

One inline script applies a saved light or dark choice before the first paint. Allow it by its hash:

```python
from cast_svelte.csp import COLOR_SCHEME_SCRIPT_HASH

SECURE_CSP = {"script-src": [CSP.SELF, COLOR_SCHEME_SCRIPT_HASH]}
```

A site that puts `csp_nonce` into the template context needs no hash.

### Adapting it

Override templates below `templates/cast/svelte/` in your project. Two of them are empty and made
for this: `_footer_links.html` for links to an imprint or a privacy page, and `_head_links.html` for the icon of the site. Plain pages of your site
can extend `cast/svelte/base.html` and fill `title` and `content`.

## Development

```sh
just install
just example-seed      # needs ffmpeg; a synthetic podcast
just example-run       # http://localhost:8000/ground-loop/
just js-dev            # Vite; start the example with CAST_SVELTE_VITE_DEV_MODE=1
just js-build          # commit the result in cast_svelte/static/cast_svelte/
just check             # lint, types, catalog and all tests
```

`just check` runs the Python tests twice: with the released django-cast of the lockfile and, through `just test-develop`,
with its current `develop` branch, which some tests need. The tests of the scripts are in `tests/js`.

`just test-browser` plays missing, damaged and interrupted audio files in Chromium and WebKit, with the built scripts, and
tries links to moments, the search and the bar during playback. It is not part of `just check`.

German texts live in `cast_svelte/locale`; `just messages` updates the catalog.

## License

BSD-3-Clause. The licenses of the fonts are next to the font files.
