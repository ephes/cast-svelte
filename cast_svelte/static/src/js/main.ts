/**
 * The script of every page. The server renders all content; this file wires the
 * small things itself and fetches the Svelte components only where a page has them.
 *
 * All `import()` calls live here. Another file with one would import Vite's helper for them from this
 * script, under a name without the hash Django adds, and the browser would run this script twice.
 */
import "../css/main.css";
import { setUpAppearance, showAppearance } from "./appearance";
import { setUpGrowing } from "./grow";
import { setUpNavigation } from "./navigate";

type Islands = typeof import("./islands.svelte");
let islands: Islands | undefined;

async function loadIslands(): Promise<Islands> {
  return (islands ??= await import("./islands.svelte"));
}

function find(selector: string): HTMLElement | null {
  return document.querySelector<HTMLElement>(selector);
}

/** Everything that belongs to the content of a page, after loading and after each page change. */
async function setUpPage(isHistory = false): Promise<void> {
  showAppearance();
  for (const button of document.querySelectorAll<HTMLElement>("[data-sv-copy]")) button.hidden = false;
  const sections = find("[data-sv-sections]");
  if (sections) void import("./sections").then(({ followSections }) => (stopSections = followSections(sections)));
  const hasAudio = find("[data-sv-player], [data-sv-play], [data-sv-chapters]");
  if (!hasAudio && !islands) return;
  const { mountIslands, openMoment } = await loadIslands();
  mountIslands();
  openMoment(isHistory);
}

function openTranscript(details: HTMLDetailsElement): void {
  const target = details.querySelector<HTMLElement>("[data-sv-transcript]");
  if (!target || "svReady" in target.dataset) return;
  target.dataset.svReady = "";
  void Promise.all([loadIslands(), import("./Transcript.svelte")]).then(([loaded, { default: Transcript }]) =>
    loaded.openTranscript(target, Transcript),
  );
}

let stopSections: (() => void) | undefined;
let removeSuggestions: (() => void) | undefined;
let closeLightbox: (() => void) | undefined;

async function suggest(input: HTMLInputElement): Promise<void> {
  const url = input.dataset.svSuggest;
  if (!url || "svReady" in input.dataset) return;
  input.dataset.svReady = "";
  const { suggestTitles } = await import("./suggestions");
  removeSuggestions = suggestTitles(input, url);
}

async function copy(button: HTMLElement): Promise<void> {
  const field = document.getElementById(button.dataset.svCopy ?? "") as HTMLInputElement | null;
  if (!field) return;
  const label = (button.dataset.label ??= button.textContent ?? "");
  try {
    await navigator.clipboard.writeText(field.value);
    button.textContent = button.dataset.copied ?? label;
    setTimeout(() => (button.textContent = label), 3000);
  } catch {
    field.focus();
    field.select();
  }
}

document.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;
  const isPlain = !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey);
  const play = event.target.closest<HTMLElement>("[data-sv-play]");
  const seek = event.target.closest("[data-sv-seek]");
  const picture = event.target.closest<HTMLAnchorElement>("a.cast-gallery-link");
  const copyButton = event.target.closest<HTMLElement>("[data-sv-copy]");
  if (play) {
    void loadIslands().then(({ toggle }) => toggle(play.dataset.svPlay));
  } else if (seek && isPlain) {
    // Chapters are links to `?t=`, so they also work without JavaScript.
    const audioId = seek.closest<HTMLElement>("[data-sv-chapters]")?.dataset.svChapters;
    if (!audioId) return;
    event.preventDefault();
    void loadIslands().then(({ playFrom }) => playFrom(audioId, Number(seek.getAttribute("data-sv-seek"))));
  } else if (picture && isPlain) {
    event.preventDefault();
    void import("./lightbox").then((lightbox) => {
      closeLightbox = lightbox.closeLightbox;
      lightbox.openLightbox(picture);
    });
  } else if (copyButton) {
    void copy(copyButton);
  }
});

document.addEventListener(
  "toggle",
  (event) => {
    if (event.target instanceof HTMLDetailsElement && event.target.open) openTranscript(event.target);
  },
  true,
);

/** The leaf below the pointer, also when it points to the same chapter in the list. */
function leafAt(target: EventTarget | null): Element | null {
  const link = target instanceof Element ? target.closest(".sv-mobile .w a, [data-sv-chapters] li a") : null;
  if (!link || link.closest(".sv-mobile")) return link;
  const audioId = link.closest<HTMLElement>("[data-sv-chapters]")!.dataset.svChapters;
  const seek = link.getAttribute("data-sv-seek");
  return document.querySelector(`[data-sv-chapters="${audioId}"] .sv-mobile [data-sv-seek="${seek}"]`);
}

// A touched leaf of a large mobile sets it swinging.
let isTouched = false;
document.addEventListener("pointerover", (event) => {
  const leaf = leafAt(event.target);
  if (!leaf && !isTouched) return;
  isTouched = !!leaf;
  void import("./swing.svelte").then(({ pull }) => pull("pointer", leaf ?? undefined));
});

document.addEventListener("focusin", (event) => {
  if (event.target instanceof HTMLInputElement && event.target.dataset.svSuggest) void suggest(event.target);
});

// Narrow a long list of tags while typing.
document.addEventListener("input", (event) => {
  if (!(event.target instanceof HTMLInputElement) || !("svNarrow" in event.target.dataset)) return;
  const words = event.target.value.trim().toLowerCase();
  const list = document.getElementById(event.target.getAttribute("aria-controls") ?? "");
  for (const item of list?.children ?? []) {
    (item as HTMLElement).hidden = !(item.textContent ?? "").toLowerCase().includes(words);
  }
});

setUpAppearance();
setUpGrowing();
setUpNavigation({
  isActive: () => !!islands?.isPlaying(),
  onPage: (isHistory) => {
    islands?.unmountIslands();
    closeLightbox?.();
    stopSections?.();
    stopSections = undefined;
    removeSuggestions?.();
    removeSuggestions = undefined;
    void setUpPage(isHistory);
  },
});
void setUpPage();
