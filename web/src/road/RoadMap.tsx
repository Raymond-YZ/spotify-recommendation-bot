import type { PickedArtist } from "../playlist/state";
import { isSameName } from "../playlist/text";
import type { Track } from "../playlist/types";
import { Fir } from "../scenery/Fir";
import { House } from "../scenery/House";
import { type Frame, drawRoads } from "./geometry";
import { RoadLine } from "./RoadLine";

/** Distances from the top of the slope, measured on the page. */
export interface Measured {
  height: number;
  /** The bottom of the playlist, where the lanes end. */
  lanesEnd: number;
  /** The middle of each track's cover. */
  rows: number[];
}

interface RoadMapProps {
  frame: Frame;
  measured: Measured;
  artists: PickedArtist[];
  /** The tracks on show, or none while a playlist is being built. */
  tracks: Track[];
  /** Draws the roads downhill, bit by bit, during a build. */
  isBuilding: boolean;
}

/** The roads from each artist's house, past the tracks, to the house at the foot of the hill. */
export function RoadMap({ frame, measured, artists, tracks, isBuilding }: RoadMapProps) {
  const { width, houseWidth, homes, compact } = frame;
  const { height, lanesEnd, rows } = measured;
  const stops = tracks
    .slice(0, rows.length)
    .map((track, index) => ({ y: rows[index] ?? 0, lanes: lanesOf(track, artists) }));
  const { paths, meets, goal } = drawRoads(frame, stops, { lanesEnd, height });
  const size = { width, height, viewBox: `0 0 ${width} ${height}`, "aria-hidden": true };

  return (
    <>
      <svg {...size} className={isBuilding ? "roads is-growing" : "roads"}>
        {artists.map((artist, index) => (
          <RoadLine key={artist.slot} d={paths[index] ?? ""} slot={artist.slot} />
        ))}
      </svg>
      <svg {...size} className="roads">
        {artists.map((artist, index) => {
          const home = homes[index];
          return (
            home && <House key={artist.slot} {...home} width={houseWidth.home} slot={artist.slot} />
          );
        })}
        {tracks.map((track, index) => {
          const x = meets[index];
          const stop = stops[index];
          if (x === null || x === undefined || !stop) return null;
          const slot = artists[stop.lanes[0] ?? -1]?.slot;
          return track.near.length === 0 ? (
            <Ring key={track.id} x={x} y={stop.y} slot={slot} />
          ) : (
            <House
              key={track.id}
              x={x}
              y={stop.y + houseWidth.stop * 0.38}
              width={houseWidth.stop}
              isLit={track.near.length > 1}
            />
          );
        })}
        <House {...goal} y={goal.y + 14} width={houseWidth.goal} isLit={artists.length > 1} />
        <Foothill width={width} height={height} compact={compact} />
      </svg>
    </>
  );
}

function lanesOf(track: Track, artists: PickedArtist[]): number[] {
  const names = track.near.length > 0 ? track.near : [track.artist];
  return artists.flatMap((artist, index) =>
    names.some((name) => isSameName(name, artist.name)) ? [index] : [],
  );
}

/** A track by the artist whose road this is. */
function Ring({ x, y, slot }: { x: number; y: number; slot: number | undefined }) {
  return (
    <g className={`road slot-${slot}`}>
      <circle cx={x} cy={y} r="9.5" fill="#fff" strokeWidth="5" />
      <circle cx={x} cy={y} r="1.5" strokeWidth="3" />
    </g>
  );
}

/** Night starts here, with firs standing on its edge. */
function Foothill({
  width: w,
  height: h,
  compact,
}: {
  width: number;
  height: number;
  compact: boolean;
}) {
  const trees = compact
    ? [
        { across: 0.78, width: 44 },
        { across: 0.89, width: 62 },
      ]
    : [
        { across: 0.71, width: 58 },
        { across: 0.76, width: 84 },
        { across: 0.9, width: 74 },
        { across: 0.94, width: 54 },
      ];
  return (
    <>
      {trees.map((tree) => (
        <Fir key={tree.across} x={w * tree.across} y={h - 4} width={tree.width} time="night" />
      ))}
      <path
        className="night-hill"
        d={`M0 ${h - 14}Q${w * 0.3} ${h - 34} ${w * 0.55} ${h - 12}T${w} ${h - 16}V${h + 2}H0z`}
      />
    </>
  );
}
