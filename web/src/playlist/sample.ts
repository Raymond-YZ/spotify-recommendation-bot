import type { Playlist, Track } from "./types";

const ETTA = "Etta Corvane";
const PAPER = "Paper Weathervane";
const FERRY = "Slow Ferry Kids";

const track = (
  title: string,
  artist: string,
  seconds: number,
  near: string[],
  drawing: number,
): Track => ({
  id: `sample-${drawing}`,
  title,
  artist,
  url: null,
  durationMs: seconds * 1000,
  coverUrl: null,
  near,
  drawing,
});

/** Invented artists and tracks, shown with a label when the real services can't answer. */
export const SAMPLE_PLAYLIST: Playlist = {
  artists: [ETTA, PAPER, FERRY],
  tracks: [
    track("Two coats of white", PAPER, 226, [], 0),
    track("Bicycle in the hallway", "Nadia Threlwick", 266, [ETTA, PAPER, FERRY], 1),
    track("Matinee for one", ETTA, 232, [], 2),
    track("Folding chairs", "Bramble Transit", 220, [ETTA, PAPER, FERRY], 3),
    track("Pockets full of chalk", FERRY, 169, [], 4),
    track("Slow to thaw", "Pale Kiosk", 202, [ETTA, PAPER], 5),
    track("Leave the porch on", FERRY, 223, [], 6),
    track("Dog on the runway", "Hollis Underfern", 178, [ETTA, FERRY], 7),
    track("Your handwriting, my list", ETTA, 128, [], 8),
    track("Half moon, full tank", "Glass Pasture", 219, [PAPER, FERRY], 9),
    track("Quarter past August", PAPER, 266, [], 10),
    track("Loose change choir", "Lantern Arithmetic", 211, [ETTA, PAPER], 11),
  ],
};
