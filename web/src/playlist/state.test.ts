import { expect, it } from "vitest";
import { type ErrorCode, PlaylistError } from "../api/playlist";
import { makePlaylist, makeTrack } from "../test-data";
import { SAMPLE_PLAYLIST } from "./sample";
import {
  type Action,
  announcementOf,
  initialState,
  isBuildingPicks,
  isStale,
  namesOf,
  reduce,
  roadArtists,
  viewOf,
} from "./state";

const after = (...actions: Action[]) => actions.reduce(reduce, initialState);
const add = (name: string): Action[] => [{ type: "typed", text: name }, { type: "added" }];
const start: Action = { type: "build started" };
const finish = (changes = {}): Action => ({
  type: "build finished",
  playlist: makePlaylist(changes),
});
const fail = (code: ErrorCode, artist?: string): Action => ({
  type: "build failed",
  error: new PlaylistError(code, "It failed.", artist),
});
const remove = (index: number): Action => ({ type: "removed", index });

it("adds a tidied artist and empties the box", () => {
  const state = after(...add("  Tyler,  The Creator "));

  expect(namesOf(state)).toEqual(["Daft Punk", "Tame Impala", "Gorillaz", "Tyler, The Creator"]);
  expect(state.draft).toBe("");
  expect(state.notice).toEqual({ text: "Tyler, The Creator added.", isError: false });
});

it.each([
  ["a repeat", ["daft punk"], /already in your list/],
  ["a sixth artist", ["A", "B", "C"], /Five artists is the most/],
  ["a very long name", ["x".repeat(101)], /up to 100 characters/],
])("refuses %s and leaves the name in the box", (_, names, message) => {
  const state = after(...names.flatMap(add));

  expect(state.notice?.isError).toBe(true);
  expect(state.notice?.text).toMatch(message);
  expect(state.draft).toBe(names.at(-1));
});

it("clears an error as soon as the visitor types", () => {
  expect(after(...add("daft punk"), { type: "typed", text: "d" }).notice).toBeNull();
});

it("keeps each artist's line pattern, and gives a free one to a new artist", () => {
  const state = after(remove(0), ...add("Radiohead"));

  expect(state.picks).toEqual([
    { name: "Tame Impala", slot: 1 },
    { name: "Gorillaz", slot: 2 },
    { name: "Radiohead", slot: 0 },
  ]);
});

it("starts over when the last artist is removed", () => {
  const state = after(start, finish(), remove(0), remove(0), remove(0));

  expect(viewOf(state)).toBe("empty");
  expect(state.playlist).toBeNull();
});

it("ignores a build that finishes after the last artist was removed", () => {
  expect(viewOf(after(start, remove(0), remove(0), remove(0), finish()))).toBe("empty");
});

it("goes from loading to ready", () => {
  expect(viewOf(after())).toBe("waiting");
  expect(viewOf(after(start))).toBe("loading");
  expect(viewOf(after(start, finish()))).toBe("ready");
});

it("knows whether the artists being looked up are still the ones in the sentence", () => {
  expect(isBuildingPicks(after(start))).toBe(true);
  expect(isBuildingPicks(after(start, remove(0)))).toBe(false);
});

it("is stale while the sentence differs from the playlist", () => {
  expect(isStale(after(start, finish()))).toBe(false);
  const changed = after(start, finish(), remove(0));
  expect(isStale(changed)).toBe(true);
  expect(changed.notice?.text).toMatch(/Build the playlist to update it/);
});

it("takes over Spotify's names without changing the patterns", () => {
  const typed = [remove(0), remove(0), ...add("daft pnk"), start];
  const state = after(...typed, finish({ artists: ["Gorillaz", "Daft Punk"] }));

  expect(state.picks).toEqual([
    { name: "Gorillaz", slot: 2 },
    { name: "Daft Punk", slot: 0 },
  ]);
  expect(isStale(state)).toBe(false);
});

it("keeps an artist that was added during the build", () => {
  const state = after(start, ...add("Radiohead"), finish());

  expect(namesOf(state)).toContain("Radiohead");
  expect(isStale(state)).toBe(true);
});

it("drops a name that turned out to be a repeat", () => {
  const typed = [...add("Daft Punk (band)"), start];

  expect(namesOf(after(...typed, finish()))).toEqual(["Daft Punk", "Tame Impala", "Gorillaz"]);
});

it("renames nobody when a repeat turned up while the visitor changed the sentence", () => {
  const state = after(...add("Daft Punk (band)"), start, remove(1), finish());

  expect(namesOf(state)).toEqual(["Daft Punk", "Gorillaz", "Daft Punk (band)"]);
});

it("drops an artist that was added during the build under Spotify's own name", () => {
  const typed = [remove(0), remove(0), ...add("daft pnk"), start, ...add("Daft Punk")];
  const state = after(...typed, finish({ artists: ["Gorillaz", "Daft Punk"] }));

  expect(namesOf(state)).toEqual(["Gorillaz", "Daft Punk"]);
});

it("remembers at most 100 of the tracks shown, newest first", () => {
  const batch = (name: string) =>
    finish({ tracks: Array.from({ length: 60 }, (_, i) => makeTrack({ id: `${name}${i}` })) });
  const state = after(start, batch("old"), start, batch("new"));

  expect(state.shownIds).toHaveLength(100);
  expect(state.shownIds[0]).toBe("new0");
  expect(state.shownIds[60]).toBe("old0");
});

it("remembers only the last two playlists, so the server never has to repeat the last one", () => {
  const show = (id: string) => [start, finish({ tracks: [makeTrack({ id })] })];

  expect(after(...show("a"), ...show("b"), ...show("c")).shownIds).toEqual(["c", "b"]);
});

it("puts a name that Spotify doesn't know back in the box", () => {
  const state = after(...add("Gorilaz"), start, fail("artist_not_found", "gorilaz"));

  expect(namesOf(state)).not.toContain("Gorilaz");
  expect(state.draft).toBe("gorilaz");
  expect(state.notice).toEqual({ text: "It failed.", isError: true });
  expect(viewOf(state)).toBe("waiting");
});

it("doesn't overwrite what the visitor is typing with the unknown name", () => {
  const state = after(
    start,
    { type: "typed", text: "Radio" },
    fail("artist_not_found", "Gorillaz"),
  );

  expect(state.draft).toBe("Radio");
});

it("keeps the last playlist when a shuffle fails", () => {
  const shuffled = after(start, finish(), start, fail("unavailable"));
  expect(viewOf(shuffled)).toBe("ready");
  expect(shuffled.playlist).toEqual(makePlaylist());
  expect(shuffled.request.kind).toBe("failed");
});

it.each(["unavailable", "too_many_requests"] as const)(
  "shows the sample with the failure when there is no playlist: %s",
  (code) => {
    for (const state of [
      after(start, fail(code)),
      after(start, finish(), remove(0), remove(0), remove(0), ...add("A"), start, fail(code)),
    ]) {
      expect(state.playlist).toBe(SAMPLE_PLAYLIST);
      expect(state.request.kind).toBe("failed");
    }
  },
);

it("doesn't show the sample for a problem with what was typed", () => {
  expect(after(start, fail("invalid_request")).playlist).toBeNull();
  expect(after(start, fail("artist_not_found", "Gorillaz")).playlist).toBeNull();
});

it("shows the sample with its own artists and leaves the sentence alone", () => {
  const state = after(start, fail("unavailable"));

  expect(viewOf(state)).toBe("ready");
  expect(roadArtists(state).map((artist) => artist.name)).toEqual(SAMPLE_PLAYLIST.artists);
  expect(namesOf(state)).toEqual(namesOf(initialState));
  expect(isStale(state)).toBe(false);
  expect(state.shownIds).toEqual([]);
});

it("offers the first artists again after everything was removed", () => {
  const state = after(remove(0), remove(0), remove(0), { type: "restarted" });

  expect(state.picks).toEqual(initialState.picks);
});

it("still avoids the tracks already shown after starting over", () => {
  const state = after(start, finish(), remove(0), remove(0), remove(0), { type: "restarted" });

  expect(state.shownIds).toEqual(["track-1", "track-2"]);
});

it.each([
  ["artist_not_found", "Gorilaz"],
  ["invalid_request", undefined],
] as const)("never announces success after %s, also once the visitor types", (code, artist) => {
  const refused = [start, finish(), ...add("Gorilaz"), start, fail(code, artist)];

  expect(after(...refused).notice).toEqual({ text: "It failed.", isError: true });
  expect(announcementOf(after(...refused))).toBe("");
  expect(announcementOf(after(...refused, { type: "typed", text: "Gorillaz" }))).toBe("");
  expect(announcementOf(after(...refused, start, finish()))).toMatch(/^Playlist ready/);
});

it("isn't stale when an artist was removed and added back", () => {
  const state = after(start, finish(), remove(0), ...add("daft punk"));

  expect(isStale(state)).toBe(false);
  expect(state.notice?.text).toBe("daft punk added.");
});

it("announces results and failures", () => {
  expect(announcementOf(after(start))).toBe("Building your playlist.");
  expect(announcementOf(after(start, finish()))).toBe(
    "Playlist ready. 2 tracks from Daft Punk, Tame Impala and Gorillaz.",
  );
  expect(announcementOf(after(start, finish(), start, fail("unavailable")))).toBe("It failed.");
  expect(announcementOf(after(start, fail("unavailable")))).toBe(
    "It failed. Here is a sample playlist by invented artists.",
  );
});

it("keeps the playlist when Spotify doesn't know the only artist in the sentence", () => {
  const replaced = [...add("Gorilaz"), remove(0), remove(0), remove(0)];
  const state = after(start, finish(), ...replaced, start, fail("artist_not_found", "Gorilaz"));

  expect(state.playlist).not.toBeNull();
  expect(viewOf(state)).toBe("ready");
  expect(roadArtists(state).map((artist) => artist.name)).toEqual(state.playlist?.artists);
});

it("shows what is wrong with a request beside the box", () => {
  const state = after(start, finish(), start, fail("invalid_request"));

  expect(state.notice).toEqual({ text: "It failed.", isError: true });
});
