/** `3725` as `1:02:05`, for display. */
export function formatTime(seconds: number): string {
  const whole = Number.isFinite(seconds) ? Math.max(0, Math.floor(seconds)) : 0;
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const rest = String(whole % 60).padStart(2, "0");
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}

/** Seconds from a `?t=` value: `754`, `12:34`, `1:02:05` or `1h2m5s`; `undefined` for anything else. */
export function parseTime(value: string | null): number | undefined {
  const text = value?.trim() ?? "";
  if (/^\d+(\.\d+)?$/.test(text)) return Number(text);
  if (/^\d+(:\d{1,2}){1,2}$/.test(text)) {
    return text.split(":").reduce((seconds, part) => seconds * 60 + Number(part), 0);
  }
  const units = /^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/.exec(text);
  if (!text || !units) return undefined;
  return Number(units[1] ?? 0) * 3600 + Number(units[2] ?? 0) * 60 + Number(units[3] ?? 0);
}

/** The address of this moment on the current page. A further audio of the page is named by its id. */
export function momentUrl(seconds: number, extraAudioId?: number): string {
  const params = new URLSearchParams(location.search);
  params.set("t", String(Math.floor(seconds)));
  if (extraAudioId) params.set("audio", String(extraAudioId));
  else params.delete("audio");
  return `?${params}`;
}
