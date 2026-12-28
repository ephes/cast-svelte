/**
 * Light, dark or the device's setting. The choice is shared with the other
 * django-cast themes under one key; `_color_scheme.js` applies it before the first paint.
 */
const KEY = "cast-color-scheme";
export type Scheme = "light" | "dark" | "system";

export function readScheme(): Scheme {
  try {
    const saved = localStorage.getItem(KEY);
    return saved === "light" || saved === "dark" ? saved : "system";
  } catch {
    // Without storage the choice lasts for this page.
    return (document.documentElement.dataset.theme as Scheme | undefined) ?? "system";
  }
}

export function applyScheme(scheme: Scheme): void {
  if (scheme === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = scheme;
}

function saveScheme(scheme: Scheme): void {
  try {
    if (scheme === "system") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, scheme);
  } catch {
    // The page still changes.
  }
}

function showChoice(scheme: Scheme): void {
  for (const input of document.querySelectorAll<HTMLInputElement>("input[data-sv-scheme]")) {
    input.checked = input.value === scheme;
  }
}

let current: Scheme = "system";

/** Show the radio buttons of the page, which are hidden without JavaScript, with the current choice. */
export function showAppearance(): void {
  for (const group of document.querySelectorAll<HTMLElement>("[data-sv-appearance]")) group.hidden = false;
  showChoice(current);
}

export function setUpAppearance(): void {
  current = readScheme();
  showAppearance();
  document.addEventListener("change", (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || !("svScheme" in input.dataset)) return;
    current = input.value as Scheme;
    saveScheme(current);
    applyScheme(current);
    showChoice(current);
  });
  window.addEventListener("storage", (event) => {
    if (event.key !== KEY && event.key !== null) return;
    current = readScheme();
    applyScheme(current);
    showChoice(current);
  });
}
