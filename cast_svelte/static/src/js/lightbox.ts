import { mount, unmount } from "svelte";
import Lightbox, { readPictures } from "./Lightbox.svelte";

let close: (() => void) | undefined;

/** For a change of the page: the dialog is not part of the content that is replaced. */
export function closeLightbox(): void {
  close?.();
}

/** Open the gallery at the picture of this link. */
export function openLightbox(link: HTMLAnchorElement): void {
  const gallery = link.closest(".cast-gallery");
  if (!gallery) return;
  const index = [...gallery.querySelectorAll("a.cast-gallery-link")].indexOf(link);
  const lightbox = mount(Lightbox, {
    target: document.body,
    props: {
      pictures: readPictures(gallery),
      index,
      onclose: () => {
        close?.();
        link.focus();
      },
    },
  });
  close = () => {
    close = undefined;
    void unmount(lightbox);
  };
}
