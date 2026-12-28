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
- Episodes keep playing across pages.
- The main script runs once also where Django hashes the names of static files.
- The player names the chapter that plays, next to the yellow leaf it has in the mobile.
- While the position is dragged, time, chapter, mobile and transcript follow the finger.
- Light and dark, English and German.
