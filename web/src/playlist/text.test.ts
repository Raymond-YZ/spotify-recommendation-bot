import { expect, it } from "vitest";
import { makePlaylist, makeTrack } from "../test-data";
import { asLinks, asText, formatDuration, isSameName, joinNames, reasonFor, tidy } from "./text";

it("tidies spaces and compares names without case", () => {
  expect(tidy("  Daft   Punk ")).toBe("Daft Punk");
  expect(isSameName("daft  punk", "Daft Punk")).toBe(true);
  expect(isSameName("Daft Punk", "Gorillaz")).toBe(false);
});

it.each([
  [[], ""],
  [["A"], "A"],
  [["A", "B"], "A and B"],
  [["A", "B", "C"], "A, B and C"],
])("joins %j", (names, expected) => {
  expect(joinNames(names)).toBe(expected);
});

it("shows durations in minutes and seconds", () => {
  expect(formatDuration(61_000)).toBe("1:01");
  expect(formatDuration(119_600)).toBe("2:00");
});

it("says why a track is there", () => {
  expect(reasonFor(makeTrack())).toBe("You picked this artist");
  expect(reasonFor(makeTrack({ near: ["A", "B"] }))).toBe("Near A and B");
  expect(reasonFor(makeTrack({ url: null }))).toBe("One of the sample artists");
});

it("writes tracks as links or as a typed list, one per line", () => {
  const { tracks } = makePlaylist();

  expect(asLinks(tracks)).toBe(
    "https://open.spotify.com/track/track-1\nhttps://open.spotify.com/track/track-2",
  );
  expect(asText(tracks)).toBe("Daft Punk - One More Time\nMGMT - Electric Feel");
});
