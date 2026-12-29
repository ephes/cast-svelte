<script lang="ts">
  /** Titles that match what the reader types, below the search field of the page. */
  import { untrack } from "svelte";
  import { keepPreview } from "./preview";
  import { t } from "./texts";

  interface Suggestion {
    id: number;
    title: string;
    url: string;
    visible_date: string;
  }
  let { input, url }: { input: HTMLInputElement; url: string } = $props();

  const DELAY_MS = 150;
  let found = $state.raw<Suggestion[]>([]);
  let open = $state(false);
  let active = $state(-1);
  let list = $state<HTMLElement>();
  const listId = "sv-suggestions";
  const shown = $derived(open && found.length > 0);
  const dates = new Intl.DateTimeFormat(document.documentElement.lang || undefined, { dateStyle: "medium" });

  $effect(() => {
    // The field belongs to the server's form, so its state is set from here.
    input.setAttribute("aria-expanded", String(shown));
    if (shown && active >= 0) input.setAttribute("aria-activedescendant", `${listId}-${active}`);
    else input.removeAttribute("aria-activedescendant");
  });

  $effect(() => {
    const field = untrack(() => input);
    let timer: number | undefined;
    let request: AbortController | undefined;

    const search = async () => {
      request?.abort();
      const query = field.value.trim();
      if (query.length < 2) {
        found = [];
        return;
      }
      const current = (request = new AbortController());
      try {
        const address = new URL(url, location.href);
        address.searchParams.set("search", query);
        const response = await fetch(address, { signal: current.signal, headers: { Accept: "application/json" } });
        if (!response.ok) return;
        const { suggestions } = (await response.json()) as { suggestions: Suggestion[] };
        if (current !== request) return;
        found = suggestions;
        active = -1;
        open = true;
      } catch {
        // Suggestions are an extra; the search itself still works.
      }
    };
    /** Hide the list, also one whose answer is still on its way. */
    const close = () => {
      clearTimeout(timer);
      request?.abort();
      request = undefined;
      open = false;
    };
    const onInput = () => {
      clearTimeout(timer);
      // What was found or chosen belongs to the text before.
      request?.abort();
      request = undefined;
      active = -1;
      timer = window.setTimeout(search, DELAY_MS);
    };
    const onKeydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        if (shown) event.preventDefault();
        close();
      } else if ((event.key === "ArrowDown" || event.key === "ArrowUp") && found.length) {
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        // -1 is the field itself.
        active = ((active + 1 + step + found.length + 1) % (found.length + 1)) - 1;
        open = true;
      } else if (event.key === "Enter" && shown && active >= 0) {
        event.preventDefault();
        list?.querySelectorAll("a")[active]?.click();
      }
    };
    const onBlur = (event: FocusEvent) => {
      if (!list?.contains(event.relatedTarget as Node | null)) close();
    };
    const attributes = { role: "combobox", autocomplete: "off", "aria-autocomplete": "list", "aria-controls": listId };
    for (const [name, value] of Object.entries(attributes)) field.setAttribute(name, value);
    field.addEventListener("input", onInput);
    field.addEventListener("keydown", onKeydown);
    field.addEventListener("blur", onBlur);
    if (document.activeElement === field && field.value) onInput();
    return () => {
      close();
      field.removeEventListener("input", onInput);
      field.removeEventListener("keydown", onKeydown);
      field.removeEventListener("blur", onBlur);
    };
  });
</script>

<ul class="sv-suggestions" id={listId} role="listbox" aria-label={t("Matching titles")} hidden={!shown} bind:this={list}>
  {#each found as suggestion, index (suggestion.id)}
    <li id="{listId}-{index}" role="option" aria-selected={index === active}>
      <a href={keepPreview(suggestion.url)} tabindex="-1">
        <span>{suggestion.title}</span>
        <time datetime={suggestion.visible_date}>{dates.format(new Date(suggestion.visible_date))}</time>
      </a>
    </li>
  {/each}
</ul>
