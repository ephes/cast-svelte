import { flushSync, mount, tick, unmount } from "svelte";
import { player } from "../../cast_svelte/static/src/js/audio.svelte";
import { mountIslands, playFrom, unmountIslands } from "../../cast_svelte/static/src/js/islands.svelte";
import Bar from "../../cast_svelte/static/src/js/Bar.svelte";
import { keepPreview } from "../../cast_svelte/static/src/js/preview";
import { closeLightbox, openLightbox } from "../../cast_svelte/static/src/js/lightbox";
import { suggestTitles } from "../../cast_svelte/static/src/js/suggestions";
import Transcript from "../../cast_svelte/static/src/js/Transcript.svelte";
import { episode, fakeMedia } from "./setup";

beforeEach(() => {
  fakeMedia();
  localStorage.clear();
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
    this.open = true;
  };
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
    this.open = false;
    this.dispatchEvent(new Event("close"));
  };
});
afterEach(() => {
  unmountIslands();
  player.close();
  flushSync();
});

test("replaces the server's controls and marks the running chapter", () => {
  document.body.innerHTML = `
    <script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script>
    <div data-sv-player="7"><button>Play</button></div>
    <ol data-sv-chapters="7"><li><a href="?t=0" data-sv-seek="0">Hello</a></li><li><a href="?t=120" data-sv-seek="120">Middle</a></li></ol>
    <button data-sv-play="7">Play</button><div id="sv-bar"></div>`;
  mountIslands();
  flushSync();
  expect(document.querySelectorAll("[data-sv-player] .sv-play")).toHaveLength(1);
  expect(document.querySelector(".sv-player__now")).toBeNull();
  playFrom("7", 130);
  flushSync();
  expect(document.querySelector("[aria-current]")!.textContent).toBe("Middle");
  expect(document.querySelector(".sv-player__now")!.textContent).toBe("2 Middle");
  expect(document.querySelector("[data-sv-play]")!.getAttribute("aria-label")).toBe("Pause Fractions");
  expect(document.querySelector("#sv-bar .sv-bar__chapter")!.textContent).toBe("Middle");
  document.querySelector<HTMLButtonElement>(".sv-bar__close")!.click();
  flushSync();
  expect(document.querySelector(".sv-bar")).toBeNull();
  expect(document.querySelector("[aria-current]")).toBeNull();
});

test("searches the transcript and plays from a line", async () => {
  const cues = ["Hello there", "Fractions are fun"].map((text, index) => ({ start: index * 9, end: 9, speaker: "Ada", text }));
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ cues })));
  document.body.innerHTML = "";
  const transcript = mount(Transcript, { target: document.body, props: { episode, page: "/t/" } });
  await vi.waitFor(() => expect(document.querySelectorAll(".sv-line")).toHaveLength(2));
  const search = document.querySelector<HTMLInputElement>("input[type=search]")!;
  search.value = "fun";
  search.dispatchEvent(new Event("input", { bubbles: true }));
  await tick();
  const lines = document.querySelectorAll<HTMLButtonElement>(".sv-line");
  expect(lines).toHaveLength(1);
  lines[0]!.click();
  expect(player.time).toBe(9);
  await unmount(transcript);
});

test("the transcript scrolls to the line that plays", async () => {
  const cues = ["Hello there", "Fractions are fun"].map((text, index) => ({ start: index * 9, end: 9, speaker: "Ada", text }));
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ cues })));
  document.body.innerHTML = "";
  const transcript = mount(Transcript, { target: document.body, props: { episode, page: "" } });
  await vi.waitFor(() => expect(document.querySelectorAll(".sv-line")).toHaveLength(2));
  const list = document.querySelector<HTMLElement>(".sv-transcript__list")!;
  const line = document.querySelectorAll<HTMLElement>(".sv-line")[1]!;
  // The list lies far down the page, the line far down the list.
  Object.defineProperties(list, { offsetTop: { value: 1500 }, clientHeight: { value: 600 }, scrollTo: { value: vi.fn() } });
  Object.defineProperty(line, "offsetTop", { value: 2000 });
  line.click();
  flushSync();
  expect(list.scrollTo).toHaveBeenLastCalledWith(expect.objectContaining({ top: 1800 }));
  await unmount(transcript);
});

test("shows the pictures of a gallery and gives the focus back", async () => {
  const link = (name: string) => `<li><a class="cast-gallery-link" href="/${name}.jpg" data-caption="${name}"><img alt="${name}"></a></li>`;
  document.body.innerHTML = `<div class="cast-gallery"><ul>${link("one")}${link("two")}</ul></div>`;
  const second = document.querySelectorAll<HTMLAnchorElement>("a")[1]!;
  openLightbox(second);
  flushSync();
  const image = () => document.querySelector<HTMLImageElement>("dialog img")!;
  expect(image().alt).toBe("two");
  document.querySelector("dialog")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
  await tick();
  expect(image().alt).toBe("one");
  document.querySelector<HTMLButtonElement>(".sv-lightbox__close")!.click();
  await vi.waitFor(() => expect(document.querySelector("dialog")).toBeNull());
  expect(document.activeElement).toBe(second);
});

test("suggests titles and opens them with the keyboard", async () => {
  const suggestions = [{ id: 1, title: "Fractions", url: "#fractions", visible_date: "2026-01-02T10:00:00Z" }];
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ query: "fr", suggestions })));
  document.body.innerHTML = "<form><span><input type=search></span></form>";
  const input = document.querySelector("input")!;
  const remove = suggestTitles(input, "/suggest/");
  flushSync();
  input.value = "fr";
  input.dispatchEvent(new Event("input"));
  await vi.waitFor(() => expect(input.getAttribute("aria-expanded")).toBe("true"));
  expect(String(vi.mocked(fetch).mock.calls[0]![0])).toContain("/suggest/?search=fr");
  input.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", cancelable: true }));
  flushSync();
  expect(input.getAttribute("aria-activedescendant")).toBe("sv-suggestions-0");
  const open = vi.spyOn(document.querySelector("[role=option] a") as HTMLAnchorElement, "click");
  input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", cancelable: true }));
  expect(open).toHaveBeenCalled();
  remove();
});

test("Enter searches again once the text of a chosen suggestion was changed", async () => {
  const suggestions = [{ id: 1, title: "Fractions", url: "#fractions", visible_date: "2026-01-02T10:00:00Z" }];
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ suggestions })));
  document.body.innerHTML = "<form><span><input type=search></span></form>";
  const input = document.querySelector("input")!;
  const remove = suggestTitles(input, "/suggest/");
  flushSync();
  const type = (text: string) => {
    input.value = text;
    input.dispatchEvent(new Event("input"));
  };
  const press = (key: string) => {
    const event = new KeyboardEvent("keydown", { key, cancelable: true });
    input.dispatchEvent(event);
    flushSync();
    return event.defaultPrevented;
  };
  for (const changed of ["f", "fra"]) {
    type("fr");
    await vi.waitFor(() => expect(input.getAttribute("aria-expanded")).toBe("true"));
    press("ArrowDown");
    expect(input.hasAttribute("aria-activedescendant")).toBe(true);
    type(changed);
    expect(press("Enter")).toBe(false);
    expect(input.hasAttribute("aria-activedescendant")).toBe(false);
  }
  // The text is too short for suggestions now.
  type("f");
  await vi.waitFor(() => expect(input.getAttribute("aria-expanded")).toBe("false"));
  expect(press("Enter")).toBe(false);
  remove();
});

test("suggested titles and the bar stay in the previewed theme", async () => {
  document.body.dataset.svPage = "svelte";
  history.replaceState(null, "", "/show/?theme=svelte");
  expect(keepPreview("/show/one/?a=b#c")).toBe("http://localhost:3000/show/one/?a=b&theme=svelte#c");
  expect(keepPreview("https://example.com/")).toBe("https://example.com/");
  const suggestions = [{ id: 1, title: "Fractions", url: "/fractions/", visible_date: "2026-01-02T10:00:00Z" }];
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ suggestions })));
  document.body.innerHTML = "<form><span><input type=search></span></form>";
  const input = document.querySelector("input")!;
  const remove = suggestTitles(input, "/suggest/");
  const bar = mount(Bar, { target: document.body });
  player.play(episode);
  flushSync();
  input.value = "fr";
  input.dispatchEvent(new Event("input"));
  await vi.waitFor(() => expect(document.querySelector("[role=option] a")).not.toBeNull());
  const links = [...document.querySelectorAll("[role=option] a, .sv-bar__title")].map((link) => link.getAttribute("href"));
  expect(links).toEqual(Array(2).fill("http://localhost:3000/fractions/?theme=svelte"));
  history.replaceState(null, "", "/show/");
  expect(keepPreview("/show/one/")).toBe("/show/one/");
  remove();
  await unmount(bar);
});

test("a copied link names the moment", async () => {
  const writeText = vi.fn(async () => {});
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  document.body.innerHTML = `<script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script><div data-sv-player="7"></div>`;
  mountIslands();
  flushSync();
  const button = document.querySelector<HTMLButtonElement>(".sv-tool--text")!;
  button.click();
  playFrom("7", 130.6);
  flushSync();
  button.click();
  const address = "http://localhost:3000/fractions/";
  expect(writeText.mock.calls).toEqual([[address], [`${address}?t=130`]]);
  await vi.waitFor(() => expect(button.textContent).toBe("Link copied"));
  vi.unstubAllGlobals();
});

test("a link copied from a further audio of the page names that audio", async () => {
  const writeText = vi.fn(async () => {});
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  const extra = { ...episode, audioId: 8, isExtra: true };
  document.body.innerHTML = `<script type="application/json" id="sv-audio-8">${JSON.stringify(extra)}</script><div data-sv-player="8"></div>`;
  mountIslands();
  flushSync();
  const button = document.querySelector<HTMLButtonElement>(".sv-tool--text")!;
  // Without a time the link would mean the main audio.
  button.click();
  playFrom("8", 81);
  flushSync();
  button.click();
  const address = "http://localhost:3000/fractions/";
  expect(writeText.mock.calls).toEqual([[`${address}?t=0&audio=8`], [`${address}?t=81&audio=8`]]);
  vi.unstubAllGlobals();
});

test.each([
  ["on the page of the episode", "/fractions/?theme=svelte", {}, true],
  ["in a new tab", "/fractions/", { metaKey: true }, false],
  ["on another page with the same audio", "/show/", {}, false],
])("the title in the bar leads back to the player instead of loading the page again: %s", async (_, address, keys, stays) => {
  history.replaceState(null, "", address);
  document.body.innerHTML = [8, 7]
    .map((id) => `<div data-sv-player="${id}" id="p${id}"><button class="sv-play"></button></div>`)
    .join("");
  const bar = mount(Bar, { target: document.body });
  player.play(episode);
  flushSync();
  const scrolled: string[] = [];
  Element.prototype.scrollIntoView = function () {
    scrolled.push(this.id);
  };
  const click = new MouseEvent("click", { bubbles: true, cancelable: true, ...keys });
  // jsdom cannot open links.
  let wasPrevented = false;
  window.addEventListener("click", () => ((wasPrevented = click.defaultPrevented), click.preventDefault()), { once: true });
  document.querySelector(".sv-bar__title")!.dispatchEvent(click);
  expect(wasPrevented).toBe(stays);
  expect(scrolled).toEqual(stays ? ["p7"] : []);
  expect(document.activeElement === document.querySelector("#p7 .sv-play")).toBe(stays);
  await unmount(bar);
});

test("the controls continue where the listener stopped after the bar was closed", () => {
  document.body.innerHTML = `<script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script><div data-sv-player="7"></div>`;
  mountIslands();
  playFrom("7", 130);
  flushSync();
  player.close();
  flushSync();
  expect(document.querySelector(".sv-player__times span")!.textContent).toBe("2:10");
});

test("the whole page follows the finger on the slider, the audio only its end", () => {
  document.body.innerHTML = `
    <script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script><div data-sv-player="7"></div>
    <ol data-sv-chapters="7"><li><a data-sv-seek="0">Hello</a></li><li><a data-sv-seek="120">Middle</a></li></ol>`;
  mountIslands();
  playFrom("7", 10);
  flushSync();
  const slider = document.querySelector<HTMLInputElement>("[data-sv-player] input")!;
  const shown = () => [document.querySelector(".sv-player__times span")!.textContent, document.querySelector("[aria-current]")!.textContent];
  slider.value = "125";
  slider.dispatchEvent(new Event("input", { bubbles: true }));
  flushSync();
  expect(shown()).toEqual(["2:05", "Middle"]);
  expect(player.time).toBe(10);
  slider.dispatchEvent(new Event("pointercancel", { bubbles: true }));
  flushSync();
  expect(shown()).toEqual(["0:10", "Hello"]);
  slider.value = "125";
  slider.dispatchEvent(new Event("input", { bubbles: true }));
  slider.dispatchEvent(new Event("pointerup", { bubbles: true }));
  flushSync();
  expect(player.time).toBe(125);
  expect(player.dragged).toBeUndefined();
});

test("dragging the position back to where it was lets it follow the audio again", () => {
  document.body.innerHTML = `<script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script><div data-sv-player="7"></div>`;
  mountIslands();
  playFrom("7", 100);
  flushSync();
  const slider = document.querySelector<HTMLInputElement>("[data-sv-player] input")!;
  for (const value of ["150", "100"]) {
    slider.value = value;
    slider.dispatchEvent(new Event("input", { bubbles: true }));
  }
  slider.dispatchEvent(new Event("pointerup", { bubbles: true }));
  player.seek(200);
  flushSync();
  expect(slider.value).toBe("200");
});

test("shows lines of a transcript that begin at the same moment", async () => {
  const cues = ["One", "Two", "Three"].map((text, index) => ({ start: 0, end: 9, speaker: index ? "Ben" : "Ada", text }));
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ cues })));
  document.body.innerHTML = "";
  const transcript = mount(Transcript, { target: document.body, props: { episode, page: "" } });
  await vi.waitFor(() => expect(document.querySelectorAll(".sv-line")).toHaveLength(3));
  await unmount(transcript);
});

test("a change of the page closes the picture view", async () => {
  document.body.innerHTML = `<div class="cast-gallery"><a class="cast-gallery-link" href="/one.jpg"><img alt="one"></a></div>`;
  openLightbox(document.querySelector("a")!);
  flushSync();
  closeLightbox();
  await vi.waitFor(() => expect(document.querySelector("dialog")).toBeNull());
});

test("suggestions that arrive after the field was left stay hidden", async () => {
  const suggestions = [{ id: 1, title: "Fractions", url: "#", visible_date: "2026-01-02T10:00:00Z" }];
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ suggestions })));
  document.body.innerHTML = "<form><span><input type=search></span></form>";
  const input = document.querySelector("input")!;
  const remove = suggestTitles(input, "/suggest/");
  flushSync();
  input.value = "fr";
  input.dispatchEvent(new Event("input"));
  input.dispatchEvent(new FocusEvent("blur"));
  await new Promise((resolve) => setTimeout(resolve, 200));
  expect(input.getAttribute("aria-expanded")).toBe("false");
  remove();
});
