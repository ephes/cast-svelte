<script lang="ts">
  /** The controls of an episode on its page. The server renders the same markup, see `_player.html`. */
  import { chapterAt, player, playLabel, type Episode } from "./audio.svelte";
  import Icon from "./Icon.svelte";
  import Slider from "./Slider.svelte";
  import { t } from "./texts";
  import { formatTime } from "./time";

  let { episode }: { episode: Episode } = $props();

  const current = $derived(player.isCurrent(episode));
  const active = $derived(current && (player.playing || player.loading));
  // Where the episode would continue, before it plays and after the bar was closed.
  let start = $state(0);
  $effect.pre(() => {
    if (!current) start = player.startOf(episode);
  });
  const time = $derived(player.shownTime(episode) ?? start);
  const duration = $derived((current && player.duration) || episode.duration || 0);

  // The chapter that the yellow leaf of the mobile stands for.
  const place = $derived.by(() => {
    const shown = player.shownTime(episode);
    return shown === undefined ? -1 : chapterAt(episode.chapters, shown);
  });
  const chapter = $derived(episode.chapters[place]);

  function seek(position: number) {
    if (current) player.seek(position);
    else player.play(episode, position);
  }

  let copied = $state("");
  async function copyMoment() {
    const url = new URL(episode.permalink || location.pathname, location.origin);
    // Without a time the link means the main audio of the page.
    if (time >= 1 || episode.isExtra) {
      url.searchParams.set("t", String(Math.floor(time)));
      if (episode.isExtra) url.searchParams.set("audio", String(episode.audioId));
    }
    try {
      await navigator.clipboard.writeText(url.href);
      copied = t("Link copied");
    } catch {
      copied = t("Copying is blocked here");
    }
    setTimeout(() => (copied = ""), 3000);
  }
</script>

<button class="sv-play" type="button" aria-label={playLabel(episode)} onclick={() => player.toggle(episode)}>
  <Icon name={active ? "pause" : "play"} />
</button>
<div class="sv-player__track">
  <Slider {episode} {time} {duration} label={t("Position in the episode")} onseek={seek} />
  <p class="sv-player__times">
    <span>{formatTime(time)}</span>
    <span>{formatTime(duration)}</span>
  </p>
</div>
<div class="sv-player__tools">
  <button class="sv-tool" type="button" aria-label={t("Back %(count)s seconds", { count: 15 })} onclick={() => seek(Math.max(0, time - 15))}>
    −15
  </button>
  <button class="sv-tool" type="button" aria-label={t("Forward %(count)s seconds", { count: 30 })} onclick={() => seek(time + 30)}>
    +30
  </button>
  <button
    class="sv-tool"
    type="button"
    aria-label={t("Playback speed %(rate)s×. Change to %(next)s×", { rate: player.rate, next: player.nextRate() })}
    onclick={() => player.changeRate()}
  >
    {player.rate}×
  </button>
  <button class="sv-tool sv-tool--text" type="button" onclick={copyMoment}>{copied || t("Copy link to this moment")}</button>
</div>
{#if chapter && !player.failed}
  <p class="sv-player__now"><b>{place + 1}</b> <span>{chapter.title}</span></p>
{/if}
<p class="sv-player__status" role="status">
  {#if current && player.failed}{t("The audio could not be loaded. Check your connection and press play again.")}{/if}
  <span class="sv-hidden">{copied}</span>
</p>
