import type { Playlist, Track } from "./playlist/types";

export const makeTrack = (changes: Partial<Track> = {}): Track => ({
  id: "track-1",
  title: "One More Time",
  artist: "Daft Punk",
  url: "https://open.spotify.com/track/track-1",
  durationMs: 200_000,
  coverUrl: "https://i.scdn.co/image/1",
  near: [],
  ...changes,
});

export const makePlaylist = (changes: Partial<Playlist> = {}): Playlist => ({
  artists: ["Daft Punk", "Tame Impala", "Gorillaz"],
  tracks: [
    makeTrack(),
    makeTrack({
      id: "track-2",
      title: "Electric Feel",
      artist: "MGMT",
      url: "https://open.spotify.com/track/track-2",
      near: ["Daft Punk", "Tame Impala"],
    }),
  ],
  ...changes,
});
