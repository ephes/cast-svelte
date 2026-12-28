<script lang="ts" module>
  export interface Picture {
    src: string;
    srcset: string;
    avif: string;
    sizes: string;
    width: number;
    height: number;
    alt: string;
    caption: string;
  }

  export function readPictures(gallery: Element): Picture[] {
    return [...gallery.querySelectorAll<HTMLAnchorElement>("a.cast-gallery-link")].map((link) => ({
      src: link.href,
      srcset: link.dataset.srcset ?? "",
      avif: link.dataset.srcsetAvif ?? "",
      sizes: link.dataset.sizes || "100vw",
      width: Number(link.dataset.width) || 0,
      height: Number(link.dataset.height) || 0,
      alt: link.querySelector("img")?.alt ?? "",
      caption: link.dataset.caption ?? "",
    }));
  }
</script>

<script lang="ts">
  /** Shows the pictures of a gallery one at a time in a `<dialog>`. */
  import Icon from "./Icon.svelte";
  import { t } from "./texts";

  let { pictures, index: first, onclose }: { pictures: Picture[]; index: number; onclose: () => void } = $props();

  // svelte-ignore state_referenced_locally (only the first picture comes from outside)
  let index = $state(first);
  let dialog = $state<HTMLDialogElement>();
  const picture = $derived(pictures[index]!);
  const position = $derived(t("%(number)s of %(total)s", { number: index + 1, total: pictures.length }));

  $effect(() => dialog?.showModal());

  function move(step: number) {
    index = (index + step + pictures.length) % pictures.length;
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key === "ArrowLeft") move(-1);
    else if (event.key === "ArrowRight") move(1);
  }

  let from: { x: number; y: number } | undefined;
  function onpointerup(event: PointerEvent) {
    const distance = from ? event.clientX - from.x : 0;
    const isSwipe = from && Math.abs(distance) > 50 && Math.abs(event.clientY - from.y) < Math.abs(distance);
    from = undefined;
    if (isSwipe && event.pointerType !== "mouse" && (visualViewport?.scale ?? 1) === 1) move(distance < 0 ? 1 : -1);
  }
</script>

<dialog bind:this={dialog} class="sv-lightbox" aria-label={t("Picture %(number)s of %(total)s", { number: index + 1, total: pictures.length })} {onclose} {onkeydown}>
  <button class="sv-tool sv-lightbox__close" type="button" aria-label={t("Close the picture view")} onclick={() => dialog?.close()}>
    <Icon name="close" />
  </button>
  <!-- svelte-ignore a11y_no_static_element_interactions (swiping doubles the buttons) -->
  <figure
    onpointerdown={(event) => (from = { x: event.clientX, y: event.clientY })}
    onpointercancel={() => (from = undefined)}
    {onpointerup}
  >
    {#key index}
      <picture>
        {#if picture.avif}<source type="image/avif" srcset={picture.avif} sizes={picture.sizes} />{/if}
        <img
          src={picture.src}
          srcset={picture.srcset || undefined}
          sizes={picture.sizes}
          width={picture.width || undefined}
          height={picture.height || undefined}
          alt={picture.alt}
          draggable="false"
        />
      </picture>
    {/key}
    <figcaption aria-live="polite">
      {#if picture.caption}{picture.caption}{/if}
      {#if pictures.length > 1}<span>{position}</span>{/if}
    </figcaption>
  </figure>
  {#if pictures.length > 1}
    <button class="sv-tool sv-lightbox__previous" type="button" aria-label={t("Previous picture")} onclick={() => move(-1)}>
      <Icon name="previous" />
    </button>
    <button class="sv-tool sv-lightbox__next" type="button" aria-label={t("Next picture")} onclick={() => move(1)}>
      <Icon name="next" />
    </button>
  {/if}
</dialog>
