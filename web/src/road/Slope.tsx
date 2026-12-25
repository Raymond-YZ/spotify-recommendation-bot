import {
  type CSSProperties,
  type ReactNode,
  type RefObject,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { PickedArtist } from "../playlist/state";
import type { Track } from "../playlist/types";
import { planFrame } from "./geometry";
import { Hill } from "./Hill";
import { type Measured, RoadMap } from "./RoadMap";

/** Matches the breakpoint in the style sheets. */
const COMPACT = "(max-width: 820px)";

interface SlopeProps {
  artists: PickedArtist[];
  tracks: Track[];
  isBuilding: boolean;
  /** The playlist, with `data-stop` where a road should call and `data-lanes-end` on the whole of it. */
  children: ReactNode;
}

/** The hill: a house for each artist, and roads down beside the playlist. */
export function Slope({ artists, tracks, isBuilding, children }: SlopeProps) {
  const box = useRef<HTMLDivElement>(null);
  const { width, isCompact, measured } = useMeasured(box);
  const frame = useMemo(
    () => planFrame(width, isCompact, artists.length),
    [width, isCompact, artists.length],
  );
  const style = {
    "--gutter": `${frame.gutter}px`,
    "--hill": `${frame.hillHeight}px`,
  } as CSSProperties;

  return (
    <div className="slope" ref={box} style={style}>
      <div className="hill-space">
        <Hill frame={frame} />
        {/* The sentence already names the artists, so these labels are only for the eye. */}
        <ul className="home-names" aria-hidden="true">
          {artists.map((artist, index) => (
            <li
              key={artist.slot}
              style={{
                left: frame.labelCentres[index],
                top: (frame.homes[index]?.y ?? 0) - frame.houseWidth.home * 0.88 - 4,
                width: frame.labelWidth,
              }}
            >
              <span>{artist.name}</span>
            </li>
          ))}
        </ul>
      </div>
      {artists.length > 0 && (
        <RoadMap
          frame={frame}
          measured={measured}
          artists={artists}
          tracks={tracks}
          isBuilding={isBuilding}
        />
      )}
      {children}
      {artists.length > 0 && <div className="slope-foot" />}
    </div>
  );
}

const NOTHING_MEASURED: Measured = { height: 0, lanesEnd: 0, rows: [] };

function useMeasured(box: RefObject<HTMLDivElement | null>) {
  const [width, setWidth] = useState(0);
  const [measured, setMeasured] = useState(NOTHING_MEASURED);

  const measure = () => {
    if (!box.current) return;
    const next = measureRows(box.current);
    setWidth(box.current.clientWidth);
    setMeasured((last) => (isSame(last, next) ? last : next));
  };

  // After every render, because any of them can move the rows. It settles in one more render.
  useLayoutEffect(measure);

  // Resizing the window, a font arriving and longer text all change the size of the slope.
  useLayoutEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(measure);
    observer.observe(box.current);
    return () => observer.disconnect();
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- `measure` only reads the ref.
  }, []);

  return { width, measured, isCompact: window.matchMedia(COMPACT).matches };
}

function measureRows(box: HTMLElement): Measured {
  const top = box.getBoundingClientRect().top;
  const rows = [...box.querySelectorAll("[data-stop]")].map((element) => {
    const cover = element.getBoundingClientRect();
    return Math.round(cover.top - top + cover.height / 2);
  });
  const playlist = box.querySelector("[data-lanes-end]")?.getBoundingClientRect();
  return {
    height: box.clientHeight,
    lanesEnd: Math.round((playlist?.bottom ?? top) - top),
    rows,
  };
}

const isSame = (a: Measured, b: Measured) =>
  a.height === b.height &&
  a.lanesEnd === b.lanesEnd &&
  a.rows.length === b.rows.length &&
  a.rows.every((row, index) => row === b.rows[index]);
