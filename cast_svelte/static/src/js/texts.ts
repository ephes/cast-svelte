/**
 * Texts of the scripts. The English text is the key; a page in another language
 * carries its translations as JSON (`cast_svelte/texts.py`).
 */
let translations: Record<string, string> | undefined;

function readTranslations(): Record<string, string> {
  try {
    return JSON.parse(document.getElementById("sv-texts")?.textContent || "{}");
  } catch {
    return {};
  }
}

export function t(text: string, values: Record<string, string | number> = {}): string {
  translations ??= readTranslations();
  return (translations[text] ?? text).replace(/%\((\w+)\)s/g, (placeholder, name) =>
    name in values ? String(values[name]) : placeholder,
  );
}

/** For tests: read the texts of the page again. */
export function resetTexts(): void {
  translations = undefined;
}
