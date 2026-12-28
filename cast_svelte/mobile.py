"""Kinetic mobiles as SVG: each part of an episode, a post or an archive is a leaf.

The same input always gives the same drawing. A page needs ``shapes()`` once,
before its first ``mobile(...)``.

How it is computed:

- The area of a leaf is the length of its part: seconds, words or a number of posts.
- The parts keep their order and read from left to right.
- Two groups hang from one arm. Its pivot is where the torques cancel out,
  computed from the centroids of the leaves and the weight of the wire itself.
  So no arm gets endlessly long when one chapter takes an hour and the next one
  half a minute.
- Each arm is a parabola with its vertex at the pivot, a single ``Q`` in the path.
- Arms are just long enough for the outlines of their groups not to touch. A
  group on a longer thread may slip below its neighbour; the arrangement that
  needs the least room wins.

The drawing has no ``style`` attributes, for sites with a strict
Content-Security-Policy. The stylesheet knows these classes within ``.sv-m``:
a to e are the colors of the leaves, z is a highlighted leaf, w an arm that
swings by itself, o a label beside its leaf.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from functools import cache, lru_cache
from html import escape
from operator import sub
from typing import NamedTuple

__all__ = ["Leaf", "leaf_colors", "mobile", "seek_value", "shapes"]


class Leaf(NamedTuple):
    """One leaf of a mobile."""

    length: float  # seconds, words or a number; decides the area
    title: str = ""  # full name: the name of the link, or a tooltip
    target: str = ""  # address; without one the leaf is no link
    text: str = ""  # short label such as a year
    active: bool = False  # highlights the leaf, such as the selected year
    start: float | None = None  # moment of an episode at which the player continues


# Shapes of the leaves: they hang from the origin and point to the right, with an area of exactly 100.
SHAPES = (
    "M0 0C2.4-4.6 9.2-7.6 14.7-5.4C18.3-3.9 15.9-.4 13.8 1.8C10.9 4.8 4.7 3.3 0 0Z",
    "M0 0C3.7-4.4 12.8-6.2 20.4-.5C14.9 3.6 5.2 4 0 0Z",
    "M0 0C2.7-.7 7.7-4.9 10.6-5.9C13.1-6.7 14.3-4.5 13.8-1.2C13.4 2.2 12.1 5.4 9.9 5.7C7.2 5.9 3 2.7 0 0Z",
    "M0 0C1.6-3.6 5.2-8.6 8.3-8.8C10.4-8.8 10.1-5.2 12-1.3C13.5 1.8 12 3.6 8.6 3.1C4.9 2.6 1.6 2.1 0 0Z",
    "M0 0C5.4-.9 8.3-5.7 13.1-5.1C17.4-4.6 18.2 1.7 14.5 4C10 6.6 5.4 1.1 0 0Z",
)

# The beam between a title and its mobile, in a field of 100 by 100. Its pivot is at 62 percent of the
# width, the long arm hangs lower, and two threads lead to the lower edge.
BEAM = "M0 100V60Q50-24 100 27.5V100"

# a ink, b vermilion, c white, d yellow, e deep green. Heavy colors prevail.
COLOR_ORDER = "abacadbeacbd"

# Measures relative to the square root of the whole leaf area.
GAP = 0.075  # distance between two groups
LINK = 0.10  # length of the vertical connecting wires
WIRE = 0.10  # weight of the wire per length
DROP = 0.25  # how far an arm falls in relation to its length
STEP = 0.05  # height of the strips in which outlines are compared
ATTEMPTS = 4  # so many arrangements are compared, the most compact one wins
FAR = 1e6


# --- Shapes as points


def _numbers(path: str) -> list[float]:
    numbers, word = [], ""
    for char in path + " ":
        if char in " MCZ-" or (char == "." and "." in word):
            if word not in ("", "-"):
                numbers.append(float(word))
            word = ""
        if char in "-.0123456789":
            word += char
    return numbers


def _points(path: str, steps: int) -> list[tuple[float, float]]:
    z = _numbers(path)
    points = [(z[0] / 10, z[1] / 10)]
    for i in range(2, len(z), 6):
        ax, ay = points[-1]
        bx, by, cx, cy, dx, dy = (w / 10 for w in z[i : i + 6])
        for k in range(1, steps + 1):
            t = k / steps
            u = 1 - t
            p, q, r, s = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
            points.append((p * ax + q * bx + r * cx + s * dx, p * ay + q * by + r * cy + s * dy))
    return points


def _centroid(points: Sequence[tuple[float, float]]) -> tuple[float, float]:
    area = sx = sy = 0.0
    for (x0, y0), (x1, y1) in zip(points, [*points[1:], points[0]], strict=True):
        k = x0 * y1 - x1 * y0
        area += k
        sx += (x0 + x1) * k
        sy += (y0 + y1) * k
    return sx / (3 * area), sy / (3 * area)


_OUTLINES = [_points(f, 6) for f in SHAPES]
_CENTROIDS = [_centroid(_points(f, 12)) for f in SHAPES]
_BANDS = 14


@cache
def _profile(shape: int, mirrored: bool, degrees: int) -> tuple[float, float, list[float], list[float]]:
    """A turned leaf of area 1: its top, the height of a band, and the left and right edge in each band."""
    c, s, m = math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), -1 if mirrored else 1
    points = [(x * c - m * y * s, x * s + m * y * c) for x, y in _OUTLINES[shape]]
    top = min(y for _, y in points)
    band = (max(y for _, y in points) - top) / _BANDS * 1.0001
    lo, hi = [FAR] * _BANDS, [-FAR] * _BANDS
    x0, y0 = points[-1]
    for x1, y1 in points:
        steps = int(abs(y1 - y0) / band) + 1
        for k in range(steps + 1):
            t = k / steps
            x, i = x0 + (x1 - x0) * t, int((y0 + (y1 - y0) * t - top) / band)
            lo[i], hi[i] = min(lo[i], x), max(hi[i], x)
        x0, y0 = x1, y1
    return top, band, lo, hi


# --- Outlines in horizontal strips


class _Outline:
    """Left and right edge in each strip, from strip ``i0`` on (0 is the height of the suspension)."""

    __slots__ = ("i0", "lo", "hi", "wide", "left", "right")

    def __init__(self, i0: int, lo: list[float], hi: list[float]) -> None:
        self.i0, self.lo, self.hi = i0, lo, hi
        self.left, self.right = min(lo), max(hi)
        # the left edge, widened by one strip upwards and downwards
        e = [FAR]
        self.wide = list(map(min, e + e + lo, e + lo + e, lo + e + e))


def _union(parts: Sequence[tuple[_Outline, float, int]]) -> _Outline:
    """Several outlines in one, each moved by (dx, strips)."""
    i0 = min(u.i0 + di for u, _, di in parts)
    n = max(u.i0 + di + len(u.lo) for u, _, di in parts) - i0
    lo, hi = [FAR] * n, [-FAR] * n
    for u, dx, di in parts:
        i = u.i0 + di - i0
        for x, y in zip(u.lo, u.hi, strict=True):
            if x + dx < lo[i]:
                lo[i] = x + dx
            if y + dx > hi[i]:
                hi[i] = y + dx
            i += 1
    return _Outline(i0, lo, hi)


def _needed(left: _Outline, dl: int, nl: int, right: _Outline, dr: int, number: int) -> float:
    """The smallest distance between two suspensions at which nothing touches.

    ``dl`` and ``dr`` are the heights of the suspensions, ``nl`` and ``nr`` the lengths of the threads, in strips.
    """
    distance = 0.0 if nl and number else -FAR
    l0, r0 = left.i0 + dl + nl, right.i0 + dr + number - 1
    l1, r1 = l0 + len(left.hi), r0 + len(right.wide)
    a, b = max(l0, r0), min(l1, r1)
    if a < b:  # group against group
        distance = max(distance, max(map(sub, left.hi[a - l0 : b - l0], right.wide[a - r0 : b - r0])))
    a, b = max(dl, r0), min(dl + nl, r1)
    if a < b:  # left thread against right group
        distance = max(distance, -min(right.wide[a - r0 : b - r0]))
    a, b = max(l0, dr - 1), min(l1, dr + number + 1)
    if number and a < b:  # left group against right thread
        distance = max(distance, max(left.hi[a - l0 : b - l0]))
    return distance + GAP


# --- Leaf and arm


class _Piece:
    __slots__ = ("number", "weight", "size", "shape", "mirrored", "tilt", "degrees", "label", "_seen", "_outline")

    def __init__(self, number: int, share: float, seed: int, label: tuple[float, float]) -> None:
        self.number = number
        self.weight = share
        self.size = math.sqrt(share)
        self.shape = (number * 2 + seed) % len(SHAPES)
        self.mirrored = bool((number + seed // 3) % 2)
        self.tilt = (22, 44, 10, 34, 56, 16)[(number + seed) % 6]
        self.degrees = 90
        self.label = label  # room for a label below the leaf
        self._seen = None

    def hang(self, side: int, slope: float, upright: bool) -> None:
        """The leaf continues the wire outwards; on a thread it hangs down."""
        w = 81 if upright else min(round(math.degrees(math.atan(slope))) + self.tilt, 80)
        self.degrees = w if side > 0 else 180 - w

    def center(self) -> tuple[float, float]:
        """The centroid, seen from the suspension."""
        w = math.radians(self.degrees)
        c, s, g = math.cos(w), math.sin(w), self.size
        x, y = _CENTROIDS[self.shape]
        y = -y if self.mirrored else y
        return g * (x * c - y * s), g * (x * s + y * c)

    @property
    def outline(self) -> _Outline:
        seen = self.degrees // 4
        if seen != self._seen:
            self._seen, self._outline = seen, self._trace(seen * 4 + 2)
        return self._outline

    def _trace(self, degrees: int) -> _Outline:
        top, band, left, right = _profile(self.shape, self.mirrored, degrees)
        g, per = self.size, STEP / (self.size * band)
        i0 = math.floor(top * g / STEP)
        n = math.floor((top + band * _BANDS) * g / STEP) - i0 + 1
        start = i0 * per - top / band
        lo, hi = [], []
        for _ in range(n):
            k0, k1 = max(0, int(start)), min(_BANDS, int(start + per) + 1)
            lo.append(min(left[k0:k1] or left[-1:]) * g)
            hi.append(max(right[k0:k1] or right[-1:]) * g)
            start += per
        u = _Outline(i0, lo, hi)
        if self.label[0]:
            b, h = self.label
            x, z = self.center()[0], max(1, round(h / STEP))
            u = _union([(u, 0.0, 0), (_Outline(i0 + n, [x - b / 2] * z, [x + b / 2] * z), 0.0, 0)])
        return u

    def room(self, width: float, height: float) -> float | None:
        """The center of a label on the leaf, if it fits there."""
        u, y = self.outline, self.center()[1]
        rows = range(math.floor((y - height / 3) / STEP) - u.i0, math.floor((y + height / 3) / STEP) - u.i0 + 1)
        if rows[0] < 0 or rows[-1] >= len(u.lo):
            return None
        left, right = max(u.lo[z] for z in rows), min(u.hi[z] for z in rows)
        return (left + right) / 2 if right - left >= width else None


class _Arm:
    """Two groups in balance."""

    __slots__ = ("children", "a", "b", "ha", "hb", "fl", "fr", "weight", "outline", "w", "h")

    def __init__(self, left, right, seed: int, shape: float) -> None:
        self.children = (left, right)
        link = LINK * (0.7 + 0.3 * (seed % 4))
        # nothing may rise above its own suspension, or it would touch the arm above
        gl = 0.0 if isinstance(left, _Piece) else max(link, 0.05 - left.outline.i0 * STEP)
        gr = 0.0 if isinstance(right, _Piece) else max(link, 0.05 - right.outline.i0 * STEP)
        tl = left.size * 1.25 if isinstance(left, _Piece) else left.h
        tr = right.size * 1.25 if isinstance(right, _Piece) else right.h
        choices = [(gl, gr), (gl, gr + tl * 0.55), (gl + tr * 0.55, gr), (gl, gr + tl), (gl + tr, gr)]
        if seed % 2:
            choices.reverse()
        drop = DROP * (0.8 + 0.2 * (seed % 3))
        best, d = FAR, 0.6
        for fl, fr in choices:
            d = self._fit(fl, fr, drop, d)
            price = max(self.w / shape, self.h) + 0.15 * (self.w + self.h)
            if price < best - 1e-9:
                best, chosen = price, (fl, fr, d)
        self._fit(*chosen[:2], drop, chosen[2])
        self._trace()

    def _fit(self, fl: float, fr: float, drop: float, d: float) -> float:
        """Find the length of the arm at which the groups just do not touch."""
        self.fl, self.fr = fl, fr
        left, right = self.children
        nl, number = round(fl / STEP), round(fr / STEP)
        shortest = 0.18
        for turn in range(7):
            if not self._balance(d, drop):
                shortest = d * 1.3  # light parts need a long lever
            ul, ur = left.outline, right.outline
            dl, dr = round(self.ha / STEP), round(self.hb / STEP)
            needed = max(_needed(ul, dl, nl, ur, dr, number), shortest)
            if turn == 6 or abs(needed - d) < 0.012:
                break
            d = needed if turn < 2 else max(needed, d)
        self.w = max(self.b + ur.right, 0.0) - min(ul.left - self.a, 0.0)
        self.h = max(dl + nl + ul.i0 + len(ul.lo), dr + number + ur.i0 + len(ur.lo)) * STEP
        return d

    def _trace(self) -> None:
        """The outline of the curve, the threads and both groups."""
        left, right = self.children
        a, b, ha, hb = self.a, self.b, max(self.ha, 1e-6), max(self.hb, 1e-6)
        nl, number = round(self.fl / STEP), round(self.fr / STEP)
        dl, dr = round(self.ha / STEP), round(self.hb / STEP)
        lo, hi = [], []
        for i in range(max(dl, dr) + 1):
            y = (i + 1) * STEP
            lo.append(-a * min(1.0, math.sqrt(y / ha)) if i <= dl else b * min(1.0, math.sqrt(i * STEP / hb)))
            hi.append(b * min(1.0, math.sqrt(y / hb)) if i <= dr else -a * min(1.0, math.sqrt(i * STEP / ha)))
        parts = [(_Outline(0, lo, hi), 0.0, 0), (left.outline, -a, dl + nl), (right.outline, b, dr + number)]
        parts += [(_Outline(0, [0.0] * n, [0.0] * n), x, i) for n, x, i in ((nl, -a, dl), (number, b, dr)) if n]
        self.outline = _union(parts)

    def _balance(self, d: float, drop: float) -> bool:
        """Find the pivot for the arm length ``d``, where the torques add up to zero.

        False if the pivot would lie beside the wire, so the arm is too short.
        """
        left, right = self.children
        left_is_piece, right_is_piece = isinstance(left, _Piece), isinstance(right, _Piece)
        wl, wr = left.weight, right.weight
        self.weight = wl + wr + WIRE * d
        a = b = d / 2
        depth = drop * d * (0.55 + 0.45 * d / (d + 1))
        upright_left, upright_right = self.fl > 0.02, self.fr > 0.02
        for _ in range(4 if left_is_piece or right_is_piece else 1):
            cl = cr = 0.0
            k = depth / max(a, b) ** 2
            if left_is_piece:
                left.hang(-1, 2 * k * a, upright_left)
                cl = -left.center()[0]
            if right_is_piece:
                right.hang(1, 2 * k * b, upright_right)
                cr = right.center()[0]
            new = (wr * (d + cr) - wl * cl + WIRE * d * d / 2) / self.weight
            settled = abs(new - a) < 0.004
            # with the pivot beside the wire, the heavy leaf has to hang more steeply
            upright_left, upright_right = upright_left or new < 0.05 * d, upright_right or new > 0.95 * d
            a = min(max(new, 0.05 * d), 0.95 * d)
            b = d - a
            if settled:
                break
        k = depth / max(a, b) ** 2
        self.a, self.b, self.ha, self.hb = a, b, k * a * a, k * b * b
        return 0.04 * d < new < 0.96 * d


def _split(weights: Sequence[float], i: int, j: int, target: float) -> int:
    """Where to split a group: as close as possible to the wanted share of the weight."""
    whole = sum(weights[i:j])
    best, place, total = FAR, i + 1, 0.0
    for k in range(i + 1, j):
        total += weights[k - 1]
        if abs(total / whole - target) < best:
            best, place = abs(total / whole - target), k
    return place


def _arrange(weights, labels, seed: int, shape: float):
    """Try several arrangements; the most compact one wins."""
    n = len(weights)
    best, winner = FAR, None
    for attempt in range(1 if n == 1 else ATTEMPTS):
        target = (0.4, 0.6, 0.5)[(attempt + seed) % 3]
        root = _build(weights, labels, 0, n, seed + attempt * 5, shape, 0, target)
        if n == 1:
            return root
        price = max(root.w / shape, root.h)
        if price < best - 1e-9:
            best, winner = price, root
    return winner


def _build(weights, labels, i: int, j: int, seed: int, shape: float, level: int, target: float):
    if j - i == 1:
        return _Piece(i, weights[i], seed, labels[i])
    k = _split(weights, i, j, target)
    if 2 < j - i < 6 and (seed + level) % 3:
        # small groups mostly fall as a cascade: a leaf outside, the rest inside
        k = i + 1 if (seed + level + i) % 2 else j - 1
    left = _build(weights, labels, i, k, seed, shape * 0.62, level + 1, 0.4)
    right = _build(weights, labels, k, j, seed + 1, shape * 0.62, level + 1, 0.6)
    return _Arm(left, right, seed + level + i, shape)


def _join(parts: list[Leaf], limit: int) -> list[Leaf]:
    """Join the shortest neighbours until at most ``limit`` leaves are left."""
    parts = list(parts)
    while len(parts) > limit:
        k = min(range(len(parts) - 1), key=lambda n: parts[n].length + parts[n + 1].length)
        a, b = parts[k], parts.pop(k + 1)
        parts[k] = a._replace(length=a.length + b.length, active=a.active or b.active)
    return parts


# --- Drawing


def _z(x: float) -> str:
    """A number as short as possible."""
    s = f"{x:.0f}"
    return "0" if s == "-0" else s


def _pairs(*numbers: float) -> str:
    """Numbers for a path; a minus sign replaces the space."""
    text = ""
    for z in map(_z, numbers):
        text += (" " if text and z[0] != "-" else "") + z
    return text


def seek_value(seconds: float) -> str:
    """A moment for ``data-sv-seek``: scripts find the leaf of a chapter by the same text in the list."""
    return f"{seconds:.3f}".rstrip("0").rstrip(".")


def shapes() -> str:
    """The shapes of the leaves and the beam, once per page; all mobiles refer to them."""
    paths = "".join(f'<path id="sv{i}" d="{f}"/>' for i, f in enumerate(SHAPES))
    paths += f'<path id="sv-beam" d="{BEAM}" vector-effect="non-scaling-stroke"/>'
    return f'<svg class="sv-shapes" width="0" height="0" aria-hidden="true"><defs>{paths}</defs></svg>'


def mobile(
    parts: Iterable[Leaf | Sequence],
    width: float = 320,
    *,
    element_id: str = "m",
    name: str = "",
    large: bool = False,
    thread: float = 0,
    scale: float = 0,
    font_size: float = 26,
    shape: float = 1.25,
    limit: int = 24,
    centered: bool = False,
) -> str:
    """The SVG of a mobile.

    parts       in their order: ``Leaf`` or tuples (length, title, target, text, active)
    width       width of the drawing in units, which are pixels unless the stylesheet says otherwise
    element_id  unique on the page, connects the mobile with its shadow
    name        accessible name; without one the drawing is decoration (aria-hidden)
                and its links are for the pointer only
    large       with links, labels and arms that swing by themselves
    thread      length of the thread above the first pivot
    scale       square units per unit of length: several mobiles then share one scale,
                and ``width`` is only the maximum
    font_size   size of the labels in units
    shape       wanted ratio of width to height
    limit       maximum number of leaves; beyond it the shortest neighbours are joined
                (0 shows all). Labels of one or two characters are left out on leaves that
                are too small, longer ones stand below.
    """
    leaves = tuple(t if isinstance(t, Leaf) else Leaf(*t) for t in parts)
    return _mobile(leaves, width, element_id, name, large, thread, scale, font_size, shape, limit, centered)


def leaf_colors(parts: Iterable[Leaf | Sequence], limit: int = 24) -> list[str]:
    """The color of each part in its mobile, for example for numbers in a list of chapters."""
    leaves = [t if isinstance(t, Leaf) else Leaf(*t) for t in parts]
    if not leaves:
        return []
    pieces = _join(leaves, limit) if limit else leaves
    colors, k, rest = _colors(pieces)[2], 0, pieces[0].length
    result = []
    for t in leaves:
        if rest < t.length / 2 and k + 1 < len(pieces):
            k += 1
            rest += pieces[k].length
        result.append(colors[k])
        rest -= t.length
    return result


@lru_cache(maxsize=256)
def _mobile(parts, width, element_id, name, large, thread, scale, font_size, shape, limit, centered) -> str:
    leaves = [t for t in parts if t.length > 0] or [Leaf(1)]
    if limit:
        leaves = _join(leaves, limit)
    weights, seed, colors = _colors(leaves)
    whole = sum(t.length for t in leaves)
    margin = 4.0

    # A label that does not fit on its leaf stands below and needs room: compute again
    labels = [(0.0, 0.0)] * len(leaves)
    for _ in range(3 if large and any(t.text for t in leaves) else 1):
        root = _arrange(weights, labels, seed, shape)
        if isinstance(root, _Piece):
            root.degrees = 95 if root.mirrored else 85
        outline = root.outline
        x0, x1, bottom = _bounds(root)
        if centered:
            x1 = max(x1, -x0)
            x0 = -x1
        e = (width - 2 * margin) / (x1 - x0)
        if scale:
            e = min(e, math.sqrt(scale * whole))
        elif len(leaves) < 4:
            e = min(e, width * (0.3 + 0.06 * len(leaves)))  # few parts are not blown up
        if large:
            new = [
                b.label
                if b.label[0] or len(t.text) < 3 or b.room(*_measure(t.text, font_size / e)) is not None
                else _measure(t.text, font_size / e)
                for t, b in zip(leaves, _pieces(root), strict=True)
            ]
            if new == labels:
                break
            labels = new

    colors = [f + " z" if t.active else f for f, t in zip(colors, leaves, strict=True)]
    top = max(thread, -outline.i0 * STEP * e) + 1
    height_total = top + bottom * e + margin
    box = " ".join(map(_z, (x0 * e - margin, -top, (x1 - x0) * e + 2 * margin, height_total)))
    dimensions = f'width="{_z((x1 - x0) * e + 2 * margin)}" height="{_z(height_total)}"'
    role = f'role="group" aria-label="{escape(name)}"' if name else 'aria-hidden="true"'
    content = _Drawing(leaves, colors, e, large, font_size, bool(name)).draw(root, thread)
    return (
        f'<svg class="sv-mobile" viewBox="{box}" {dimensions} {role}>'
        f'<use href="#{element_id}" class="sv-shadow"/><g id="{element_id}" class="sv-m">{content}</g></svg>'
    )


def _colors(leaves: list[Leaf]) -> tuple[list[float], int, list[str]]:
    """Weights, seed and colors; the heaviest leaf is always ink or vermilion."""
    whole = sum(t.length for t in leaves) or 1
    weights = [max(t.length / whole, 0.003) for t in leaves]  # tiny parts stay visible
    seed = (int(whole) * 7 + len(leaves) * 3) % 12
    heaviest = max(range(len(leaves)), key=lambda n: (weights[n], -n))
    offset = next(v for v in range(12) if COLOR_ORDER[(heaviest + seed + v) % 12] in "ab") + seed
    return weights, seed, [COLOR_ORDER[(n + offset) % 12] for n in range(len(leaves))]


def _measure(text: str, font_size: float) -> tuple[float, float]:
    """Width and height of a label in the narrow display font."""
    return len(text) * font_size * 0.4 + font_size * 0.2, font_size


def _bounds(part, x: float = 0.0, y: float = 0.0) -> tuple[float, float, float]:
    """The exact left, right and lower edge, with the labels below the leaves.

    The strips that keep groups apart are rounded, and in nested arms that adds up.
    """
    if isinstance(part, _Piece):
        w = math.radians(part.degrees)
        c, s, g, m = math.cos(w), math.sin(w), part.size, -1 if part.mirrored else 1
        xs = [x + g * (px * c - m * py * s) for px, py in _OUTLINES[part.shape]]
        bottom = y + g * max(px * s + m * py * c for px, py in _OUTLINES[part.shape])
        if part.label[0]:
            half = part.label[0] / 2
            xs += [x + part.center()[0] - half, x + part.center()[0] + half]
            bottom = max(bottom, y + (part.outline.i0 + len(part.outline.lo)) * STEP)
        return min(xs), max(xs), bottom
    left = _bounds(part.children[0], x - part.a, y + part.ha + part.fl)
    right = _bounds(part.children[1], x + part.b, y + part.hb + part.fr)
    return min(left[0], right[0], x - part.a), max(left[1], right[1], x + part.b), max(left[2], right[2])


def _pieces(part) -> list[_Piece]:
    """All leaves from left to right."""
    return [part] if isinstance(part, _Piece) else [*_pieces(part.children[0]), *_pieces(part.children[1])]


class _Drawing:
    def __init__(self, leaves, colors, e, large, font_size, named) -> None:
        self.leaves, self.colors, self.e = leaves, colors, e
        self.large, self.font_size, self.named = large, font_size, named

    def draw(self, root, thread: float) -> str:
        line = f"M0 0V{_z(-thread)}" if thread else ""
        if not self.large:
            return self._flat(root, 0, 0, line)
        if isinstance(root, _Piece):
            return (f'<path d="{line}"/>' if line else "") + self._large_piece(root, 0, 0)
        return self._branch(root, 0, 0, 0, 0, line)

    def _curve(self, arm: _Arm, x: float, y: float) -> tuple[str, list[tuple]]:
        """The parabola with its vertex at the pivot, and for each child its suspension and thread."""
        e = self.e
        ax, ay, bx, by = x - arm.a * e, y + arm.ha * e, x + arm.b * e, y + arm.hb * e
        k = max(arm.ha, arm.hb) / max(arm.a, arm.b) ** 2 / e
        path = f"M{_pairs(ax, ay)}Q{_pairs((ax + bx) / 2, y - k * (x - ax) * (bx - x), bx, by)}"
        return path, [(arm.children[0], ax, ay, arm.fl * e), (arm.children[1], bx, by, arm.fr * e)]

    def _flat(self, part, x: float, y: float, wire: str = "") -> str:
        """A small mobile: one path for all wires, the leaves grouped by color."""
        pieces: dict[str, str] = {}
        open_parts = [(part, x, y)]
        while open_parts:
            part, x, y = open_parts.pop()
            if isinstance(part, _Piece):
                css_class = self.colors[part.number]
                pieces[css_class] = pieces.get(css_class, "") + self._piece(part, x, y)
                continue
            curve, children = self._curve(part, x, y)
            wire += curve
            for number in (1, 0):  # right first, the pen is already there
                child, kx, ky, f = children[number]
                if f >= 1:
                    wire += f"v{_z(f)}" if number else f"M{_pairs(kx, ky)}v{_z(f)}"
                open_parts.append((child, kx, ky + f))
        groups = "".join(f'<g class="{f}">{b}</g>' for f, b in sorted(pieces.items()))
        return (f'<path d="{wire}"/>' if wire else "") + groups

    def _branch(self, arm: _Arm, x: float, y: float, thread: float, level: int, wire: str = "") -> str:
        """A large mobile: each arm is a group that swings from the top of its thread.

        From the fourth level on everything is fixed to the arm above, which saves markup.
        """
        if thread >= 1:
            wire += f"M0 0v{_z(thread)}"
        pieces, open_parts, branches = "", [(arm, 0.0, thread)], ""
        while open_parts:
            part, tx, ty = open_parts.pop()
            curve, children = self._curve(part, tx, ty)
            wire += curve
            for number in (1, 0):
                child, kx, ky, f = children[number]
                if isinstance(child, _Arm) and level < 3:
                    branches += self._branch(child, kx, ky, f, level + 1)
                    continue
                if f >= 1:
                    wire += f"v{_z(f)}" if number else f"M{_pairs(kx, ky)}v{_z(f)}"
                if isinstance(child, _Piece):
                    pieces = self._large_piece(child, kx, ky + f) + pieces
                else:
                    open_parts.append((child, kx, ky + f))
        inner = f'<g class="w"><path d="{wire}"/>{pieces}{branches}</g>'
        return f'<g transform="translate({_pairs(x, y)})">{inner}</g>' if x or y else inner

    def _piece(self, piece: _Piece, x: float, y: float) -> str:
        position = f"translate({_pairs(x, y)})" if round(x) or round(y) else ""
        turned = f"rotate({piece.degrees})"
        g = piece.size * self.e / 10
        sized = (f"{g:.1f}" if g > 1.5 else f"{g:.2f}").rstrip("0").rstrip(".").removeprefix("0") or "0"
        sized = f"scale({sized} -{sized})" if piece.mirrored else f"scale({sized})"
        return f'<use href="#sv{piece.shape}" transform="{position}{turned}{sized}"/>'

    def _large_piece(self, piece: _Piece, x: float, y: float) -> str:
        part = self.leaves[piece.number]
        inner = self._piece(piece, x, y)
        if part.text:
            sx, sy = piece.center()
            middle = None if piece.label[0] else piece.room(*_measure(part.text, self.font_size / self.e))
            if middle is not None:
                inner += self._text(part.text, x + middle * self.e, y + sy * self.e)
            elif len(part.text) > 2:
                bottom = (piece.outline.i0 + len(piece.outline.lo)) * STEP * self.e
                bottom += 0 if piece.label[0] else self.font_size
                inner += self._text(part.text, x + sx * self.e, y + bottom - self.font_size * 0.6, ' class="o"')
        css_class, title = self.colors[piece.number], escape(part.title)
        if part.target:
            # without a name the mobile is decoration: links for the pointer, not for the keyboard
            attributes = f'aria-label="{title}"' if self.named else 'tabindex="-1"'
            if part.start is not None:
                attributes += f' data-sv-seek="{seek_value(part.start)}"'
            hint = f"<title>{title}</title>" if title and not self.named else ""
            return f'<a class="{css_class}" href="{escape(part.target)}" {attributes}>{hint}{inner}</a>'
        return f'<g class="{css_class}">{f"<title>{title}</title>" if title else ""}{inner}</g>'

    @staticmethod
    def _text(text: str, x: float, y: float, css_class: str = "") -> str:
        return f'<text x="{_z(x)}" y="{_z(y)}"{css_class}>{escape(text)}</text>'
