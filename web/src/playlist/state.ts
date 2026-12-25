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
  | { kind: "failed"; error: PlaylistError }
  /** Something typed was wrong. The notice beside the box says what. */
  | { kind: "refused" };

export interface State {
  picks: PickedArtist[];
  /** The text in the "Add an artist" box. */
  draft: string;
  notice: Notice | null;
  playlist: Playlist | null;
  request: Request;
  /**
   * Ids of the tracks in the last two playlists, newest first, for the next one to avoid. The
   * server treats them all alike, so with older ones it could run out and repeat the last playlist.
   */
  shownIds: string[];
  /** The part of `shownIds` that came from the last playlist. */
  latestIds: string[];
}

export type Action =
  | { type: "typed"; text: string }
  | { type: "added" }
  | { type: "removed"; index: number }
  | { type: "restarted" }
  | { type: "build started" }
  | { type: "build finished"; playlist: Playlist }
  | { type: "build failed"; error: PlaylistError };

export type View = "empty" | "waiting" | "loading" | "ready";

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
  latestIds: [],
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
      return { ...initialState, shownIds: state.shownIds, latestIds: state.latestIds };
    case "build started":
      return { ...state, notice: null, request: { kind: "loading", artists: namesOf(state) } };
    case "build finished":
      return finish(state, action.playlist);
    case "build failed":
      return fail(state, action.error);
  }
}

export const namesOf = (state: State) => state.picks.map((pick) => pick.name);

export const isSample = (state: State) => state.playlist === SAMPLE_PLAYLIST;

export function viewOf(state: State): View {
  if (state.request.kind === "loading") return "loading";
  if (state.playlist) return "ready";
  return state.picks.length === 0 ? "empty" : "waiting";
}

/** Whether the sentence has changed since the playlist was built. */
export const isStale = (state: State) =>
  viewOf(state) === "ready" &&
  !isSample(state) &&
  !hasSameNames(namesOf(state), state.playlist?.artists ?? []);

/** Whether the artists being looked up are still the ones in the sentence. */
export const isBuildingPicks = (state: State) =>
  state.request.kind === "loading" && hasSameNames(namesOf(state), state.request.artists);

/** The artists that the roads belong to. The playlist's own stand in when the sentence has none. */
export function roadArtists(state: State): PickedArtist[] {
  const isPlaylistOnItsOwn = isSample(state) || state.picks.length === 0;
  return viewOf(state) === "ready" && state.playlist && isPlaylistOnItsOwn
    ? toPicks(state.playlist.artists)
    : state.picks;
}

/** In any order, as it makes no difference to a playlist. Neither list repeats a name. */
const hasSameNames = (a: string[], b: string[]) =>
  a.length === b.length && a.every((name) => b.some((other) => isSameName(name, other)));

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
  const picks = without(state.picks, index);
  if (picks.length === 0) return clear(state, "Add at least one artist to build a playlist.");
  return withChange({ ...state, picks }, `${gone.name} removed.`);
}

const without = (picks: PickedArtist[], index: number) =>
  picks.filter((_, other) => other !== index);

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
  const olderIds = state.latestIds.filter((id) => !newIds.includes(id));
  return {
    ...state,
    picks: withSpotifyNames(state.picks, state.request.artists, playlist.artists),
    playlist,
    request: { kind: "idle" },
    shownIds: [...newIds, ...olderIds].slice(0, MAX_JUST_SHOWN),
    latestIds: newIds,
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
  const isUnedited = hasSameNames(
    picks.map((pick) => pick.name),
    asked,
  );
  return isUnedited ? toPicks(found) : picks;
}

function fail(state: State, error: PlaylistError): State {
  if (error.code !== "artist_not_found" && error.code !== "invalid_request") {
    const playlist = state.playlist ?? SAMPLE_PLAYLIST;
    return { ...state, playlist, request: { kind: "failed", error } };
  }
  const refused = withError({ ...state, request: { kind: "refused" } }, error.message);
  const missing = state.picks.findIndex(
    (pick) => error.artist !== undefined && isSameName(pick.name, error.artist),
  );
  if (missing < 0) return refused;
  // The name goes back in the box, so a spelling mistake can be fixed where it was made.
  return {
    ...refused,
    picks: without(state.picks, missing),
    draft: state.draft || (error.artist ?? ""),
  };
}

/** What a screen reader hears when a build starts or ends. */
export function announcementOf(state: State): string {
  if (state.request.kind === "failed") {
    const { message } = state.request.error;
    return isSample(state) ? `${message} Here is a sample playlist by invented artists.` : message;
  }
  if (viewOf(state) === "loading") return "Building your playlist.";
  if (state.request.kind === "refused" || !state.playlist || isSample(state)) return "";
  const { artists, tracks } = state.playlist;
  return `Playlist ready. ${tracks.length} tracks from ${joinNames(artists)}.`;
}
