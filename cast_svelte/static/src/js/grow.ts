/**
 * The small mobile of a post grows into the large one on its page, and back.
 *
 * The mobile on the page of a post has its name for view transitions in the
 * stylesheet. In a list only the one the reader follows may have it, so it gets
 * the name here, just before the browser takes its picture of the page.
 */
const NAME = "sv-post";

/** Name the mobile of this post in the list, if the reader can see it. Returns how to undo it. */
export function growFrom(address: string | undefined): () => void {
  if (!address) return () => {};
  const { pathname } = new URL(address, location.href);
  const mobile = [...document.querySelectorAll<HTMLElement>("[data-sv-grow]")].find(
    (element) => new URL(element.dataset.svGrow!, location.href).pathname === pathname,
  );
  const box = mobile?.getBoundingClientRect();
  if (!mobile || !box || box.bottom < 0 || box.top > innerHeight) return () => {};
  mobile.style.viewTransitionName = NAME;
  return () => (mobile.style.viewTransitionName = "");
}

/** Browsers reject a transition they skip, for example on the way to a page without one. */
export function whenDone(transition: ViewTransition, then: () => void): void {
  transition.ready.catch(() => {});
  transition.finished.then(then, then);
}

interface NavigationEntries {
  activation?: { from?: { url: string | null } | null } | null;
}

/** Pages opened by the browser itself. Browsers without these events just open the page. */
export function setUpGrowing(): void {
  window.addEventListener("pageswap", (event) => {
    const { viewTransition, activation } = event as PageSwapEvent;
    if (!viewTransition) return;
    const undo = growFrom(activation?.entry?.url ?? undefined);
    whenDone(viewTransition, undo);
  });
  // Only when the browser kept the list: a new page is shown before this script runs.
  window.addEventListener("pagereveal", (event) => {
    const { viewTransition } = event as PageRevealEvent;
    if (!viewTransition) return;
    const { activation } = (window as { navigation?: NavigationEntries }).navigation ?? {};
    const undo = growFrom(activation?.from?.url ?? undefined);
    whenDone(viewTransition, undo);
  });
}
