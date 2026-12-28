/**
 * Keep an episode playing while the reader moves through the site.
 *
 * Without a running episode links work as in any website. With one, a link to
 * another page of this theme replaces only the content of the page, so the
 * audio element survives. Anything unusual (another theme, a file, an error,
 * a page with scripts of its own) is opened by the browser as usual.
 */

import { growFrom, whenDone } from "./grow";

interface Navigation {
  /** Whether links should keep the page alive right now. */
  isActive: () => boolean;
  /** Called after the content was replaced. */
  onPage: () => void;
  /** Leave the page the usual way; replaced in tests. */
  leave?: (url: string) => void;
}

/** The parts of the page that differ between pages. */
const PARTS = ["#sv-main", "#sv-header", "#sv-footer"];
const HEAD = "link[rel=canonical], link[rel=alternate], meta[name], meta[property], script[type='application/ld+json']";
/** Ends a soft navigation that takes longer than opening the page. */
const PATIENCE_MS = 8000;

let request: AbortController | undefined;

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

async function open(url: URL, navigation: Navigation, position?: number, from = location.href): Promise<void> {
  const leave = navigation.leave ?? ((address: string) => location.assign(address));
  request?.abort();
  const current = (request = new AbortController());
  let page: Document | undefined;
  let address = url.href;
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
    // Back and forward changed the address already.
    if (isHistory && !navigation.leave) location.reload();
    else leave(url.href);
    return;
  }
  if (!isHistory) {
    history.replaceState({ ...history.state, svScroll: scrollY }, "");
    history.pushState({ svScroll: 0 }, "", address);
  }
  const show = () => {
    showPage(page);
    navigation.onPage();
    const target = url.hash ? document.getElementById(decodeURIComponent(url.hash.slice(1))) : null;
    if (isHistory) scrollTo({ top: position, behavior: "instant" });
    else if (target) target.scrollIntoView({ behavior: "instant" });
    else scrollTo({ top: 0, behavior: "instant" });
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
  if (!isHistory) document.querySelector<HTMLElement>("#sv-main")?.focus({ preventScroll: true });
}

export function setUpNavigation(navigation: Navigation): void {
  let shown = location.pathname + location.search;
  const track = { ...navigation, onPage: () => ((shown = location.pathname + location.search), navigation.onPage()) };
  document.addEventListener("click", (event) => {
    if (!navigation.isActive()) return;
    const url = linkTarget(event);
    if (!url) return;
    event.preventDefault();
    void open(url, track);
  });
  window.addEventListener("popstate", (event) => {
    if (shown === location.pathname + location.search) {
      // Back and then forward again: the page in between is no longer wanted.
      request?.abort();
      request = undefined;
      return;
    }
    const position = (event.state as { svScroll?: number } | null)?.svScroll ?? 0;
    // The page of this entry is no longer in the document, also after the episode was closed.
    void open(new URL(location.href), track, position, new URL(shown, location.href).href);
  });
}
