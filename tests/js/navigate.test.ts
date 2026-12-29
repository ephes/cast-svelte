import { setUpNavigation } from "../../cast_svelte/static/src/js/navigate";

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

describe("the search form", () => {
  function submit(attributes = 'class="sv-search" method="get"'): boolean {
    document.querySelector("#sv-main")!.innerHTML = `<form ${attributes}><input type="hidden" name="date_facets" value="2026-01">
      <input type="search" name="search" value="a & b"><button>Search</button></form>`;
    const event = new SubmitEvent("submit", { bubbles: true, cancelable: true });
    document.addEventListener("submit", (last) => last.preventDefault(), { once: true });
    const wasHandled = vi.mocked(fetch).mock.calls.length;
    document.querySelector("form")!.dispatchEvent(event);
    return vi.mocked(fetch).mock.calls.length > wasHandled;
  }

  test("keeps the page alive and the filters", async () => {
    history.replaceState(null, "", "/first/?page=3");
    answer(page("found"));
    expect(submit()).toBe(true);
    await vi.waitFor(() => expect(onPage).toHaveBeenCalledWith(false));
    expect(document.title).toBe("found");
    expect(location.pathname + location.search).toBe("/first/?date_facets=2026-01&search=a+%26+b");
  });

  test("is left to the browser while nothing plays, as are other forms always", () => {
    answer(page("found"));
    expect(submit('method="post"')).toBe(false);
    active = false;
    expect(submit()).toBe(false);
  });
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
  expect(document.querySelector("#sv-main")!.getAttribute("aria-busy")).not.toBe("true");
  expect(onPage).not.toHaveBeenCalled();
});

describe("while the next page is on its way", () => {
  const isBusy = () => document.querySelector("#sv-main")!.getAttribute("aria-busy") === "true";
  let deliver = (_: Response) => {};
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => (deliver = resolve))));
    click("a");
  });

  test("the old one says so until it is replaced", async () => {
    expect(isBusy()).toBe(true);
    deliver(new Response(page("next"), { headers: { "Content-Type": "text/html" } }));
    await vi.waitFor(() => expect(document.title).toBe("next"));
    expect(isBusy()).toBe(false);
  });

  test("the browser takes over when the page cannot be fetched", async () => {
    deliver(new Response("", { status: 500 }));
    await vi.waitFor(() => expect(leave).toHaveBeenCalled());
    expect(isBusy()).toBe(false);
  });
});

test("the keyboard continues at the start of the new page", async () => {
  answer(page("next"));
  click("a");
  await vi.waitFor(() => expect(document.activeElement?.id).toBe("sv-main"));
  expect(document.title).toBe("next");
});

test("back and forward return to where the reader was on each page", async () => {
  const scrollTo_ = vi.mocked(scrollTo);
  const readAt = (top: number) => {
    vi.stubGlobal("scrollY", top);
    document.dispatchEvent(new Event("scroll"));
  };
  answer(page("next"));
  readAt(400);
  click("a");
  await vi.waitFor(() => expect(document.title).toBe("next"));
  expect(scrollTo_).toHaveBeenLastCalledWith({ top: 0, behavior: "instant" });
  readAt(700);
  answer(page("first"));
  history.back();
  // The browser scrolls the old page before the new one is here.
  window.addEventListener("popstate", () => readAt(55), { once: true });
  await vi.waitFor(() => expect(document.title).toBe("first"));
  expect(scrollTo_).toHaveBeenLastCalledWith({ top: 400, behavior: "instant" });
  expect(onPage.mock.calls).toEqual([[false], [true]]);
  answer(page("next"));
  history.forward();
  await vi.waitFor(() => expect(document.title).toBe("next"));
  expect(scrollTo_).toHaveBeenLastCalledWith({ top: 700, behavior: "instant" });
});

test("a page whose transition has not begun yet is dropped when the reader goes back", async () => {
  answer(page("next"));
  click("a");
  await vi.waitFor(() => expect(document.title).toBe("next"));
  onPage.mockClear();
  let begin = () => {};
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  document.startViewTransition = ((update: () => void) => {
    const updateCallbackDone = new Promise<void>((resolve) => (begin = () => resolve(update())));
    return { updateCallbackDone, ready: updateCallbackDone, finished: updateCallbackDone };
  }) as unknown as typeof document.startViewTransition;
  answer(page("third"));
  document.querySelector("a")!.setAttribute("href", "/third/");
  click("a");
  await vi.waitFor(() => expect(location.pathname).toBe("/third/"));
  history.back();
  await vi.waitFor(() => expect(location.pathname).toBe("/next/"));
  begin();
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(document.title).toBe("next");
  expect(onPage).not.toHaveBeenCalled();
  delete (document as Partial<Document>).startViewTransition;
});
