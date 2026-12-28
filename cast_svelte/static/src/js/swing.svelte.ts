/**
 * The large mobiles react: a touched leaf sets its arms swinging, and the leaf of
 * the running chapter is a little heavier, so the mobile leans with the conversation.
 *
 * The server draws the mobile at rest. Each `.w` group is an arm around its own
 * pivot, so a rotation of the group is all it takes; the shadow is a copy and follows.
 */
import { Spring } from "svelte/motion";

/** Degrees an arm leans towards a leaf, and how much more each arm below it does. */
const LEAN = 2;
const LEAN_PER_LEVEL = 0.8;

interface Arm {
  group: SVGGElement;
  angle: Spring<number>;
}

const mobiles = new Map<Element, { arms: Map<Element, Arm>; stop: () => void }>();
/** Leaves that pull now: the running chapter, and the one below the pointer. */
let pulling: { chapter?: Element; pointer?: Element } = {};

function isCalm(): boolean {
  return matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function armsOf(mobile: Element): Map<Element, Arm> {
  const known = mobiles.get(mobile);
  if (known) return known.arms;
  const arms = new Map<Element, Arm>();
  for (const group of mobile.querySelectorAll<SVGGElement>(".w")) {
    // The arm stops coming to rest by itself: an animation would win over the attribute.
    // The class is on the arm, because the shadow copies only what is inside the group.
    group.classList.add("is-live");
    arms.set(group, { group, angle: new Spring(0, { stiffness: 0.03, damping: 0.16, precision: 0.01 }) });
  }
  const stop = $effect.root(() => {
    for (const { group, angle } of arms.values()) {
      $effect(() => {
        if (angle.current) group.setAttribute("transform", `rotate(${angle.current.toFixed(2)})`);
        else group.removeAttribute("transform");
      });
    }
  });
  mobiles.set(mobile, { arms, stop });
  return arms;
}

/** Forget the mobiles of a page that is replaced. */
export function stopSwinging(): void {
  for (const { stop } of mobiles.values()) stop();
  mobiles.clear();
  pulling = {};
}

/** On which side of its pivot an arm carries the leaf. */
function sideOf(leaf: Element, arm: SVGGElement): number {
  const box = leaf.getBoundingClientRect();
  return Math.sign(box.left + box.width / 2 - (arm.getScreenCTM()?.e ?? 0));
}

function update(mobile: Element): void {
  const arms = armsOf(mobile);
  const angles = new Map<Element, number>();
  for (const leaf of [pulling.chapter, pulling.pointer]) {
    if (!leaf || leaf.closest(".sv-mobile") !== mobile) continue;
    const above: SVGGElement[] = [];
    for (let arm = leaf.closest<SVGGElement>(".w"); arm; arm = arm.parentElement?.closest<SVGGElement>(".w") ?? null) above.unshift(arm);
    above.forEach((arm, level) => {
      angles.set(arm, (angles.get(arm) ?? 0) + sideOf(leaf, arm) * (LEAN + level * LEAN_PER_LEVEL));
    });
  }
  for (const [group, { angle }] of arms) angle.target = angles.get(group) ?? 0;
}

/** Let a leaf pull at its mobile, or let go of the last one. */
export function pull(kind: "chapter" | "pointer", leaf: Element | undefined): void {
  const before = pulling[kind];
  if (before === leaf || isCalm()) return;
  pulling = { ...pulling, [kind]: leaf };
  for (const mobile of new Set([before, leaf].map((element) => element?.closest(".sv-mobile")))) {
    if (mobile?.isConnected) update(mobile);
  }
}
