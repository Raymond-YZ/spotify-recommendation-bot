import type { Track } from "./types";

export const tidy = (name: string) => name.trim().replace(/\s+/g, " ");

export const isSameName = (a: string, b: string) => tidy(a).toLowerCase() === tidy(b).toLowerCase();

export function joinNames(names: string[]): string {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
}

export function formatDuration(milliseconds: number): string {
  const seconds = Math.round(milliseconds / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function reasonFor(track: Track): string {
  if (track.near.length > 0) return `Near ${joinNames(track.near)}`;
  return track.url === null ? "One of the sample artists" : "You picked this artist";
}

/** Spotify's desktop app turns pasted track links into tracks. */
export const asLinks = (tracks: Track[]) => tracks.map((track) => track.url).join("\n");

export const asText = (tracks: Track[]) =>
  tracks.map((track) => `${track.artist} - ${track.title}`).join("\n");
