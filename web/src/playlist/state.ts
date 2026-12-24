import type { PlaylistError } from "../api/playlist";
import { SAMPLE_PLAYLIST } from "./sample";
import { isSameName, joinNames, tidy } from "./text";
import { MAX_ARTISTS, MAX_JUST_SHOWN, MAX_NAME_LENGTH, type Playlist } from "./types";

/** An artist in the sentence. The slot decides its line pattern, and stays while others change. */
export interface PickedArtist {
  name: string;
  slot: number;
}

export interface Notice {
  text: string;
  isError: boolean;
}

export type Request =
  | { kind: "idle" }
  | { kind: "loading"; artists: string[] }
  | { kind: "failed"; error: PlaylistError };

export interface State {
  picks: PickedArtist[];
  /** The text in the "Add an artist" box. */
  draft: string;
  notice: Notice | null;
  playlist: Playlist | null;
  request: Request;
  /** Ids of the tracks shown so far, newest first. */
  shownIds: string[];
}

export type Action =
  | { type: "typed"; text: string }
  | { type: "added" }
  | { type: "removed"; index: number }
  | { type: "restarted" }
  | { type: "build started" }
  | { type: "build finished"; playlist: Playlist }
  | { type: "build failed"; error: PlaylistError }
  | { type: "sample opened" };

export type View = "empty" | "waiting" | "loading" | "failed" | "ready";

const STARTING_ARTISTS = ["Daft Punk", "Tame Impala", "Gorillaz"];
const SLOTS = [0, 1, 2, 3, 4];

const toPicks = (names: string[]): PickedArtist[] => names.map((name, slot) => ({ name, slot }));

export const initialState: State = {
  picks: toPicks(STARTING_ARTISTS),
  draft: "",
  notice: null,
  playlist: null,
  request: { kind: "idle" },
  shownIds: [],
};

export function reduce(state: State, action: Action): State {
  switch (action.type) {
    case "typed":
      return { ...state, draft: action.text, notice: state.notice?.isError ? null : state.notice };
    case "added":
      return addDraft(state);
    case "removed":
      return removeAt(state, action.index);
    case "restarted":
      return { ...initialState, shownIds: state.shownIds };
    case "build started":
      return { ...state, notice: null, request: { kind: "loading", artists: namesOf(state) } };
    case "build finished":
      return finish(state, action.playlist);
    case "build failed":
      return fail(state, action.error);
    case "sample opened":
      return { ...state, notice: null, playlist: SAMPLE_PLAYLIST, request: { kind: "idle" } };
  }
}

export const namesOf = (state: State) => state.picks.map((pick) => pick.name);

export const isSample = (state: State) => state.playlist === SAMPLE_PLAYLIST;

export function viewOf(state: State): View {
  if (state.picks.length === 0) return "empty";
  if (state.request.kind === "loading") return "loading";
  if (state.playlist) return "ready";
  return state.request.kind === "failed" ? "failed" : "waiting";
}

/** Whether the sentence has changed since the playlist was built. */
export const isStale = (state: State) =>
  viewOf(state) === "ready" &&
  !isSample(state) &&
  !sameList(namesOf(state), state.playlist?.artists ?? []);

/** Whether the artists being looked up are still the ones in the sentence. */
export const isBuildingPicks = (state: State) =>
  state.request.kind === "loading" && sameList(namesOf(state), state.request.artists);

/** The artists that the roads belong to: the sample brings its own. */
export const roadArtists = (state: State): PickedArtist[] =>
  viewOf(state) === "ready" && isSample(state) ? toPicks(SAMPLE_PLAYLIST.artists) : state.picks;

const sameList = (a: string[], b: string[]) =>
  a.length === b.length && a.every((name, index) => name === b[index]);

const withError = (state: State, text: string): State => ({
  ...state,
  notice: { text, isError: true },
});

function addDraft(state: State): State {
  const name = tidy(state.draft);
  if (name === "") return { ...state, draft: "" };
  if (state.picks.some((pick) => isSameName(pick.name, name))) {
    return withError(state, `${name} is already in your list.`);
  }
  if (state.picks.length >= MAX_ARTISTS) {
    return withError(state, "Five artists is the most. Remove one to add another.");
  }
  if (name.length > MAX_NAME_LENGTH) {
    return withError(state, `Artist names can have up to ${MAX_NAME_LENGTH} characters.`);
  }
  const added = {
    ...state,
    draft: "",
    picks: [...state.picks, { name, slot: freeSlot(state.picks) }],
  };
  return withChange(added, `${name} added.`);
}

function removeAt(state: State, index: number): State {
  const gone = state.picks[index];
  if (!gone) return state;
  const picks = state.picks.filter((pick) => pick !== gone);
  if (picks.length === 0) return clear(state, "Add at least one artist to build a playlist.");
  return withChange({ ...state, picks }, `${gone.name} removed.`);
}

const clear = (state: State, text: string): State => ({
  ...state,
  picks: [],
  playlist: null,
  request: { kind: "idle" },
  notice: { text, isError: false },
});

const withChange = (state: State, text: string): State => ({
  ...state,
  notice: {
    text: isStale(state) ? `${text} Build the playlist to update it.` : text,
    isError: false,
  },
});

const freeSlot = (picks: PickedArtist[]) =>
  SLOTS.find((slot) => picks.every((pick) => pick.slot !== slot)) ?? 0;

function finish(state: State, playlist: Playlist): State {
  if (state.request.kind !== "loading") return state;
  const newIds = playlist.tracks.map((track) => track.id);
  const olderIds = state.shownIds.filter((id) => !newIds.includes(id));
  return {
    ...state,
    picks: withSpotifyNames(state.picks, state.request.artists, playlist.artists),
    playlist,
    request: { kind: "idle" },
    shownIds: [...newIds, ...olderIds].slice(0, MAX_JUST_SHOWN),
  };
}

/** Swap typed names for Spotify's. The visitor may have edited the sentence during the build. */
function withSpotifyNames(picks: PickedArtist[], asked: string[], found: string[]): PickedArtist[] {
  if (asked.length === found.length) {
    const spotifyName = new Map(asked.map((name, index) => [name, found[index] ?? name]));
    const renamed = picks.map((pick) => ({
      ...pick,
      name: spotifyName.get(pick.name) ?? pick.name,
    }));
    return renamed.filter(
      (pick, index) => renamed.findIndex((other) => isSameName(other.name, pick.name)) === index,
    );
  }
  // Two typed names were the same artist, so which name became which is unknown.
  const isUnedited = sameList(
    picks.map((pick) => pick.name),
    asked,
  );
  return isUnedited ? toPicks(found) : picks;
}

function fail(state: State, error: PlaylistError): State {
  const missing = state.picks.findIndex(
    (pick) => error.artist !== undefined && isSameName(pick.name, error.artist),
  );
  if (error.code !== "artist_not_found" || missing < 0) {
    return { ...state, request: { kind: "failed", error } };
  }
  // The name goes back in the box, so a spelling mistake can be fixed where it was made.
  const without = removeAt({ ...state, request: { kind: "idle" } }, missing);
  return withError({ ...without, draft: state.draft || (error.artist ?? "") }, error.message);
}

/** What a screen reader hears when a build starts or ends. */
export function announcementOf(state: State): string {
  if (state.request.kind === "failed") return state.request.error.message;
  if (viewOf(state) === "loading") return "Building your playlist.";
  if (viewOf(state) !== "ready" || !state.playlist) return "";
  if (isSample(state)) return "Sample playlist ready. Its artists and tracks are invented.";
  const { artists, tracks } = state.playlist;
  return `Playlist ready. ${tracks.length} tracks from ${joinNames(artists)}.`;
}
