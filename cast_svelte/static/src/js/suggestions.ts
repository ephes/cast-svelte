import { mount, unmount } from "svelte";
import Suggestions from "./Suggestions.svelte";

/** Offer titles below this search field. Returns how to remove them again. */
export function suggestTitles(input: HTMLInputElement, url: string): () => void {
  const suggestions = mount(Suggestions, { target: input.parentElement!, props: { input, url } });
  return () => void unmount(suggestions);
}
