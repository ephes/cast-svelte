import { chapterAt, player, playLabel, savedPosition } from "../../cast_svelte/static/src/js/audio.svelte";
import { episode, fakeMedia } from "./setup";

beforeEach(() => {
  fakeMedia();
  localStorage.clear();
});
afterEach(() => player.close());

test("plays and pauses the same episode", () => {
  expect(playLabel(episode)).toBe("Play Fractions");
  player.toggle(episode);
  expect(player.playing).toBe(true);
  expect(playLabel(episode)).toBe("Pause Fractions");
  player.toggle(episode);
  expect(player.playing).toBe(false);
});

test("continues where the listener stopped", () => {
  player.play(episode, 130);
  player.pause();
  expect(savedPosition(7)).toBe(130);
  player.close();
  player.play(episode);
  expect(player.time).toBe(130);
});

test("starts a finished episode again", () => {
  player.play(episode, 595);
  player.close();
  player.play(episode);
  expect(player.time).toBe(0);
});

test("remembers the last 50 episodes", () => {
  for (let audioId = 1; audioId <= 52; audioId++) {
    player.play({ ...episode, audioId }, 100);
    player.close();
  }
  expect(savedPosition(2)).toBe(0);
  expect(savedPosition(3)).toBe(100);
  expect(savedPosition(52)).toBe(100);
});

test("survives broken storage", () => {
  localStorage.setItem("cast-svelte:player", '{"positions": {"7": 5}, "rate": "x"}');
  expect(savedPosition(7)).toBe(0);
  localStorage.setItem("cast-svelte:player", "nonsense");
  expect(savedPosition(7)).toBe(0);
});

test("a failed source is reported and can be tried again", () => {
  const created = vi.spyOn(document, "createElement");
  player.play(episode, 20);
  const source = created.mock.results.map((result) => result.value).find((element) => element.tagName === "SOURCE");
  source.dispatchEvent(new Event("error"));
  expect(player.failed).toBe(true);
  player.play(episode);
  expect(player.failed).toBe(false);
  expect(player.time).toBe(20);
});

test("finds the chapter of a moment", () => {
  expect([0, 119, 120, 500].map((time) => chapterAt(episode.chapters, time))).toEqual([0, 0, 1, 1]);
  expect(chapterAt([{ start: 10, title: "Late" }], 5)).toBe(-1);
});

test("each episode starts at its own position after another one failed", () => {
  player.play({ ...episode, audioId: 8 }, 40);
  player.close();
  player.play(episode, 200);
  player.failed = true;
  player.play({ ...episode, audioId: 8 });
  expect(player.time).toBe(40);
});

test("a link to a moment does not replace the remembered position until it plays", () => {
  player.play(episode, 300);
  player.close();
  player.open(episode, 60);
  window.dispatchEvent(new Event("pagehide"));
  expect(savedPosition(7)).toBe(300);
  player.play(episode);
  player.pause();
  expect(savedPosition(7)).toBe(60);
});

test("a link to a moment moves the loaded episode, and waits in another one until that one plays", () => {
  const other = { ...episode, audioId: 8 };
  player.play(episode, 300);
  player.open(episode, 60);
  expect([player.time, player.playing]).toEqual([60, true]);
  player.open(other, 90);
  expect([player.episode?.audioId, player.time, player.startOf(other)]).toEqual([7, 60, 90]);
  player.play(other);
  expect([player.episode?.audioId, player.time]).toEqual([8, 90]);
  // The link counts once. After that the listener continues where they stopped.
  player.seek(200);
  player.close();
  expect(player.startOf(other)).toBe(200);
});

test("keeps the playback speed for the next visit", async () => {
  player.play(episode);
  player.changeRate();
  expect(player.rate).toBe(1.25);
  vi.resetModules();
  const { player: next } = await import("../../cast_svelte/static/src/js/audio.svelte");
  expect(next.rate).toBe(1.25);
});
