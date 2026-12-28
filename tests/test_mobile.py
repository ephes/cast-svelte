import math
import re

from cast_svelte.mobile import SHAPES, Leaf, _Arm, _arrange, _Piece, mobile, shapes


def test_every_arm_is_in_balance():
    """The torques left and right of each pivot are the same within one percent."""
    from cast_svelte.mobile import WIRE

    def check(arm):
        if isinstance(arm, _Piece):
            return 0
        left, right = arm.children
        lever_left = arm.a - (left.center()[0] if isinstance(left, _Piece) else 0)
        lever_right = arm.b + (right.center()[0] if isinstance(right, _Piece) else 0)
        torque = left.weight * lever_left + WIRE * arm.a**2 / 2 - right.weight * lever_right - WIRE * arm.b**2 / 2
        assert abs(torque) / (arm.weight * (arm.a + arm.b)) < 0.01
        return 1 + check(left) + check(right)

    weights = [5, 12, 7, 20, 3, 9, 14, 6, 11, 13]
    root = _arrange([weight / 100 for weight in weights], [(0.0, 0.0)] * 10, 3, 1.25)
    assert isinstance(root, _Arm)
    assert check(root) == 9


def test_a_small_mobile_is_decoration_with_a_leaf_for_each_part():
    svg = mobile([Leaf(60), Leaf(120), Leaf(30)], element_id="x")
    assert 'aria-hidden="true"' in svg and "<a " not in svg
    assert svg.count('href="#sv') == 3
    assert svg == mobile([Leaf(60), Leaf(120), Leaf(30)], element_id="x")


def test_a_large_mobile_links_and_escapes():
    svg = mobile(
        [Leaf(3, 'A "b"', "?a=1&b=2", "2024"), Leaf(5, "C", "?c", "2025", True)], name="Archive <1>", large=True
    )
    assert 'href="?a=1&amp;b=2" aria-label="A &quot;b&quot;"' in svg
    assert 'role="group" aria-label="Archive &lt;1&gt;"' in svg
    assert re.findall(r"<text[^>]*>(\d+)</text>", svg) == ["2024", "2025"]
    assert re.search(r'class="[a-e] z" href="\?c"', svg)


def test_unusual_parts():
    assert mobile([]).count('href="#sv') == 1
    assert mobile([Leaf(0), Leaf(1)]).count('href="#sv') == 1
    assert mobile([Leaf(1)] * 300, limit=24).count('href="#sv') == 24
    assert shapes().count('<path id="sv') == len(SHAPES) + 1


def test_no_leaf_or_label_leaves_the_drawing():
    """Checked on the finished SVG, with the points of each shape at its place."""
    import random

    from cast_svelte.mobile import _OUTLINES

    chance = random.Random(1)
    archives = [[28, 10, 17, 24, 44, 12]] + [[chance.randint(1, 66) for _ in range(n % 14 + 1)] for n in range(150)]
    for counts in archives:
        leaves = [Leaf(count, "", "", str(2000 + n)) for n, count in enumerate(counts)]
        svg = mobile(leaves, 620, element_id="m", name="x", large=True, limit=0)
        left, top, width, height = map(int, re.search(r'viewBox="([^"]*)"', svg)[1].split())
        origin = [(0.0, 0.0)]
        for tag, attributes in re.findall(r"<(/?g|use|text)([^>]*)>", svg):
            moved = re.search(r"translate\((-?\d+)[ ]?(-?\d+)\)", attributes)
            dx, dy = (float(moved[1]), float(moved[2])) if moved else (0.0, 0.0)
            x, y = origin[-1][0] + dx, origin[-1][1] + dy
            if tag == "g":
                origin.append((x, y))
            elif tag == "/g":
                origin.pop()
            elif tag == "text":
                at = re.search(r'x="(-?\d+)" y="(-?\d+)"', attributes)
                assert top <= y + int(at[2]) + 9 <= top + height + 1, counts
                assert left - 1 <= x + int(at[1]) - 19 and x + int(at[1]) + 19 <= left + width + 1, counts
            elif shape := re.search(r"#sv(\d)", attributes):
                angle = math.radians(int(re.search(r"rotate\((\d+)\)", attributes)[1]))
                size, mirror = re.search(r"scale\((\d*\.?\d+)( -)?", attributes).groups()
                for px, py in _OUTLINES[int(shape[1])]:
                    px, py = px * 10 * float(size), py * 10 * float(size) * (-1 if mirror else 1)
                    across, down = (
                        px * math.cos(angle) - py * math.sin(angle),
                        px * math.sin(angle) + py * math.cos(angle),
                    )
                    assert left - 1 <= x + across <= left + width + 1, counts
                    assert y + down <= top + height + 1, counts
