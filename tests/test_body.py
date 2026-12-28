from types import SimpleNamespace

from django.template.loader import render_to_string

from cast_svelte.body import load_images, mark_sections, place_small_pictures, prepare_body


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


def test_only_a_visible_first_image_loads_at_once():
    html = '<p>Text</p><img src="a.jpg" sizes="100vw" loading="lazy"><img src="b.jpg">'
    first, second = body(html, first_image_is_visible=True).split("<img")[1:]
    assert 'fetchpriority="high"' in first and "lazy" not in first and "42rem" in first
    assert 'loading="lazy"' in second
    assert "fetchpriority" not in body(f"<p>{'word ' * 100}</p>{html}", first_image_is_visible=True)


def test_a_link_around_an_image_without_a_description_gets_a_name():
    assert 'aria-label="Open the image"' in body('<a href="a.jpg"><img src="a.jpg" alt=""></a>')
    assert "aria-label" not in body('<a href="a.jpg"><img src="a.jpg" alt="A cat"></a>')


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
