<script lang="ts">
  /** Keeps the running episode at hand on every page. */
  import { chapterAt, player, playLabel } from "./audio.svelte";
  import Icon from "./Icon.svelte";
  import { isInView } from "./inview.svelte";
  import { keepPreview } from "./preview";
  import Slider from "./Slider.svelte";
  import { t } from "./texts";
  import { formatTime } from "./time";

  const episode = $derived(player.episode && !isInView(player.episode.audioId) ? player.episode : null);
  const active = $derived(player.playing || player.loading);
  const time = $derived(episode ? (player.shownTime(episode) ?? 0) : 0);
  const chapter = $derived(episode?.chapters[chapterAt(episode.chapters, time)]?.title);

  /** On the page of the episode, opening it again would lose a comment that is being written. */
  function backToPlayer(event: MouseEvent) {
    if (!episode?.permalink || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (new URL(episode.permalink, location.href).pathname !== location.pathname) return;
    const controls = document.querySelector(`[data-sv-player="${episode.audioId}"]`);
    if (!controls) return;
    event.preventDefault();
    // The section around them has no box of its own in a wide window.
    controls.scrollIntoView();
    controls.querySelector<HTMLElement>(".sv-play")?.focus({ preventScroll: true });
  }

  $effect(() => {
    document.documentElement.classList.toggle("sv-has-bar", !!episode);
  });
</script>

{#if episode}
  <section class="sv-bar" aria-label={t("Now playing")}>
    <button class="sv-play sv-play--small" type="button" aria-label={playLabel(episode)} onclick={() => player.toggle(episode)}>
      <Icon name={active ? "pause" : "play"} />
    </button>
    <div class="sv-bar__text">
      {#if episode.permalink}
        <a class="sv-bar__title" href={keepPreview(episode.permalink)} onclick={backToPlayer}>{episode.title}</a>
      {:else}
        <span class="sv-bar__title">{episode.title}</span>
      {/if}
      <span class="sv-bar__chapter">{player.failed ? t("The audio could not be loaded") : (chapter ?? episode.show)}</span>
    </div>
    <span class="sv-bar__time">{formatTime(time)} / {formatTime(player.duration)}</span>
    <Slider
      {episode}
      {time}
      duration={player.duration}
      label={t("Position in the episode")}
      onseek={(time) => player.seek(time)}
    />
    <button class="sv-tool sv-bar__close" type="button" aria-label={t("Stop and close the player")} onclick={() => player.close()}>
      <Icon name="close" />
    </button>
  </section>
{/if}
