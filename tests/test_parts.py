from types import SimpleNamespace

from cast_svelte.parts import chapter_parts, rendered_parts, text_parts


def body(*blocks):
    return SimpleNamespace(raw_data=[{"type": "overview", "value": [{"type": k, "value": v} for k, v in blocks]}])


def test_chapters_last_until_the_next_one():
    chapters = [{"start": 60, "title": "B"}, {"start": 0, "title": "A"}]
    assert [tuple(part) for part in chapter_parts(chapters, 200)] == [(60, "A", 0, 1), (140, "B", 60, 2)]


def test_chapters_without_a_known_duration_still_have_a_last_one():
    assert chapter_parts([{"start": 0, "title": "A"}, {"start": 60, "title": "B"}], None)[-1].length == 30
    assert chapter_parts([{"start": 0, "title": "A"}], None)[0].length == 1
    assert [part.length for part in chapter_parts([], 90)] == [90]


def test_sections_of_a_post_have_the_length_of_their_text():
    parts = text_parts(
        body(
            ("paragraph", "<p>One two</p><h2>First</h2><p>three</p>"),
            ("image", 5),
            ("heading", "Next"),
            ("code", {"source": "a b c"}),
        )
    )
    assert [(part.title, part.length) for part in parts] == [("", 2), ("First", 41), ("Next", 3)]


def test_a_post_without_sections_consists_of_its_paragraphs():
    assert [part.length for part in text_parts(body(("paragraph", "<p>a b</p><p>c</p>")))] == [2, 1]
    assert len(text_parts(body())) == len(text_parts(None)) == 1


def test_smaller_headings_belong_to_their_section():
    text = "<p>a</p><h2>One</h2><p>b</p><h3>Small</h3><p>c d</p><h2>Empty</h2><h2>Last</h2><p>e</p>"
    expected = [("", 1, 0), ("One", 3, 1), ("Empty", 1, 2), ("Last", 1, 3)]
    assert [(p.title, p.length, p.number) for p in text_parts(body(("paragraph", text)))] == expected
    assert [(p.title, p.length, p.number) for p in rendered_parts(text)] == expected


def test_rendered_text_counts_pictures_but_no_scripts():
    parts = rendered_parts("<p>a <img src='x'></p><script>one two three</script><h2>Q &amp; A</h2><p>b</p>")
    assert [(part.title, part.length) for part in parts] == [("", 41), ("Q & A", 1)]
    assert [part.length for part in rendered_parts("<p>a b</p><p>c</p>")] == [2, 1]
