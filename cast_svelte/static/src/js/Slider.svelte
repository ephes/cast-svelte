<script lang="ts">
  /** The position in an episode. A range input: keyboard, touch and screen readers work as everywhere. */
  import { t } from "./texts";
  import { formatTime } from "./time";

  interface Props {
    time: number;
    duration: number;
    buffered: number;
    label: string;
    onseek: (time: number) => void;
  }
  let { time, duration, buffered, label, onseek }: Props = $props();

  // While the reader drags, the thumb follows the finger and not the audio.
  let dragged = $state<number>();
  // Browsers report no change when a drag ends where it began, so the end of the drag counts as well.
  function drop() {
    if (dragged !== undefined) onseek(dragged);
    dragged = undefined;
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
  oninput={(event) => (dragged = event.currentTarget.valueAsNumber)}
  onchange={drop}
  onpointerup={drop}
  onpointercancel={() => (dragged = undefined)}
  onblur={drop}
/>
