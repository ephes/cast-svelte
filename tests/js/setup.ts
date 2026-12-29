import { vi } from "vitest";

/** jsdom has no media playback. This stands in for the browser's audio element. */
export function fakeMedia(): void {
  const prototype = HTMLMediaElement.prototype;
  vi.spyOn(prototype, "load").mockImplementation(() => {});
  vi.spyOn(prototype, "play").mockImplementation(function (this: HTMLMediaElement) {
    this.dispatchEvent(new Event("playing"));
    return Promise.resolve();
  });
  vi.spyOn(prototype, "pause").mockImplementation(function (this: HTMLMediaElement) {
    this.dispatchEvent(new Event("pause"));
  });
}

export const episode = {
  audioId: 7,
  title: "Fractions",
  show: "Ground Loop",
  duration: 600,
  permalink: "http://localhost:3000/fractions/",
  poster: "",
  sources: [{ type: "audio/mp4", src: "http://localhost:3000/7.m4a" }],
  chapters: [
    { start: 0, title: "Hello" },
    { start: 120, title: "Middle" },
  ],
  transcript: { url: "/transcript/7/" },
};
