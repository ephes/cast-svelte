import { player } from "../../cast_svelte/static/src/js/audio.svelte";
import { episode, fakeMedia } from "./setup";

const writeText = vi.fn(async () => {});

beforeAll(async () => {
  fakeMedia();
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  history.replaceState(null, "", "/fractions/?t=2:05");
  vi.stubGlobal("scrollTo", vi.fn());
  document.body.dataset.svPage = "svelte";
  document.body.innerHTML = `<header id="sv-header"></header><footer id="sv-footer"></footer><div id="sv-bar"></div>
    <main id="sv-main"><a href="/other/">Other</a>
    <input type="search" data-sv-narrow aria-controls="tags">
    <ul id="tags"><li>Python <small>12</small></li><li>Django</li><li>Typing</li></ul>
    <input id="feed" value="https://example.com/feed.xml">
    <button data-sv-copy="feed" data-copied="Copied" hidden>Copy</button>
    <script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script><div data-sv-player="7"></div></main>`;
  await import("../../cast_svelte/static/src/js/main");
});

test("the field above the tags narrows the list", () => {
  const field = document.querySelector<HTMLInputElement>("[data-sv-narrow]")!;
  const narrow = (text: string) => {
    field.value = text;
    field.dispatchEvent(new Event("input", { bubbles: true }));
    return [...document.querySelectorAll<HTMLElement>("#tags li")].filter((item) => !item.hidden).map((item) => item.textContent);
  };
  expect(narrow(" PY")).toEqual(["Python 12"]);
  expect(narrow("t")).toEqual(["Python 12", "Typing"]);
  expect(narrow("")).toHaveLength(3);
});

test("copies the address of a feed and says so", async () => {
  const button = document.querySelector<HTMLButtonElement>("[data-sv-copy]")!;
  expect(button.hidden).toBe(false);
  button.click();
  await vi.waitFor(() => expect(button.textContent).toBe("Copied"));
  expect(writeText).toHaveBeenCalledWith("https://example.com/feed.xml");
});

test("a page with an episode gets its controls and opens the moment of the address", async () => {
  await vi.waitFor(() => expect(document.querySelector("[data-sv-player] .sv-player__times span")?.textContent).toBe("2:05"));
  expect(player.playing).toBe(false);
});

test("a link to a moment moves the running episode, going back to that address does not", async () => {
  const first = `<title>First</title>${document.body.outerHTML}`;
  let answer = first.replace("First", "Second");
  vi.stubGlobal("fetch", vi.fn(async () => new Response(answer, { headers: { "Content-Type": "text/html" } })));
  document.querySelector<HTMLButtonElement>("[data-sv-player] .sv-play")!.click();
  player.seek(300);
  await vi.waitFor(() => expect(document.querySelector(".sv-bar")).not.toBeNull());
  document.querySelector<HTMLElement>("a[href='/other/']")!.click();
  await vi.waitFor(() => expect(document.title).toBe("Second"));
  answer = first;
  history.back();
  await vi.waitFor(() => expect(document.title).toBe("First"));
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect([location.search, player.time]).toEqual(["?t=2:05", 300]);
  const link = document.querySelector<HTMLAnchorElement>("#sv-main a")!;
  link.setAttribute("href", "/fractions/?t=65");
  link.click();
  await vi.waitFor(() => expect(player.time).toBe(65));
  expect(player.playing).toBe(true);
});
