/** Mounts the Svelte components into the server's HTML and removes them when the page changes. */
import { mount, unmount, type Component } from "svelte";
import { chapterAt, player, playLabel, type Episode } from "./audio.svelte";
import Bar from "./Bar.svelte";
import Controls from "./Controls.svelte";
import { PATHS } from "./Icon.svelte";
import { watch } from "./inview.svelte";
import { pull, stopSwinging } from "./swing.svelte";
import { parseTime } from "./time";

let mounted: (() => void)[] = [];

/** The data of the audio with this id, as the server wrote it into the page. */
export function readEpisode(audioId: string | undefined): Episode | undefined {
  const data = audioId && document.getElementById(`sv-audio-${audioId}`)?.textContent;
  return data ? (JSON.parse(data) as Episode) : undefined;
}

function keep<Props extends Record<string, unknown>>(component: Component<Props>, target: Element, props: Props): void {
  const instance = mount(component, { target, props });
  mounted.push(() => void unmount(instance));
}

/** Play buttons of the list say and show what they do now. */
function labelButtons(): void {
  for (const button of document.querySelectorAll<HTMLElement>("button[data-sv-play]")) {
    const episode = readEpisode(button.dataset.svPlay);
    if (!episode) continue;
    $effect(() => {
      button.setAttribute("aria-label", playLabel(episode));
      const active = player.isCurrent(episode) && (player.playing || player.loading);
      button.querySelector("path")?.setAttribute("d", PATHS[active ? "pause" : "play"]);
    });
  }
}

/** Chapters in lists and in the mobile show where playback is. */
function markChapters(): void {
  for (const group of document.querySelectorAll<HTMLElement>("[data-sv-chapters]")) {
    const episode = readEpisode(group.dataset.svChapters);
    if (!episode) continue;
    // The leaves of a mobile are in the order of its arms, not of the chapters.
    const startOf = (link: Element) => Number(link.getAttribute("data-sv-seek"));
    const links = [...group.querySelectorAll("[data-sv-seek]")].sort((a, b) => startOf(a) - startOf(b));
    const starts = links.map((link) => ({ start: startOf(link), title: "" }));
    const time = $derived(player.shownTime(episode));
    const current = $derived(time === undefined ? -1 : chapterAt(starts, time));
    $effect(() => {
      const link = links[current];
      if (!link) return;
      link.setAttribute("aria-current", "true");
      const isLeaf = !!link.closest(".sv-mobile");
      if (isLeaf) pull("chapter", link);
      return () => {
        link.removeAttribute("aria-current");
        if (isLeaf) pull("chapter", undefined);
      };
    });
  }
}

type TranscriptComponent = typeof import("./Transcript.svelte").default;

/** The transcript replaces the link to its page once the reader opens it. */
export function openTranscript(target: HTMLElement, Transcript: TranscriptComponent): void {
  const episode = readEpisode(target.dataset.svTranscript);
  // The page can have changed meanwhile.
  if (!episode || !target.isConnected) return;
  const page = target.querySelector("a")?.getAttribute("href") ?? "";
  target.replaceChildren();
  keep(Transcript, target, { episode, page });
}

export function mountIslands(): void {
  for (const target of document.querySelectorAll<HTMLElement>("[data-sv-player]")) {
    const episode = readEpisode(target.dataset.svPlayer);
    if (!episode) continue;
    // Same size as the server's controls, so nothing moves.
    target.replaceChildren();
    keep(Controls, target, { episode });
    mounted.push(watch(target, episode.audioId));
  }
  mounted.push(
    $effect.root(() => {
      labelButtons();
      markChapters();
    }),
  );
}

export function unmountIslands(): void {
  for (const remove of mounted) remove();
  mounted = [];
  stopSwinging();
}

let hasBar = false;
function showBar(): void {
  const target = document.getElementById("sv-bar");
  if (hasBar || !target) return;
  hasBar = true;
  mount(Bar, { target });
}

export function toggle(audioId: string | undefined): void {
  const episode = readEpisode(audioId);
  if (!episode) return;
  showBar();
  player.toggle(episode);
}

export function playFrom(audioId: string | undefined, time: number): void {
  const episode = readEpisode(audioId);
  if (!episode) return;
  showBar();
  player.play(episode, time);
}

/**
 * A link with `?t=` opens the episode at this moment. Playing needs a click: browsers block sound before one.
 * `?audio=` names a further audio of the page.
 * Going back to such an address is no such wish: the loaded episode stays where it is.
 */
export function openMoment(isHistory: boolean): void {
  player.linked = undefined;
  const params = new URLSearchParams(location.search);
  const time = parseTime(params.get("t"));
  const audioId = params.get("audio");
  const players = [...document.querySelectorAll<HTMLElement>("[data-sv-player]")];
  const target = audioId ? players.find((player) => player.dataset.svPlayer === audioId) : players[0];
  if (time === undefined || !target) return;
  const episode = readEpisode(target.dataset.svPlayer);
  if (episode && !(isHistory && player.isCurrent(episode))) player.open(episode, time);
}

// The controls of an episode start playback themselves.
$effect.root(() => {
  $effect(() => {
    if (player.playing) showBar();
  });
});

/** Whether a page change would interrupt an episode: it was started and not closed. */
export function isPlaying(): boolean {
  return hasBar && player.episode !== null;
}
