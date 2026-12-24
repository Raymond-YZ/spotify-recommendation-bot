import type { Playlist, Track } from "../playlist/types";

const TIMEOUT_MS = 45_000;
const ERROR_CODES = [
  "artist_not_found",
  "invalid_request",
  "too_many_requests",
  "unavailable",
] as const;

export type ErrorCode = (typeof ERROR_CODES)[number];

export interface PlaylistRequest {
  artists: string[];
  justShown: string[];
}

/** A failure with a message that can be shown to the visitor. */
export class PlaylistError extends Error {
  readonly code: ErrorCode;
  /** The typed name that Spotify doesn't know. */
  readonly artist: string | undefined;

  constructor(code: ErrorCode, message: string, artist?: string) {
    super(message);
    this.name = "PlaylistError";
    this.code = code;
    this.artist = artist;
  }
}

/** Ask for a playlist. Every failure is a PlaylistError, except when `signal` cancels it. */
export async function requestPlaylist(
  request: PlaylistRequest,
  signal: AbortSignal,
): Promise<Playlist> {
  // One controller for both reasons to stop, as Safari only has AbortSignal.any since 17.4.
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), TIMEOUT_MS);
  signal.addEventListener("abort", () => stop.abort(signal.reason));
  try {
    const response = await fetch("/api/playlist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal: stop.signal,
    });
    const body = await readJson(response);
    if (!response.ok) throw toError(body);
    return toPlaylist(body);
  } catch (error) {
    if (signal.aborted || error instanceof PlaylistError) throw error;
    throw new PlaylistError(
      "unavailable",
      stop.signal.aborted
        ? "The playlist took too long to build. Try again in a minute."
        : "Couldn't reach Common Ground. Check your internet connection and try again.",
    );
  } finally {
    clearTimeout(timer);
  }
}

/** A gateway can answer with a web page, which is no more useful than an empty answer. */
async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function toError(body: unknown): PlaylistError {
  const error = isRecord(body) ? body.error : null;
  if (!isRecord(error) || !isText(error.message)) return unreadable();
  const code = ERROR_CODES.find((known) => known === error.code) ?? "unavailable";
  return new PlaylistError(code, error.message, isText(error.artist) ? error.artist : undefined);
}

function toPlaylist(body: unknown): Playlist {
  if (!isRecord(body) || !isTextList(body.artists) || !Array.isArray(body.tracks)) {
    throw unreadable();
  }
  if (body.artists.length === 0 || body.tracks.length === 0) throw unreadable();
  return { artists: body.artists, tracks: body.tracks.map(toTrack) };
}

function toTrack(value: unknown): Track {
  if (
    !isRecord(value) ||
    !isText(value.id) ||
    !isText(value.title) ||
    !isText(value.artist) ||
    !isText(value.url) ||
    !value.url.startsWith("https://open.spotify.com/") ||
    typeof value.durationMs !== "number" ||
    !(value.coverUrl === null || isText(value.coverUrl)) ||
    !isTextList(value.near)
  ) {
    throw unreadable();
  }
  const { id, title, artist, url, durationMs, coverUrl, near } = value;
  return { id, title, artist, url, durationMs, coverUrl, near };
}

const unreadable = () =>
  new PlaylistError(
    "unavailable",
    "Common Ground sent an answer this page can't read. Try again in a minute.",
  );

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null;

const isText = (value: unknown): value is string => typeof value === "string" && value !== "";

const isTextList = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every(isText);
