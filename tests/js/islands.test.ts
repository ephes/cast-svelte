import { flushSync } from "svelte";
import { player } from "../../cast_svelte/static/src/js/audio.svelte";
import { mountIslands, openMoment, playFrom, unmountIslands } from "../../cast_svelte/static/src/js/islands.svelte";
import { PATHS } from "../../cast_svelte/static/src/js/Icon.svelte";
import { episode, fakeMedia } from "./setup";

const other = { ...episode, audioId: 8, title: "Decimals", isExtra: true };
const time = () => document.querySelector("[data-sv-player] .sv-player__times span")!.textContent;

beforeEach(() => {
  fakeMedia();
  localStorage.clear();
  document.body.innerHTML = `
    <script type="application/json" id="sv-audio-7">${JSON.stringify(episode)}</script>
    <script type="application/json" id="sv-audio-8">${JSON.stringify(other)}</script>
    <div data-sv-player="7"></div><div id="sv-bar"></div>
    <div data-sv-chapters="7"><svg class="sv-mobile"><g class="w">
      <a id="left" data-sv-seek="0"></a><a id="right" data-sv-seek="120"></a></g></svg></div>`;
  // jsdom does not lay out SVG.
  document.querySelector<SVGGElement>(".w")!.getScreenCTM = () => ({ e: 0 }) as DOMMatrix;
  history.replaceState(null, "", "/fractions/?t=2:05");
  mountIslands();
  flushSync();
});
afterEach(() => {
  unmountIslands();
  player.close();
  flushSync();
});

// The bar is mounted once and then stays, so this test comes first.
test("the bar appears when the controls of the page start playback", () => {
  expect(document.querySelector(".sv-bar")).toBeNull();
  document.querySelector<HTMLButtonElement>("[data-sv-player] .sv-play")!.click();
  flushSync();
  expect(document.querySelector("#sv-bar .sv-bar__title")!.textContent).toBe("Fractions");
});

test("a play button of a list shows what it does now", () => {
  unmountIslands();
  document.body.insertAdjacentHTML("beforeend", `<button data-sv-play="7"><svg><path d="${PATHS.play}"/></svg></button>`);
  mountIslands();
  flushSync();
  const button = document.querySelector("button[data-sv-play]")!;
  const shown = () => (flushSync(), [button.getAttribute("aria-label"), button.querySelector("path")!.getAttribute("d")]);
  expect(shown()).toEqual(["Play Fractions", PATHS.play]);
  playFrom("7", 18);
  expect(shown()).toEqual(["Pause Fractions", PATHS.pause]);
  player.pause();
  expect(shown()).toEqual(["Play Fractions", PATHS.play]);
});

test("a link to a moment opens it without playing", () => {
  openMoment(false);
  flushSync();
  expect([time(), player.playing]).toEqual(["2:05", false]);
});

test("a link to a moment moves the running episode, going back does not", () => {
  playFrom("7", 18);
  openMoment(false);
  flushSync();
  expect([time(), player.playing]).toEqual(["2:05", true]);
  player.seek(300);
  openMoment(true);
  flushSync();
  expect(time()).toBe("5:00");
});

test.each([
  ["?t=81&audio=8", 8, 81],
  ["?t=81&audio=7", 7, 81],
  // Links from before had no id, and they mean the audio that the page is about.
  ["?t=81", 7, 81],
])("the link %s opens the audio it names", (address, audioId, seconds) => {
  document.querySelector("[data-sv-player]")!.insertAdjacentHTML("afterend", `<div data-sv-player="8"></div>`);
  history.replaceState(null, "", address);
  openMoment(false);
  expect([player.episode?.audioId, player.time]).toEqual([audioId, seconds]);
});

test("a link to an audio that the page does not have moves no other one", () => {
  history.replaceState(null, "", "?t=81&audio=99");
  openMoment(false);
  expect(player.episode).toBeNull();
});

test("a link to a moment of another episode waits while one is running", () => {
  playFrom("8", 18);
  openMoment(false);
  flushSync();
  expect([time(), player.episode?.audioId, player.time]).toEqual(["2:05", 8, 18]);
  document.querySelector<HTMLButtonElement>("[data-sv-player] .sv-play")!.click();
  expect([player.episode?.audioId, player.time]).toEqual([7, 125]);
});

test("the leaf of the running chapter pulls at the mobile", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  const arm = document.querySelector<SVGGElement>(".w")!;
  document.getElementById("left")!.getBoundingClientRect = () => ({ left: -50, width: 10 }) as DOMRect;
  document.getElementById("right")!.getBoundingClientRect = () => ({ left: 40, width: 10 }) as DOMRect;
  const angle = () => Number(arm.getAttribute("transform")?.slice(7, -1) ?? 0);
  playFrom("7", 130);
  flushSync();
  await vi.waitFor(() => (flushSync(), expect(angle()).toBeGreaterThan(1)));
  player.seek(10);
  flushSync();
  await vi.waitFor(() => (flushSync(), expect(angle()).toBeLessThan(-1)));
  vi.unstubAllGlobals();
});
