import { setUpNavigation } from "../js/navigate";

const page = (name: string, extra = "", theme = "svelte") => `<!doctype html><html lang="de"><head><title>${name}</title>
  <link rel="canonical" href="/${name}/">${extra}</head><body data-sv-page="${theme}">
  <header id="sv-header"></header><main id="sv-main" tabindex="-1"><h1>${name}</h1><a href="/next/">next</a>
  <a id="file" href="/x.zip" download>f</a><a id="away" href="https://example.com/">a</a><a id="here" href="#c">c</a>
  <svg><a id="leaf" href="/next/"><path/></a></svg></main>
  <footer id="sv-footer"></footer></body></html>`;

const leave = vi.fn();
const onPage = vi.fn();
let active = true;
setUpNavigation({ isActive: () => active, onPage, leave });

function answer(html: string, init: ResponseInit = { headers: { "Content-Type": "text/html" } }) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(html, init)));
}

function click(selector: string): boolean {
  const event = new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 });
  document.addEventListener("click", (last) => last.preventDefault(), { once: true });
  const wasHandled = vi.mocked(fetch).mock.calls.length;
  document.querySelector(selector)!.dispatchEvent(event);
  return vi.mocked(fetch).mock.calls.length > wasHandled;
}

beforeEach(() => {
  vi.stubGlobal("scrollTo", vi.fn());
  leave.mockClear();
  onPage.mockClear();
  active = true;
  document.documentElement.innerHTML = page("first").replace(/^.*?<head>/s, "<head>");
  document.body.dataset.svPage = "svelte";
  history.replaceState(null, "", "/first/");
});

test("replaces the content and keeps the page alive", async () => {
  answer(page("next"));
  expect(click("#leaf path")).toBe(true);
  await vi.waitFor(() => expect(onPage).toHaveBeenCalled());
  expect(document.title).toBe("next");
  expect(location.pathname).toBe("/next/");
  expect(document.querySelector("link[rel=canonical]")!.getAttribute("href")).toBe("/next/");
  expect(document.documentElement.lang).toBe("de");
  expect(leave).not.toHaveBeenCalled();
});

test("leaves links alone while nothing plays, and files, other sites and places on the page always", () => {
  answer(page("next"));
  expect(["#file", "#away", "#here"].map(click)).toEqual([false, false, false]);
  active = false;
  expect(click("a")).toBe(false);
});

test.each([
  ["another theme", page("next", "", "vue"), undefined],
  ["a page with its own script", page("next", "<script src='/other.js'></script>"), undefined],
  ["an error", page("next"), { status: 500, headers: { "Content-Type": "text/html" } }],
  ["something else than a page", "{}", { headers: { "Content-Type": "application/json" } }],
])("lets the browser open %s", async (_, html, init) => {
  answer(html, init);
  click("a");
  await vi.waitFor(() => expect(leave).toHaveBeenCalledWith("http://localhost:3000/next/"));
  expect(document.title).toBe("first");
});

test("loads the theme's own extra scripts", async () => {
  answer(page("next", "<script data-sv-script defer src='/comments.js'></script>"));
  click("a");
  await vi.waitFor(() => expect(onPage).toHaveBeenCalled());
  expect(document.querySelector("script[src$='comments.js']")).not.toBeNull();
});

test("back and forward again before the answer arrives changes nothing", async () => {
  answer(page("next"));
  click("a");
  await vi.waitFor(() => expect(document.title).toBe("next"));
  onPage.mockClear();
  let deliver = (_: Response) => {};
  vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => (deliver = resolve))));
  history.replaceState(null, "", "/first/");
  window.dispatchEvent(new PopStateEvent("popstate"));
  history.replaceState(null, "", "/next/");
  window.dispatchEvent(new PopStateEvent("popstate"));
  deliver(new Response(page("first"), { headers: { "Content-Type": "text/html" } }));
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(document.title).toBe("next");
  expect(onPage).not.toHaveBeenCalled();
});
