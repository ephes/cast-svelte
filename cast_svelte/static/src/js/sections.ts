/** The mobile of a post is its table of contents: the leaf of the section being read pulls and is yellow. */
import { pull } from "./swing.svelte";

/** A section is being read once its heading has passed this share of the window, from the top. */
const LINE = 0.4;

/** Follow the reader until the returned function is called. */
export function followSections(nav: HTMLElement): () => void {
  if (typeof IntersectionObserver === "undefined") return () => {};
  const headings = [...document.querySelectorAll<HTMLElement>(".sv-section[id]")];
  const caption = nav.querySelector(".sv-caption");
  const hint = caption?.textContent ?? "";
  // Beside the text the name stands below the mobile. Above it, on a phone, it would only move the text.
  const isBeside = matchMedia("(min-width: 60rem)");
  const passed = new Set<Element>();

  const show = () => {
    const heading = headings.findLast((element) => passed.has(element));
    let current: Element | undefined;
    for (const leaf of nav.querySelectorAll("a")) {
      if (heading && leaf.getAttribute("href") === `#${heading.id}`) {
        leaf.setAttribute("aria-current", "true");
        current = leaf;
      } else leaf.removeAttribute("aria-current");
    }
    pull("chapter", current);
    if (!caption) return;
    if (heading && isBeside.matches) {
      const name = document.createElement("strong");
      name.textContent = heading.textContent;
      caption.replaceChildren(name);
    } else caption.textContent = hint;
  };

  // The area reaches far above the window, so a heading stays in it after it has passed the line.
  const observer = new IntersectionObserver(
    (entries) => {
      for (const { target, isIntersecting } of entries) passed[isIntersecting ? "add" : "delete"](target);
      show();
    },
    { rootMargin: `1000000px 0px ${(LINE - 1) * 100}% 0px` },
  );
  for (const heading of headings) observer.observe(heading);
  return () => observer.disconnect();
}
