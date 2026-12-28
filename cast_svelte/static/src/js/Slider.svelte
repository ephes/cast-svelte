<script lang="ts">
  /** The position in an episode. A range input: keyboard, touch and screen readers work as everywhere. */
  import { onDestroy } from "svelte";
  import { player, type Episode } from "./audio.svelte";
  import { t } from "./texts";
  import { formatTime } from "./time";

  interface Props {
    episode: Episode;
    time: number;
    duration: number;
    buffered: number;
    label: string;
    onseek: (time: number) => void;
  }
  let { episode, time, duration, buffered, label, onseek }: Props = $props();

  // While the reader drags, the whole page follows the finger and not the audio.
  let dragged = $state<number>();
  function drag(position: number | undefined) {
    dragged = position;
    player.dragged = position === undefined ? undefined : { audioId: episode.audioId, time: position };
  }
  onDestroy(() => {
    if (dragged !== undefined) drag(undefined);
  });
  // Browsers report no change when a drag ends where it began, so the end of the drag counts as well.
  function drop() {
    if (dragged !== undefined) onseek(dragged);
    if (dragged !== undefined) drag(undefined);
  }
  const shown = $derived(dragged ?? time);
  const share = (seconds: number) => (duration ? `${Math.min(100, (seconds / duration) * 100)}%` : "0%");
</script>

<input
  class="sv-slider"
  type="range"
  min="0"
  max={Math.max(1, Math.floor(duration))}
  step="1"
  value={Math.floor(shown)}
  disabled={!duration}
  aria-label={label}
  aria-valuetext={t("%(time)s of %(duration)s", { time: formatTime(shown), duration: formatTime(duration) })}
  style:--sv-played={share(shown)}
  style:--sv-buffered={share(buffered)}
  oninput={(event) => drag(event.currentTarget.valueAsNumber)}
  onchange={drop}
  onpointerup={drop}
  onpointercancel={() => drag(undefined)}
  onblur={drop}
/>
