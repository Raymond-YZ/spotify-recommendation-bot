export const MAX_ARTISTS = 5;
export const MAX_NAME_LENGTH = 100;
export const MAX_JUST_SHOWN = 100;

export interface Track {
  id: string;
  title: string;
  artist: string;
  /** Null for a sample track, which isn't on Spotify. */
  url: string | null;
  durationMs: number;
  coverUrl: string | null;
  /** The visitor's artists that this track's artist is similar to. Empty when it is one of them. */
  near: string[];
  /** Which drawn cover a sample track uses. */
  drawing?: number;
}

export interface Playlist {
  artists: string[];
  tracks: Track[];
}
