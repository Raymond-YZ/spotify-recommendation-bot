import { formatDuration, reasonFor } from "../playlist/text";
import type { Track } from "../playlist/types";
import { Cover } from "./Cover";

export function TrackRow({ track }: { track: Track }) {
  return (
    <li className="track">
      <Cover track={track} />
      <div className="track-text">
        <strong>{track.title}</strong>
        <p>{track.artist}</p>
        <p className="reason">{reasonFor(track)}</p>
      </div>
      <time dateTime={`PT${Math.round(track.durationMs / 1000)}S`}>
        {formatDuration(track.durationMs)}
      </time>
      {track.url && (
        <a className="track-link" href={track.url} target="_blank" rel="noopener">
          Open in Spotify
          <span className="visually-hidden">
            : {track.title} by {track.artist}
          </span>
        </a>
      )}
    </li>
  );
}
