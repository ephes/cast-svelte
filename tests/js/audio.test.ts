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

test("a jump to the start counts, also right before the player is closed", () => {
  const jumps = [
    () => player.seek(0),
    () => player.skip(-200),
    // From a chapter or the slider while the episode is not loaded.
    () => (player.close(), player.play(episode, 0)),
  ];
  for (const jump of jumps) {
    player.play(episode, 130);
    player.pause();
    expect(savedPosition(7)).toBe(130);
    jump();
    player.close();
    expect(savedPosition(7)).toBe(0);
  }
});

test("a time of zero that nobody chose keeps the remembered position", () => {
  player.play(episode, 130);
  player.close();
  player.play(episode);
  const audio = vi.mocked(HTMLMediaElement.prototype.play).mock.contexts.at(-1) as HTMLAudioElement;
  audio.currentTime = 0;
  for (const name of ["loadedmetadata", "timeupdate"]) audio.dispatchEvent(new Event(name));
  audio.currentTime = 0;
  audio.dispatchEvent(new Event("timeupdate"));
  expect(player.time).toBe(0);
  player.pause();
  player.close();
  expect(savedPosition(7)).toBe(130);
});

describe("a link to the start", () => {
  const other = { ...episode, audioId: 8 };
  beforeEach(() => {
    player.play(episode, 130);
    player.close();
  });

  test("keeps the remembered position until the listener plays", () => {
    player.open(episode, 0);
    window.dispatchEvent(new Event("pagehide"));
    player.close();
    expect(savedPosition(7)).toBe(130);
    // The link is over with that.
    player.play(episode);
    expect(player.time).toBe(130);
  });

  test("counts once the listener plays, also right before the player is closed", () => {
    player.open(episode, 0);
    player.play(episode);
    player.close();
    expect(savedPosition(7)).toBe(0);
  });

  test("counts for the episode it waited in while another one was loaded", () => {
    player.play(other, 40);
    player.open(episode, 0);
    expect(savedPosition(7)).toBe(130);
    player.play(episode);
    player.close();
    expect([savedPosition(7), savedPosition(8)]).toEqual([0, 40]);
  });

  test("counts for the next try after the audio could not be loaded", () => {
    player.open(episode, 0);
    player.failed = true;
    player.play(episode);
    player.close();
    expect(savedPosition(7)).toBe(0);
  });

  test("keeps the remembered position also while the episode is loaded and paused", () => {
    player.play(episode);
    player.pause();
    player.open(episode, 0);
    expect([player.time, savedPosition(7)]).toEqual([0, 130]);
    player.close();
    expect(savedPosition(7)).toBe(130);
    player.play(episode);
    player.pause();
    player.open(episode, 0);
    player.play(episode);
    player.close();
    expect(savedPosition(7)).toBe(0);
  });

  test("says nothing about another episode", () => {
    player.play(other, 40);
    player.close();
    player.open(episode, 0);
    player.play(other);
    player.close();
    expect([savedPosition(7), savedPosition(8)]).toEqual([130, 40]);
  });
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

describe("audio files that do not work", () => {
  const twoFiles = { ...episode, sources: [...episode.sources, { type: "audio/mpeg", src: "http://localhost:3000/7.mp3" }] };

  /** The file loads until one of the returned functions decides its fate, as in a browser. */
  function slowMedia() {
    const play = vi.mocked(HTMLMediaElement.prototype.play);
    let reject = (_: Error) => {};
    play.mockImplementation(() => new Promise((_, no) => (reject = no)));
    const audio = () => play.mock.contexts.at(-1) as HTMLAudioElement;
    return {
      play,
      file: () => audio().src.split("/").at(-1),
      works() {
        for (const name of ["loadedmetadata", "playing"]) audio().dispatchEvent(new Event(name));
      },
      ends(at: number) {
        audio().currentTime = at;
        for (const name of ["timeupdate", "pause", "ended"]) audio().dispatchEvent(new Event(name));
      },
      async fails() {
        // WebKit rejects before the event, Chromium with it.
        reject(new DOMException("", "NotSupportedError"));
        await Promise.resolve();
        audio().dispatchEvent(new Event("error"));
      },
    };
  }

  test("the next file plays at the same position", async () => {
    const media = slowMedia();
    player.play(twoFiles, 90);
    expect(media.file()).toBe("7.m4a");
    await media.fails();
    expect([media.file(), media.play.mock.calls.length]).toEqual(["7.mp3", 2]);
    expect([player.time, player.loading, player.failed]).toEqual([90, true, false]);
  });

  test("the next file waits when the listener has paused", async () => {
    const media = slowMedia();
    player.play(twoFiles);
    player.pause();
    await media.fails();
    expect([media.file(), media.play.mock.calls.length]).toEqual(["7.mp3", 1]);
    expect([player.loading, player.failed]).toEqual([false, false]);
  });

  test("the failure of the last file is reported, and the next try begins with the first", async () => {
    const media = slowMedia();
    player.play(twoFiles, 20);
    await media.fails();
    await media.fails();
    expect([player.failed, player.loading]).toEqual([true, false]);
    player.play(twoFiles);
    expect([media.file(), player.failed, player.time]).toEqual(["7.m4a", false, 20]);
  });

  test("a file that breaks during playback is reported and continues there", async () => {
    const media = slowMedia();
    player.play(twoFiles, 90);
    media.works();
    await media.fails();
    expect([media.file(), player.failed, player.playing]).toEqual(["7.m4a", true, false]);
    player.play(twoFiles);
    expect([media.file(), player.failed, player.time]).toEqual(["7.m4a", false, 90]);
  });

  test("a position chosen after a failure counts for the next try", async () => {
    const media = slowMedia();
    player.play(twoFiles, 90);
    media.works();
    const audio = media.play.mock.contexts.at(-1) as HTMLAudioElement;
    Object.defineProperty(audio, "readyState", { value: HTMLMediaElement.HAVE_METADATA, configurable: true });
    media.ends(200);
    player.skip(30);
    // The browser cannot go there with what it has.
    audio.dispatchEvent(new Event("timeupdate"));
    Reflect.deleteProperty(audio, "readyState");
    expect([audio.currentTime, player.time]).toEqual([200, 230]);
    player.play(twoFiles);
    expect(player.time).toBe(230);
  });

  test("an end long before the end of the episode is a broken connection, as WebKit reports it", () => {
    const media = slowMedia();
    player.play(twoFiles, 90);
    media.works();
    media.ends(200);
    expect([player.failed, player.time, savedPosition(7)]).toEqual([true, 200, 200]);
    player.play(twoFiles);
    expect([player.failed, player.time]).toEqual([false, 200]);
    // Without playback before, for example at a position that a cut off file does not have.
    media.ends(200);
    expect([media.file(), player.failed]).toEqual(["7.m4a", true]);
    player.play(twoFiles);
    media.works();
    media.ends(599);
    expect([player.failed, player.time, savedPosition(7)]).toEqual([false, 0, 0]);
  });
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
