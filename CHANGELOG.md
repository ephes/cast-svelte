# Changelog

## 0.0.1 (unreleased)

- First version of the theme: overviews, posts, episodes, transcripts, the page to subscribe, newsletter pages, error
  pages and the choice of a theme, rendered by Django and complete without JavaScript.
- A design of mobiles: a leaf for each chapter, section or year, drawn by Django as SVG and moved by Svelte.
- Search and filters as links, with the number of posts found and a calendar of all months.
- The mobile of a post is its table of contents, and the headings carry the leaves of their sections.
- The page to subscribe hangs its ways on a mobile: podcast apps, feed, newsletter, feed reader and social links.
- Svelte 5 components for the audio player, the transcript that follows playback, the picture view and search
  suggestions.
- An opened transcript keeps its place while its text loads, so the page below does not move.
- Episodes keep playing across pages, and going back or forward returns to where the reader was.
- A link to a moment (`?t=754`) also works while an episode is loaded: it moves that one, or waits in another one.
- A link copied from a further audio in the text names it (`?t=754&audio=8`), as do its chapters and its transcript. Without
  a name, the link means the main audio of the page. Before, it always opened the first player at that moment. A link
  to its start says so too (`?t=0&audio=8`).
- A search during playback no longer stops the episode.
- While a slow page is on its way during playback, the old one is dimmed. Before, a tap seemed to do nothing.
- The play button of the running episode in a list shows a pause sign.
- Further pages of a list, and a list with the oldest posts first, begin with a small head, as search results do. Before, their
  first screen on a phone looked like that of the first page.
- Captions in the picture view stay clear of the buttons beside them on phones.
- Long names in the head of a page are divided at a syllable on phones.
- The title in the bar leads back to the player on the page of the episode. It loaded the page again before, and a comment
  that was being written was lost. A page that was still on its way no longer replaces that page afterwards.
- A jump to the start of an episode counts, also when the player is closed right after it. So does a link to the start
  (`?t=0`), once the listener plays the episode. Opening the link alone keeps the remembered position.
- Enter searches again after the text of a chosen suggestion was changed.
- A chosen month without a match, for example together with a search, shows an empty list and no longer an error page.
- A preview with `?theme=svelte` keeps the theme on every link between the pages of the site.
- The main script runs once also where Django hashes the names of static files.
- If an audio file is missing or damaged, the player goes on with the next format at the same position. If none works, or
  the connection breaks during playback, it says so, and the button tries again. In Safari it stayed silent before.
- The player names the chapter that plays, next to the yellow leaf it has in the mobile.
- While the position is dragged, time, chapter, mobile and transcript follow the finger.
- On the page of a post, posters of videos and the picture its text begins with are small copies from the site itself, if
  django-cast 0.2.71 is installed and its URLs are included.
- Videos and embedded pages in a text load when the reader comes near, unless the text begins with the video.
- An embedded page without a title is announced with the name of the site it comes from.
- The overview of a podcast works without its cover while the media storage does not answer.
- Phones never scroll sideways: page numbers wrap, and so do long names, tags, search terms and addresses.
- Light and dark, English and German.
