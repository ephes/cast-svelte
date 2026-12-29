import { loadCues, turnsOf } from "../../cast_svelte/static/src/js/transcript";

const cue = (start: number, speaker: string, text = "Text") => ({ start, end: start + 1, speaker, text });

test("reads the cues in order and leaves out empty ones", async () => {
  const cues = [cue(5, "B"), cue(1, "A"), cue(3, "A", " ")];
  vi.stubGlobal("fetch", vi.fn(async () => Response.json({ cues })));
  expect((await loadCues("/t/")).map(({ start }) => start)).toEqual([1, 5]);
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 500 })));
  await expect(loadCues("/t/")).rejects.toThrow("500");
});

test("joins the lines of one speaker, but not search results", () => {
  const cues = [cue(1, "A"), cue(2, "A"), cue(3, "B")];
  expect(turnsOf(cues).map((turn) => turn.lines.length)).toEqual([2, 1]);
  expect(turnsOf(cues, true)).toHaveLength(3);
});
