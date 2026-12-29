from types import SimpleNamespace

import pytest
from django.template.loader import render_to_string
from django.utils import translation

from cast_svelte.body import load_images, mark_sections, name_frames, place_small_pictures, prepare_body


def body(html: str, **options) -> str:
    return prepare_body(html, **{"first_level": 2, "first_image_is_visible": False, **options})


def test_headings_continue_the_outline_without_gaps():
    html = '<h3 id="a">A</h3><h5>B</h5><h3>C</h3><h4 title="x > y">D</h4>'
    assert body(html) == '<h2 id="a">A</h2><h3>B</h3><h2>C</h2><h3 title="x > y">D</h3>'
    assert body("<h1>A</h1><h2>B</h2>", first_level=3) == "<h3>A</h3><h4>B</h4>"


def test_a_gallery_offers_pictures_that_are_large_enough():
    def pictures(name):
        return {"srcset": {"avif": f"{name}.avif 1w", "jpeg": f"{name}.jpg 1w"}, "src": {"jpeg": f"{name}.jpg"}}

    entry = {"image": {"thumbnail": pictures("small"), "modal": pictures("large")}}
    html = render_to_string("cast/svelte/gallery.html", {"gallery_entries": [entry]})
    assert 'srcset="small.avif 1w, large.avif 1w"' in html and 'srcset="small.jpg 1w, large.jpg 1w"' in html
    del entry["image"]["modal"]
    assert 'srcset="small.jpg 1w"' in render_to_string("cast/svelte/gallery.html", {"gallery_entries": [entry]})


def test_both_layouts_of_a_gallery_are_the_same():
    image = {"thumbnail": {"src": {"jpeg": "small.jpg"}}, "modal": {"srcset": {"avif": "large.avif 900w"}}}
    context = {"gallery_entries": [{"image": image, "caption": "A cat"}]}
    html = render_to_string("cast/svelte/gallery_htmx.html", context)
    assert "large.avif 900w" in html
    assert html.strip() == render_to_string("cast/svelte/gallery.html", context).strip()


def test_only_a_visible_first_image_loads_at_once():
    html = '<p>Text</p><img src="a.jpg" sizes="100vw" loading="lazy"><img src="b.jpg">'
    first, second = body(html, first_image_is_visible=True).split("<img")[1:]
    assert 'fetchpriority="high"' in first and "lazy" not in first and "42rem" in first
    assert 'loading="lazy"' in second
    assert "fetchpriority" not in body(f"<p>{'word ' * 100}</p>{html}", first_image_is_visible=True)


def test_videos_and_embedded_pages_load_while_scrolling():
    video, frame = (
        '<video controls poster="a.webp"><source src="a.mp4"></video>',
        '<iframe title="Map" src="https://example.com/">',
    )
    late_video, late_frame = (tag.replace(" ", ' loading="lazy" ', 1) for tag in (video, frame))
    text, image = f"<p>{'word ' * 100}</p>", '<img src="a.jpg">'
    # Only a video that the text begins with loads at once, and an image after it does not.
    assert body(video + video + image, first_image_is_visible=True).startswith(video + late_video + "<img loading")
    assert body(image + video, first_image_is_visible=True).endswith(late_video)
    assert body(text + video, first_image_is_visible=True) == text + late_video
    assert body(video) == late_video
    assert body(frame, first_image_is_visible=True) == late_frame
    # An embedded page is not counted: the image after it is still the first one.
    assert "fetchpriority" in body(frame + image, first_image_is_visible=True)
    for tag in ('<video loading="eager">', '<iframe loading="eager" title="Map" src="https://example.com/">'):
        assert body(tag) == tag


def test_a_link_around_an_image_without_a_description_gets_a_name():
    assert 'aria-label="Open the image"' in body('<a href="a.jpg"><img src="a.jpg" alt=""></a>')
    assert "aria-label" not in body('<a href="a.jpg"><img src="a.jpg" alt="A cat"></a>')


@pytest.mark.parametrize(
    ("attributes", "title"),
    [
        (' src="https://maps.example.com/a?b=1&amp;c=2"', "Embedded page from maps.example.com"),
        (' title="" src="https://example.com/"', "Embedded page from example.com"),
        (' src="/files/chart.html"', "Embedded page"),
        (' src="https://[broken/"', "Embedded page"),
        ("", "Embedded page"),
    ],
)
def test_an_embedded_page_gets_a_name(attributes, title):
    html = body(f"<iframe{attributes}></iframe>")
    assert html.count("title=") == 1 and f'title="{title}"' in html


def test_the_name_of_an_embedded_page_is_translated():
    with translation.override("de"):
        assert 'title="Eingebettete Seite von example.com"' in body('<iframe src="https://example.com/"></iframe>')


def test_a_named_embedded_page_keeps_its_name():
    for name in ('title="A map"', "aria-label='A map'", 'aria-labelledby="map"'):
        assert name_frames(f"<iframe {name}></iframe>") == f"<iframe {name}></iframe>"


def test_code_can_be_scrolled_with_the_keyboard():
    assert (
        body('<div class="highlight"><pre>x</pre></div>') == '<div class="highlight"><pre tabindex="0">x</pre></div>'
    )


def test_gallery_thumbnails_keep_their_width():
    html = (
        '<picture><source class="cast-gallery-source" srcset="a.avif" sizes="120px">'
        '<img class="cast-gallery-thumbnail" src="a.jpg" sizes="120px"></picture>'
    )
    assert load_images(html, first_image_is_visible=False).count('sizes="120px"') == 2


def test_sections_get_an_address_and_the_color_of_their_leaf():
    html = (
        '<h2>Für <b>alle</b></h2><h3>Small</h3><h2 class="big" id="own">Own</h2>'
        "<h2>Comments</h2><h2>Für alle</h2><h2>!</h2>"
    )
    marked, ids = mark_sections(html, ["a", "b", "c", "d", "e"])
    assert ids == ["fur-alle", "own", "comments-2", "fur-alle-2", "section"]
    assert '<h2 id="fur-alle" class="sv-section a">Für <b>alle</b></h2><h3>Small</h3>' in marked
    assert '<h2 id="own" class="big sv-section b">Own</h2>' in marked


def test_only_an_image_on_the_first_screen_gets_a_copy_for_phones(monkeypatch):
    pictures = SimpleNamespace(
        phone_picture=lambda page: "small.webp",
        small_posters=lambda page: {},
        place_pictures=lambda html, phone_picture, posters: f"{phone_picture}|{html}",
    )
    monkeypatch.setattr("cast_svelte.body.page_pictures", pictures)
    image = '<picture><source srcset="a.avif"><img src="a.jpg"></picture>'

    def place(html, first_image_leads=True):
        return place_small_pictures(html, None, first_image_leads=first_image_leads).split("|")[0]

    assert place(f"<p>Text</p>{image}") == "small.webp"
    assert place(f"<p>Text</p>{image}", first_image_leads=False) == ""
    assert place(f"<p>{'word ' * 100}</p>{image}") == ""
    assert place("<p>Text</p>") == ""
