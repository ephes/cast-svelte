import { flushSync } from "svelte";
import { pull, stopSwinging } from "../../cast_svelte/static/src/js/swing.svelte";

const mobile = `<svg class="sv-mobile"><g class="w" id="top"><a id="left"></a><g><g class="w" id="below"><a id="right"></a></g></g></g></svg>`;
const angle = (id: string) => Number(document.getElementById(id)!.getAttribute("transform")?.slice(7, -1) ?? 0);

beforeEach(() => {
  document.body.innerHTML = mobile;
  document.getElementById("left")!.getBoundingClientRect = () => ({ left: -50, width: 10 }) as DOMRect;
  document.getElementById("right")!.getBoundingClientRect = () => ({ left: 40, width: 10 }) as DOMRect;
  for (const arm of document.querySelectorAll(".w")) (arm as SVGGElement).getScreenCTM = () => ({ e: 0 }) as DOMMatrix;
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
});
afterEach(() => {
  stopSwinging();
  vi.unstubAllGlobals();
});

test("a touched leaf leans its own arms and all arms above, and lets go again", async () => {
  pull("pointer", document.getElementById("right")!);
  await vi.waitFor(() => {
    flushSync();
    expect(angle("top")).toBeGreaterThan(1);
    expect(angle("below")).toBeGreaterThan(angle("top"));
  });
  pull("pointer", document.getElementById("left")!);
  await vi.waitFor(() => {
    flushSync();
    expect(angle("top")).toBeLessThan(-1);
    expect(Math.abs(angle("below"))).toBeLessThan(0.5);
  });
});

test("nothing moves for readers who prefer less motion", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  pull("pointer", document.getElementById("right")!);
  await new Promise((resolve) => setTimeout(resolve, 60));
  expect(angle("top")).toBe(0);
});
