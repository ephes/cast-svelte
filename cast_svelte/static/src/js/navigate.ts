/**
 * Keep an episode playing while the reader moves through the site.
 *
 * Without a running episode links work as in any website. With one, a link to
 * another page of this theme, or a search, replaces only the content of the
 * page, so the audio element survives. Anything unusual (another theme, a file, an error,
 * a page with scripts of its own) is opened by the browser as usual.
 */

import { growFrom, whenDone } from "./grow";

interface Navigation {
  /** Whether links should keep the page alive right now. */
  isActive: () => boolean;
  /** Called after the content was replaced, by a link or by going back or forward. */
  onPage: (isHistory: boolean) => void;
  /** Leave the page the usual way; replaced in tests. */
  leave?: (url: string) => void;
}

/** The parts of the page that differ between pages. */
const PARTS = ["#sv-main", "#sv-header", "#sv-footer"];
const HEAD = "link[rel=canonical], link[rel=alternate], meta[name], meta[property], script[type='application/ld+json']";
/** Ends a soft navigation that takes longer than opening the page. */
const PATIENCE_MS = 8000;

let request: AbortController | undefined;

/**
 * Where the reader left each entry of the history. Only the state of the current entry can be changed,
 * and going back or forward has already left the entry whose place is to be kept.
 */
const places = new Map<string, number>();
/** The entry whose page is in the document, and how far it is scrolled. */
let shownEntry = "";
let shownPlace = 0;
/** Back or forward changed the address, but the page of that entry is not here yet. */
let isTraveling = false;

/** The name of the current entry of the history, given to it when it has none. */
function nameEntry(): string {
  const { svEntry } = (history.state ?? {}) as { svEntry?: string };
  if (svEntry) return svEntry;
  const entry = Math.random().toString(36).slice(2);
  history.replaceState({ ...history.state, svEntry: entry }, "");
  return entry;
}

export function linkTarget(event: MouseEvent): URL | undefined {
  if (event.defaultPrevented || event.button !== 0) return;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const link = event.target instanceof Element ? event.target.closest("a") : null;
  // The leaves of a mobile are SVG links, whose properties are objects, so read the attributes.
  const address = link?.getAttribute("href");
  if (!link || !address || link.hasAttribute("download")) return;
  if ((link.getAttribute("target") || "_self") !== "_self") return;
  const url = new URL(address, document.baseURI);
  if (url.origin !== location.origin) return;
  // A place on this page.
  if (url.hash && url.pathname === location.pathname && url.search === location.search) return;
  return url;
}

/** The address that the search form of a list asks for. */
function searchTarget(event: SubmitEvent): URL | undefined {
  const form = event.target;
  if (event.defaultPrevented || !(form instanceof HTMLFormElement) || !form.matches(".sv-search")) return;
  const url = new URL(location.pathname, location.origin);
  for (const [name, value] of new FormData(form)) if (typeof value === "string") url.searchParams.append(name, value);
  return url;
}

/** The new page, or nothing when the browser has to open it itself. */
function readPage(html: string): Document | undefined {
  const page = new DOMParser().parseFromString(html, "text/html");
  const theme = document.body.dataset.svPage;
  if (!theme || page.body.dataset.svPage !== theme) return;
  if (PARTS.some((part) => !page.querySelector(part) || !document.querySelector(part))) return;
  // Scripts do not run when they are inserted this way. Data need not run, and `loadScripts` adds the marked ones.
  const foreign = [...page.scripts].some(
    (script) =>
      !script.type.includes("json") && !("svScript" in script.dataset) && !hasScript(script.getAttribute("src")),
  );
  return foreign ? undefined : page;
}

function hasScript(src: string | null): boolean {
  return !!src && [...document.scripts].some((script) => script.getAttribute("src") === src);
}

/** Scripts of the theme that only some pages have, such as the one for comments. */
function loadScripts(page: Document): void {
  for (const { src } of page.querySelectorAll<HTMLScriptElement>("script[data-sv-script][src]")) {
    if ([...document.scripts].some((script) => script.src === src)) continue;
    const script = document.createElement("script");
    script.src = src;
    document.head.append(script);
  }
}

function showPage(page: Document): void {
  document.title = page.title;
  document.documentElement.lang = page.documentElement.lang;
  for (const element of document.head.querySelectorAll(HEAD)) element.remove();
  document.head.append(...page.head.querySelectorAll(HEAD));
  document.body.className = page.body.className;
  for (const part of PARTS) document.querySelector(part)!.replaceWith(page.querySelector(part)!);
  loadScripts(page);
}

/** The browser shows no progress for a page that is fetched here, so the old page tells that it is about to go. */
function showWaiting(isWaiting: boolean): void {
  document.querySelector("#sv-main")?.setAttribute("aria-busy", String(isWaiting));
}

async function open(url: URL, navigation: Navigation, position?: number, from = location.href): Promise<void> {
  const leave = navigation.leave ?? ((address: string) => location.assign(address));
  request?.abort();
  const current = (request = new AbortController());
  let page: Document | undefined;
  let address = url.href;
  showWaiting(true);
  try {
    const signal = AbortSignal.any([current.signal, AbortSignal.timeout(PATIENCE_MS)]);
    const response = await fetch(url, { headers: { Accept: "text/html" }, signal });
    const isPage = response.ok && response.headers.get("Content-Type")?.startsWith("text/html");
    if (isPage && new URL(response.url || url.href).origin === location.origin) {
      page = readPage(await response.text());
      if (response.redirected) address = response.url + url.hash;
    }
  } catch {
    // A newer click replaced this one, or the page could not be loaded.
  }
  if (current !== request) return;
  const isHistory = position !== undefined;
  if (!page) {
    showWaiting(false);
    // Back and forward changed the address already.
    if (isHistory && !navigation.leave) location.reload();
    else leave(url.href);
    return;
  }
  const show = () => {
    // A view transition begins a moment later, and the reader can have gone back or decided to stay meanwhile.
    if (current !== request) return;
    if (!isHistory) {
      if (!isTraveling) {
        places.set(nameEntry(), scrollY);
        // The state also survives a reload.
        history.replaceState({ ...history.state, svScroll: scrollY }, "");
      }
      history.pushState({ svScroll: 0 }, "", address);
    }
    showPage(page);
    navigation.onPage(isHistory);
    const target = url.hash ? document.getElementById(decodeURIComponent(url.hash.slice(1))) : null;
    if (isHistory) scrollTo({ top: position, behavior: "instant" });
    else if (target) target.scrollIntoView({ behavior: "instant" });
    else scrollTo({ top: 0, behavior: "instant" });
    isTraveling = false;
    shownEntry = nameEntry();
    shownPlace = scrollY;
  };
  if (document.startViewTransition && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    growFrom(url.href);
    let undo = () => {};
    const transition = document.startViewTransition(() => {
      show();
      undo = growFrom(from);
    });
    whenDone(transition, () => undo());
    await transition.updateCallbackDone;
  } else show();
  // Screen readers announce the new page, and the keyboard continues at its start.
  if (!isHistory && current === request) document.querySelector<HTMLElement>("#sv-main")?.focus({ preventScroll: true });
}

/** The page in the document is the one the reader wants: a page on its way is no longer wanted. */
function stay(): void {
  request?.abort();
  request = undefined;
  showWaiting(false);
  isTraveling = false;
  shownEntry = nameEntry();
}

export function setUpNavigation(navigation: Navigation): void {
  let shown = location.pathname + location.search;
  const track = {
    ...navigation,
    onPage: (isHistory: boolean) => {
      shown = location.pathname + location.search;
      navigation.onPage(isHistory);
    },
  };
  shownEntry = nameEntry();
  shownPlace = scrollY;
  document.addEventListener("scroll", () => (shownPlace = scrollY), { passive: true });
  const follow = (event: Event, url: URL | undefined) => {
    if (!url) return;
    event.preventDefault();
    void open(url, track);
  };
  document.addEventListener("click", (event) => {
    if (!navigation.isActive()) return;
    // On the page of the episode the title in the bar led back to the player.
    const isBarTitle = event.target instanceof Element && event.target.closest(".sv-bar__title");
    if (isBarTitle && event.defaultPrevented) stay();
    else follow(event, linkTarget(event));
  });
  document.addEventListener("submit", (event) => {
    if (navigation.isActive()) follow(event, searchTarget(event));
  });
  window.addEventListener("popstate", (event) => {
    if (shown === location.pathname + location.search) {
      // Back and then forward again.
      stay();
      return;
    }
    if (!isTraveling) places.set(shownEntry, shownPlace);
    isTraveling = true;
    const state = event.state as { svEntry?: string; svScroll?: number } | null;
    const position = places.get(state?.svEntry ?? "") ?? state?.svScroll ?? 0;
    // The page of this entry is no longer in the document, also after the episode was closed.
    void open(new URL(location.href), track, position, new URL(shown, location.href).href);
  });
}
