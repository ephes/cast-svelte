/** The one audio player of the site: every play button, the player and the bar show this state. */
import { t } from "./texts";

export interface Chapter {
  start: number;
  title: string;
}

/** django-cast's player payload (`cast.player.build_player_payload`) plus the name of the show. */
export interface Episode {
  audioId: number;
  title: string;
  show: string;
  duration: number | null;
  permalink?: string;
  poster: string;
  sources: { type: string; src: string }[];
  chapters: Chapter[];
  transcript: { url: string } | null;
  /** A further audio in the text, not the one the page is about. */
  isExtra?: boolean;
}

const STORE = "cast-svelte:player";
export const RATES = [1, 1.25, 1.5, 1.75, 2, 0.75];
const REMEMBERED_EPISODES = 50;
/** An episode this close to its end starts again from the beginning. */
const FINISHED_SECONDS = 15;

interface Saved {
  rate?: number;
  /** Pairs of audio id and seconds, the last played episode at the end. */
  positions?: [number, number][];
}

function readSaved(): Saved {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE) || "{}");
    return saved && typeof saved === "object" ? saved : {};
  } catch {
    return {};
  }
}

function save(changes: Saved): void {
  try {
    localStorage.setItem(STORE, JSON.stringify({ ...readSaved(), ...changes }));
  } catch {
    // Without storage an episode starts from the beginning.
  }
}

function savePosition(audioId: number, position: number): void {
  const { positions } = readSaved();
  const others = Array.isArray(positions) ? positions.filter(([id]) => id !== audioId) : [];
  if (position) others.push([audioId, position]);
  save({ positions: others.slice(-REMEMBERED_EPISODES) });
}

export function savedPosition(audioId: number): number {
  const positions = readSaved().positions;
  const position = Array.isArray(positions) ? positions.find(([id]) => id === audioId)?.[1] : 0;
  return typeof position === "number" && position > 0 ? position : 0;
}

export function chapterAt(chapters: Chapter[], time: number): number {
  return chapters.findLastIndex((chapter) => chapter.start <= time);
}

class Player {
  episode = $state.raw<Episode | null>(null);
  playing = $state(false);
  loading = $state(false);
  failed = $state(false);
  time = $state(0);
  duration = $state(0);
  rate = $state(1);
  muted = $state(false);
  /** Where the finger is on the slider of an episode. The audio jumps there at the end of the drag. */
  dragged = $state.raw<{ audioId: number; time: number }>();
  /** Where a link asked an episode to begin while another one was loaded. */
  linked = $state.raw<{ audioId: number; time: number }>();

  #audio: HTMLAudioElement | undefined;
  /** Where playback begins once the browser knows the file. */
  #startAt: number | undefined;
  /** The file of the episode that is loaded, counted in its `sources`. */
  #source = 0;
  /** Whether this file has played. */
  #heard = false;
  #savedAt = 0;
  /** Whether the listener played or moved the episode. A link to a moment alone is no progress. */
  #moved = false;
  /** Whether a link asked the loaded episode to begin at its start. This counts once the listener plays it. */
  #fromStart = false;

  constructor() {
    const rate = readSaved().rate;
    if (rate && RATES.includes(rate)) this.rate = rate;
  }

  isCurrent(episode: Episode): boolean {
    return this.episode?.audioId === episode.audioId;
  }

  /** The moment that the page shows: below the finger during a drag, else where playback is. */
  shownTime(episode: Episode): number | undefined {
    if (this.dragged?.audioId === episode.audioId) return this.dragged.time;
    return this.isCurrent(episode) ? this.time : undefined;
  }

  /** Where an episode begins that is not loaded yet. */
  startOf(episode: Episode): number {
    return this.linked?.audioId === episode.audioId ? this.linked.time : savedPosition(episode.audioId);
  }

  toggle(episode: Episode): void {
    if (this.isCurrent(episode) && (this.playing || this.loading)) this.pause();
    else this.play(episode);
  }

  play(episode: Episode, at?: number): void {
    if (!this.isCurrent(episode)) this.#load(episode, at);
    else if (this.failed) this.#load(episode, at ?? this.time);
    else if (at !== undefined) this.seek(at);
    this.#moved = true;
    if (at !== undefined || this.#fromStart) this.#remember(true);
    this.#fromStart = false;
    const audio = this.#element();
    this.failed = false;
    this.loading = audio.readyState < HTMLMediaElement.HAVE_FUTURE_DATA;
    const attempt = audio.play();
    attempt?.catch((error: DOMException) => {
      // A newer source or a pause ended this attempt; only its own failure counts. An unusable file is
      // also an "error" of the audio element, which knows whether another file is left.
      if (["AbortError", "NotSupportedError"].includes(error.name) || !this.isCurrent(episode)) return;
      this.loading = false;
      if (error.name !== "NotAllowedError") this.failed = true;
    });
  }

  /** A link asks for a moment of the episode. It never starts playback, and another loaded episode goes on. */
  open(episode: Episode, at: number): void {
    if (this.isCurrent(episode)) {
      if (this.playing || this.loading) return this.seek(at);
      this.#moveTo(at);
      this.#moved = false;
      this.#fromStart = at < 1;
    } else {
      this.linked = { audioId: episode.audioId, time: at };
      if (!this.episode) this.#load(episode);
    }
  }

  pause(): void {
    this.loading = false;
    this.#audio?.pause();
  }

  /** Stop and forget the episode; the bar goes away. */
  close(): void {
    this.#remember();
    this.episode = null;
    this.playing = this.loading = this.failed = false;
    const audio = this.#audio;
    if (!audio) return;
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
  }

  seek(time: number): void {
    this.#moveTo(time);
    this.#moved = true;
    this.#remember(true);
  }

  #moveTo(time: number): void {
    const target = Math.min(Math.max(0, time), this.duration || Infinity);
    this.time = target;
    const audio = this.#audio;
    // After a failure only the next try knows the whole file again.
    if (audio && !this.failed && audio.readyState >= HTMLMediaElement.HAVE_METADATA) audio.currentTime = target;
    else this.#startAt = target;
  }

  skip(seconds: number): void {
    this.seek(this.time + seconds);
  }

  nextRate(): number {
    return RATES[(RATES.indexOf(this.rate) + 1) % RATES.length] ?? 1;
  }

  changeRate(): void {
    this.rate = this.nextRate();
    if (this.#audio) this.#audio.defaultPlaybackRate = this.#audio.playbackRate = this.rate;
    save({ rate: this.rate });
  }

  toggleMuted(): void {
    this.muted = !this.muted;
    if (this.#audio) this.#audio.muted = this.muted;
  }

  #load(episode: Episode, at?: number): void {
    this.#remember();
    this.#moved = false;
    if (!this.isCurrent(episode)) this.#fromStart = false;
    if (this.linked?.audioId === episode.audioId) {
      this.#fromStart = this.linked.time < 1;
      at ??= this.linked.time;
      this.linked = undefined;
    }
    const position = at ?? savedPosition(episode.audioId);
    this.episode = episode;
    this.duration = episode.duration ?? 0;
    const finished = at === undefined && this.duration > 0 && position > this.duration - FINISHED_SECONDS;
    this.time = finished ? 0 : position;
    this.#loadSource(episode, 0);
    this.#describe(episode);
  }

  /** The files go to `src` one after the other: with <source> elements WebKit reports no error when none works. */
  #loadSource(episode: Episode, index: number): void {
    this.#source = index;
    this.#heard = false;
    this.#startAt = this.time || undefined;
    this.#element().src = episode.sources[index]?.src ?? "";
  }

  #fail(episode: Episode): void {
    // A file that has played works, so the connection broke. A file that never did may have a working twin.
    if (!this.#heard && this.#source + 1 < episode.sources.length) {
      this.#loadSource(episode, this.#source + 1);
      if (this.loading) this.play(episode);
      return;
    }
    this.playing = this.loading = false;
    this.failed = true;
  }

  #element(): HTMLAudioElement {
    if (this.#audio) return this.#audio;
    const audio = (this.#audio = new Audio());
    audio.preload = "metadata";
    audio.muted = this.muted;
    audio.addEventListener("loadedmetadata", () => {
      if (Number.isFinite(audio.duration)) this.duration = audio.duration;
      audio.defaultPlaybackRate = audio.playbackRate = this.rate;
      if (this.#startAt !== undefined) audio.currentTime = this.#startAt;
      this.#startAt = undefined;
    });
    audio.addEventListener("playing", () => {
      this.playing = this.#heard = true;
      this.loading = this.failed = false;
    });
    audio.addEventListener("waiting", () => (this.loading = !audio.paused));
    audio.addEventListener("pause", () => {
      this.playing = this.loading = false;
      this.#remember();
    });
    audio.addEventListener("ended", () => {
      const ended = this.episode;
      // WebKit also says "ended", and shortens `audio.duration`, when the connection broke during playback.
      const length = Math.min(this.duration, ended?.duration ?? Infinity);
      if (ended && audio.currentTime < length - FINISHED_SECONDS) {
        this.#heard = true;
        this.#fail(ended);
        return;
      }
      this.playing = false;
      this.time = 0;
      audio.currentTime = 0;
      if (ended) savePosition(ended.audioId, 0);
    });
    audio.addEventListener("error", () => {
      if (this.episode) this.#fail(this.episode);
    });
    audio.addEventListener("timeupdate", () => {
      if (this.#startAt !== undefined || !this.episode) return;
      this.time = audio.currentTime;
      if (Math.abs(this.time - this.#savedAt) > 5) this.#remember();
    });
    window.addEventListener("pagehide", () => this.#remember());
    return audio;
  }

  /** Media events also report zero before an episode is where it should be. Only a jump there is a wish. */
  #remember(isJump = false): void {
    const episode = this.episode;
    if (!episode || !this.#moved || (this.time < 1 && !isJump)) return;
    this.#savedAt = this.time;
    savePosition(episode.audioId, Math.floor(this.time));
  }

  /** Lock screen, headset and keyboard media keys. */
  #describe(episode: Episode): void {
    const session = navigator.mediaSession;
    if (!session || typeof MediaMetadata === "undefined") return;
    session.metadata = new MediaMetadata({
      title: episode.title,
      artist: episode.show,
      artwork: episode.poster ? [{ src: episode.poster }] : [],
    });
    const actions: [MediaSessionAction, MediaSessionActionHandler][] = [
      ["play", () => this.episode && this.play(this.episode)],
      ["pause", () => this.pause()],
      ["seekbackward", () => this.skip(-15)],
      ["seekforward", () => this.skip(30)],
      ["seekto", ({ seekTime }) => seekTime !== undefined && this.seek(seekTime)],
    ];
    for (const [action, handler] of actions) {
      try {
        session.setActionHandler(action, handler);
      } catch {
        // An older browser without this action.
      }
    }
  }
}

export const player = new Player();

export function playLabel(episode: Episode): string {
  const active = player.isCurrent(episode) && (player.playing || player.loading);
  return t(active ? "Pause %(title)s" : "Play %(title)s", { title: episode.title });
}
