import { expect, it } from "vitest";
import { SAMPLE_PLAYLIST } from "./sample";

it("is a full playlist that can't be mistaken for tracks on Spotify", () => {
  const { artists, tracks } = SAMPLE_PLAYLIST;

  expect(tracks).toHaveLength(12);
  expect(tracks.filter((track) => track.near.length === 0)).toHaveLength(6);
  expect(tracks.every((track) => track.url === null && track.drawing !== undefined)).toBe(true);
  expect(tracks.flatMap((track) => track.near).every((name) => artists.includes(name))).toBe(true);
});
