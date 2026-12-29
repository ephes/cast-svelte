import { setUpAppearance, showAppearance } from "../../cast_svelte/static/src/js/appearance";

test("shows, saves and applies the choice", () => {
  localStorage.setItem("cast-color-scheme", "dark");
  document.body.innerHTML = `<fieldset data-sv-appearance hidden>${["system", "light", "dark"]
    .map((value) => `<input type="radio" name="s" value="${value}" data-sv-scheme>`)
    .join("")}</fieldset>`;
  setUpAppearance();
  const [system, light, dark] = document.querySelectorAll("input");
  expect(document.querySelector("fieldset")!.hidden).toBe(false);
  expect(dark!.checked).toBe(true);
  light!.click();
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("cast-color-scheme")).toBe("light");
  // Another page brings the server's markup again.
  document.querySelector("fieldset")!.hidden = true;
  system!.checked = true;
  showAppearance();
  expect([document.querySelector("fieldset")!.hidden, light!.checked]).toEqual([false, true]);
  system!.click();
  expect(document.documentElement.dataset.theme).toBeUndefined();
  expect(localStorage.getItem("cast-color-scheme")).toBeNull();
});
