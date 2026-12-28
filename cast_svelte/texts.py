"""Texts of the scripts, translated by the theme's catalog.

The scripts carry the English texts themselves (`t("…")` in `static/src/js/texts.ts`)
and use them as keys. A page in another language hands its translations over
as JSON; an English page has none. This is the way of django-cast's own audio
player (`cast.player_texts`).

All messages have the context "cast-svelte": the catalogs of all apps are merged,
and a plain "Next" or "Search" would also replace the texts of Wagtail.
"""

from django.utils import translation

CONTEXT = "cast-svelte"


def pgettext(context: str, message: str) -> str:
    """Mark a message for the catalog and return the English text unchanged."""
    return message


TEXTS = (
    pgettext("cast-svelte", "Now playing"),
    pgettext("cast-svelte", "The audio could not be loaded"),
    pgettext("cast-svelte", "Position in the episode"),
    pgettext("cast-svelte", "Stop and close the player"),
    pgettext("cast-svelte", "Link copied"),
    pgettext("cast-svelte", "Copying is blocked here"),
    pgettext("cast-svelte", "Back %(count)s seconds"),
    pgettext("cast-svelte", "Forward %(count)s seconds"),
    pgettext("cast-svelte", "Playback speed %(rate)s×. Change to %(next)s×"),
    pgettext("cast-svelte", "Copy link to this moment"),
    pgettext("cast-svelte", "The audio could not be loaded. Check your connection and press play again."),
    pgettext("cast-svelte", "%(number)s of %(total)s"),
    pgettext("cast-svelte", "Picture %(number)s of %(total)s"),
    pgettext("cast-svelte", "Close the picture view"),
    pgettext("cast-svelte", "Previous picture"),
    pgettext("cast-svelte", "Next picture"),
    pgettext("cast-svelte", "%(time)s of %(duration)s"),
    pgettext("cast-svelte", "Matching titles"),
    pgettext("cast-svelte", "The transcript could not be loaded."),
    pgettext("cast-svelte", "Load transcript again"),
    pgettext("cast-svelte", "Loading transcript…"),
    pgettext("cast-svelte", "This episode has no transcript text yet."),
    pgettext("cast-svelte", "Search the transcript"),
    pgettext("cast-svelte", "Follow playback"),
    pgettext("cast-svelte", "Open the transcript as a page"),
    pgettext("cast-svelte", "1 line matches"),
    pgettext("cast-svelte", "%(count)s lines match"),
    pgettext("cast-svelte", "Transcript"),
    pgettext("cast-svelte", "Play from %(time)s"),
    pgettext("cast-svelte", "Pause %(title)s"),
    pgettext("cast-svelte", "Play %(title)s"),
)


def translated_texts() -> dict[str, str]:
    """The texts that differ from English in the active language."""
    translations = {english: translation.pgettext(CONTEXT, english) for english in TEXTS}
    return {english: text for english, text in translations.items() if text != english}
