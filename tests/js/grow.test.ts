import { growFrom } from "../../cast_svelte/static/src/js/grow";

test("names only the visible mobile of the followed post", () => {
  document.body.innerHTML = `<div data-sv-grow="http://other.example/show/one/"></div><div data-sv-grow="/show/two/"></div>`;
  const [one, two] = [...document.querySelectorAll<HTMLElement>("div")];
  const undo = growFrom("/show/one/?theme=svelte");
  expect([one!.style.viewTransitionName, two!.style.viewTransitionName]).toEqual(["sv-post", ""]);
  undo();
  expect(one!.style.viewTransitionName).toBe("");
  two!.getBoundingClientRect = () => ({ top: 5000, bottom: 5100 }) as DOMRect;
  growFrom("/show/two/");
  expect(two!.style.viewTransitionName).toBe("");
});
