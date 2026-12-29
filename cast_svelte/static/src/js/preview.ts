/** Keep `?theme=svelte` on a link that a script makes while the reader previews the theme, see `svelte_link`. */
export function keepPreview(address: string): string {
  const parameters = new URLSearchParams(location.search);
  const theme = parameters.get("template_base_dir") || parameters.get("theme");
  const url = new URL(address, location.href);
  if (!theme || theme !== document.body.dataset.svPage || url.origin !== location.origin) return address;
  if (!url.searchParams.has("theme")) url.searchParams.set("theme", theme);
  return url.href;
}
