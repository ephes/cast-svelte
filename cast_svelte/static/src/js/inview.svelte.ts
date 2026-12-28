/** Which player of the page the reader can see. The bar stays away while it would only repeat that one. */
const visible = $state<{ ids: number[] }>({ ids: [] });

export function isInView(audioId: number): boolean {
  return visible.ids.includes(audioId);
}

/** Follow the player of an episode until the returned function is called. */
export function watch(target: Element, audioId: number): () => void {
  const remove = () => (visible.ids = visible.ids.filter((id) => id !== audioId));
  if (typeof IntersectionObserver === "undefined") return remove;
  const observer = new IntersectionObserver((entries) => {
    remove();
    if (entries.at(-1)?.isIntersecting) visible.ids = [...visible.ids, audioId];
  });
  observer.observe(target);
  return () => {
    observer.disconnect();
    remove();
  };
}
