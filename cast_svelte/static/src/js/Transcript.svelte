<script lang="ts">
  /** The transcript on the page of an episode: follows playback, can be searched, and each line plays. */
  import { player, type Episode } from "./audio.svelte";
  import { loadCues, turnsOf, type Cue } from "./transcript";
  import { t } from "./texts";
  import { formatTime, momentUrl } from "./time";

  let { episode, page }: { episode: Episode; page: string } = $props();

  let cues = $state.raw<Cue[]>([]);
  let status = $state<"loading" | "failed" | "ready">("loading");
  let query = $state("");
  let follow = $state(true);
  let list = $state<HTMLElement>();

  async function load() {
    status = "loading";
    try {
      cues = await loadCues(episode.transcript?.url ?? "");
      status = "ready";
    } catch {
      status = "failed";
    }
  }
  void load();

  // Links run through the text like words; a button would start its own line.
  function playLine(event: MouseEvent, cue: Cue) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    player.play(episode, cue.start);
  }

  const words = $derived(query.trim().toLowerCase());
  const found = $derived(words ? cues.filter((cue) => cue.text.toLowerCase().includes(words)) : cues);
  const turns = $derived(turnsOf(found, !!words));
  const time = $derived(player.shownTime(episode));
  const now = $derived(time === undefined ? undefined : cues.findLast((cue) => cue.start <= time));

  // Scroll only the list, never the page.
  $effect(() => {
    if (!now || !follow || !(player.playing || player.dragged) || words || !list) return;
    const line = list.querySelector<HTMLElement>("[aria-current]");
    if (!line) return;
    // The list is positioned, so the offset of a line counts from its top.
    const top = line.offsetTop - list.clientHeight / 3;
    const smooth = !player.dragged && !matchMedia("(prefers-reduced-motion: reduce)").matches;
    list.scrollTo({ top, behavior: smooth ? "smooth" : "instant" });
  });
</script>

{#if status === "failed"}
  <p role="alert">
    {t("The transcript could not be loaded.")}
    <button class="sv-button" type="button" onclick={load}>{t("Load transcript again")}</button>
  </p>
{:else if status === "loading"}
  <p role="status">{t("Loading transcript…")}</p>
{:else if !cues.length}
  <p>{t("This episode has no transcript text yet.")}</p>
{:else}
  <div class="sv-transcript__tools">
    <input class="sv-field" type="search" aria-label={t("Search the transcript")} placeholder={t("Search the transcript")} bind:value={query} />
    <label class="sv-check"><input type="checkbox" bind:checked={follow} /> {t("Follow playback")}</label>
    {#if page}<a href={page}>{t("Open the transcript as a page")}</a>{/if}
  </div>
  <p class="sv-transcript__count" role="status">
    {#if words}{found.length === 1 ? t("1 line matches") : t("%(count)s lines match", { count: found.length })}{/if}
  </p>
  <!-- svelte-ignore a11y_no_noninteractive_tabindex (a scrollable region needs the keyboard) -->
  <div class="sv-transcript__list" bind:this={list} role="region" aria-label={t("Transcript")} tabindex="0">
    {#each turns as turn, index (index)}
      <div class="sv-turn">
        <p class="sv-turn__head">
          {#if turn.speaker}<strong>{turn.speaker}</strong>{/if}
          <span>{formatTime(turn.lines[0]!.start)}</span>
        </p>
        <p>
          {#each turn.lines as cue, line (line)}
            <a
              class="sv-line"
              href={momentUrl(cue.start, episode.isExtra ? episode.audioId : undefined)}
              aria-current={cue === now ? "true" : undefined}
              title={t("Play from %(time)s", { time: formatTime(cue.start) })}
              onclick={(event) => playLine(event, cue)}>{cue.text}</a
            >{" "}
          {/each}
        </p>
      </div>
    {/each}
  </div>
{/if}
