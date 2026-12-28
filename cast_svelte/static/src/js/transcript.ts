export interface Cue {
  start: number;
  end: number;
  speaker: string;
  text: string;
}

export interface Turn {
  speaker: string;
  lines: Cue[];
}

const LINES_PER_TURN = 8;

/** The cues of django-cast's transcript endpoint, in order and without empty ones. */
export async function loadCues(url: string): Promise<Cue[]> {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Transcript: ${response.status}`);
  const data: { cues?: Partial<Cue>[] } = await response.json();
  return (data.cues ?? [])
    .map((cue) => ({
      start: Number(cue.start) || 0,
      end: Number(cue.end) || 0,
      speaker: cue.speaker ?? "",
      text: (cue.text ?? "").trim(),
    }))
    .filter((cue) => cue.text)
    .sort((a, b) => a.start - b.start);
}

/** Consecutive lines of one speaker belong together. Search results stand alone. */
export function turnsOf(cues: Cue[], single = false): Turn[] {
  const turns: Turn[] = [];
  for (const cue of cues) {
    const last = turns.at(-1);
    if (!single && last && last.speaker === cue.speaker && last.lines.length < LINES_PER_TURN) last.lines.push(cue);
    else turns.push({ speaker: cue.speaker, lines: [cue] });
  }
  return turns;
}
