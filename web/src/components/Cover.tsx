import { useState } from "react";
import type { Track } from "../playlist/types";
import { DrawnCover } from "./DrawnCover";

/** Spotify's cover art, unaltered. Without one, a plain tile keeps its place. */
export function Cover({ track }: { track: Track }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  if (track.drawing !== undefined) return <DrawnCover drawing={track.drawing} />;
  if (track.coverUrl === null || track.coverUrl === failedUrl) {
    return <span className="cover is-missing" data-stop />;
  }
  return (
    <img
      className="cover"
      data-stop
      src={track.coverUrl}
      alt=""
      width="60"
      height="60"
      loading="lazy"
      decoding="async"
      onError={() => setFailedUrl(track.coverUrl)}
    />
  );
}
