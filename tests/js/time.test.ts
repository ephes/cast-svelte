import { formatTime, momentUrl, parseTime } from "../../cast_svelte/static/src/js/time";

test("shows hours only when there are some", () => {
  expect([0, 59.9, 61, 3725, Number.NaN].map(formatTime)).toEqual(["0:00", "0:59", "1:01", "1:02:05", "0:00"]);
});

test("reads the usual ways to name a moment", () => {
  expect(["754", "12:34", "1:02:05", "1h2m5s", "2m"].map(parseTime)).toEqual([754, 754, 3725, 3725, 120]);
  expect([null, "", "abc", "-4", "1:2:3:4"].map(parseTime)).toEqual(Array(5).fill(undefined));
});

test("the address of a moment names an audio only if it is not the main one of the page", () => {
  history.replaceState(null, "", "/fractions/?theme=svelte&t=5&audio=9");
  expect([momentUrl(81.7), momentUrl(81.7, 8)]).toEqual(["?theme=svelte&t=81", "?theme=svelte&t=81&audio=8"]);
});
