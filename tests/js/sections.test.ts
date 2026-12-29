import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { followSections } from "../../cast_svelte/static/src/js/sections";

let report: (entries: { target: Element; isIntersecting: boolean }[]) => void;
const disconnect = vi.fn();

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(callback: typeof report) {
        report = callback;
      }
      observe() {}
      disconnect = disconnect;
    },
  );
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  document.body.innerHTML = `<nav><svg><a href="#sv-text"></a><a href="#one"></a><a href="#two"></a></svg>
    <p class="sv-caption">Hint</p></nav><h2 class="sv-section" id="one">One</h2><h2 class="sv-section" id="two">Two</h2>`;
});
afterEach(() => vi.unstubAllGlobals());

test("the leaf of the section being read is current and named below the mobile", () => {
  const nav = document.querySelector("nav")!;
  const [one, two] = document.querySelectorAll("h2");
  const current = () => [...nav.querySelectorAll("[aria-current]")].map((leaf) => leaf.getAttribute("href"));
  const caption = () => nav.querySelector(".sv-caption")!.textContent;
  const stop = followSections(nav);

  report([
    { target: one!, isIntersecting: true },
    { target: two!, isIntersecting: true },
  ]);
  expect([current(), caption()]).toEqual([["#two"], "Two"]);
  report([{ target: two!, isIntersecting: false }]);
  expect([current(), caption()]).toEqual([["#one"], "One"]);
  report([{ target: one!, isIntersecting: false }]);
  expect([current(), caption()]).toEqual([[], "Hint"]);
  stop();
  expect(disconnect).toHaveBeenCalled();
});
