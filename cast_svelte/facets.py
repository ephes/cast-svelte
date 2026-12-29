"""The filters of a blog as lists of links, from django-cast's filterset."""

import math
import re
from datetime import date
from typing import Any

from cast.filters import parse_date_facets
from django.http import QueryDict
from django.utils.formats import date_format
from django.utils.translation import pgettext


def facet_url(params: QueryDict, name: str, value: str) -> str:
    """The list with this filter set (or removed, for ""), from its first page on."""
    params = params.copy()
    params.pop("page", None)
    params.pop(name, None)
    if value:
        params[name] = value
    return f"?{params.urlencode()}"


def counted_choices(filterset: Any, name: str) -> list[tuple[str, str, int]]:
    """Value, name and number of posts of each choice of a facet.

    django-cast's cached index keeps only the choices, whose labels end in the
    number: ``("python", "Python (12)")``.
    """
    if name not in filterset.form.fields:
        return []
    choices = []
    for value, label in filterset.form.fields[name].choices:
        if value and (match := re.fullmatch(r"(.*) \((\d+)\)", str(label), re.DOTALL)):
            choices.append((str(value), match[1], int(match[2])))
    return choices


def slug_facet(filterset: Any, params: QueryDict, name: str) -> list[dict[str, Any]]:
    """Options of a tag or category filter, the most used first."""
    selected = params.get(name, "")
    options = [
        {
            "name": label,
            "count": count,
            "selected": slug == selected,
            "url": facet_url(params, name, "" if slug == selected else slug),
        }
        for slug, label, count in counted_choices(filterset, name)
    ]
    return sorted(options, key=lambda option: (not option["selected"], -option["count"], option["name"].casefold()))


def date_range_url(params: QueryDict, first: str, last: str) -> str:
    """The list with only the posts between two days, or with the posts of all days for ""."""
    params = params.copy()
    for name in ("page", "date_facets", "date_after", "date_before"):
        params.pop(name, None)
    if first:
        params["date_after"], params["date_before"] = first, last
    return f"?{params.urlencode()}" if params else "?"


def active_filters(filterset: Any, params: QueryDict) -> list[dict[str, str]]:
    """What the reader has chosen, each with the address of the list without it."""
    fields = filterset.form.fields
    active = []
    if (search := params.get("search", "").strip()) and "search" in fields:
        name = pgettext("cast-svelte", "“%(search)s”") % {"search": search}
        active.append({"name": name, "url": facet_url(params, "search", "")})
    for name in ("category_facets", "tag_facets"):
        if value := params.get(name):
            names = {slug: label for slug, label, _ in counted_choices(filterset, name)}
            active.append({"name": names.get(value, value), "url": facet_url(params, name, "")})
    if value := params.get("date_facets"):
        try:
            value = date_format(parse_date_facets(value), "F Y")
        except ValueError:
            pass
        active.append({"name": value, "url": facet_url(params, "date_facets", "")})
    first, last = params.get("date_after", ""), params.get("date_before", "")
    if (first or last) and "date" in fields:
        is_year = first[4:] == "-01-01" and last == f"{first[:4]}-12-31"
        name = first[:4] if is_year else f"{first} – {last}"
        active.append({"name": name, "url": date_range_url(params, "", "")})
    return active


def month_facet(filterset: Any, params: QueryDict) -> list[dict[str, Any]]:
    """Years with their months, the newest first."""
    name = "date_facets"
    selected = params.get(name, "")
    years: dict[int, dict[str, Any]] = {}
    # django-cast keeps the chosen month also when none of its posts match. It has no leaf then.
    choices = sorted((choice for choice in counted_choices(filterset, name) if choice[2]), reverse=True)
    most = max((count for _, _, count in choices), default=1)
    for slug, _, count in choices:
        month = parse_date_facets(slug)
        year = years.setdefault(
            month.year,
            {
                "year": f"{month.year:04d}",
                "count": 0,
                "selected": False,
                "months": [],
                "url": date_range_url(params, f"{month.year:04d}-01-01", f"{month.year:04d}-12-31")
                if "date" in filterset.form.fields
                else "",
            },
        )
        year["count"] += count
        year["selected"] = year["selected"] or slug == selected
        year["months"].append(
            {
                "name": date_format(month, "F"),
                "short_name": date_format(month, "M"),
                "number": month.month,
                "count": count,
                # The leaf in the calendar: its area grows with the number of posts.
                "size": max(1, math.ceil(5 * math.sqrt(count / most))),
                "selected": slug == selected,
                "url": facet_url(params, name, "" if slug == selected else slug),
            }
        )
    return list(years.values())


def month_names() -> list[dict[str, str]]:
    """The head of the calendar: January to December."""
    days = [date(2024, month, 1) for month in range(1, 13)]
    return [{"name": date_format(day, "F"), "short_name": date_format(day, "M")} for day in days]


def filter_options(filterset: Any, params: QueryDict) -> dict[str, Any]:
    order = params.get("o", "")
    fields = filterset.form.fields
    years = month_facet(filterset, params)
    return {
        # django-cast counts each month of the filtered list, so together they are all its posts.
        "count": sum(year["count"] for year in years) if "date_facets" in fields else None,
        # What a new search keeps.
        "kept": [(name, value) for name, value in params.items() if name not in {"search", "page"}],
        "categories": slug_facet(filterset, params, "category_facets"),
        "tags": slug_facet(filterset, params, "tag_facets"),
        "years": years,
        "order": [
            {"id": "newest", "selected": order != "visible_date", "url": facet_url(params, "o", "")},
            {"id": "oldest", "selected": order == "visible_date", "url": facet_url(params, "o", "visible_date")},
        ]
        if "o" in fields
        else [],
        "is_oldest_first": "o" in fields and order == "visible_date",
        "active": active_filters(filterset, params),
    }
