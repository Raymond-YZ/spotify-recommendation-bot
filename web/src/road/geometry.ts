/** Where the houses stand and how the roads run. Pure functions, measured in CSS pixels. */

export interface Point {
  x: number;
  y: number;
}

/** What the slope's width and number of artists decide, before any row is measured. */
export interface Frame {
  width: number;
  compact: boolean;
  /** Height of the hill between the sky and the playlist. */
  hillHeight: number;
  /** Space beside the playlist that the roads run in. */
  gutter: number;
  /** The x of each artist's road beside the playlist. */
  lanes: number[];
  /** Where each artist's house touches the ground. */
  homes: Point[];
  /** Where each artist's name is centred, kept on screen. */
  labelCentres: number[];
  labelWidth: number;
  houseWidth: { home: number; stop: number; goal: number };
}

/** A track's row: how far down it is, and the lanes of the artists it belongs to. */
export interface Stop {
  y: number;
  lanes: number[];
}

export interface Roads {
  /** One SVG path for each artist. */
  paths: string[];
  /** The x where each stop's roads meet, or null if none of its artists has a road. */
  meets: (number | null)[];
  /** Where all roads end. */
  goal: Point;
}

const CONTENT_WIDTH = 1080;
const ROAD_SPACING_AT_STOP = 9;
const ROAD_SPACING_AT_GOAL = 7;

const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));

const range = (count: number) => Array.from({ length: count }, (_, index) => index);

export function planFrame(width: number, compact: boolean, count: number): Frame {
  const houseWidth = compact ? { home: 58, stop: 38, goal: 62 } : { home: 94, stop: 64, goal: 100 };
  if (count === 0) {
    return {
      width,
      compact,
      hillHeight: 110,
      gutter: 0,
      lanes: [],
      homes: [],
      labelCentres: [],
      labelWidth: 0,
      houseWidth,
    };
  }

  const padding = compact ? 16 : 32;
  const left = Math.max(0, (width - CONTENT_WIDTH) / 2) + padding;
  const inner = Math.min(width, CONTENT_WIDTH) - 2 * padding;
  const spacing = laneSpacing(width, compact, count);
  const firstLane = left + (compact ? 12 : 40) + (!compact && count < 3 ? 35 : 0);
  const labelWidth =
    compact && count > 2 ? Math.min(130, (inner / count) * 1.6) : Math.min(300, inner / count - 8);
  const homes = range(count).map((index) => ({
    x: left + (inner * (index + 0.5)) / count,
    y: homeHeight(compact, count, index),
  }));

  return {
    width,
    compact,
    hillHeight: compact ? (count > 3 ? 320 : 304) : 300,
    gutter: compact ? 36 + (count - 1) * spacing : Math.max(200, (count - 1) * spacing + 110),
    lanes: range(count).map((index) => firstLane + index * spacing),
    homes,
    labelCentres: homes.map(({ x }) => clamp(x, 4 + labelWidth / 2, width - 4 - labelWidth / 2)),
    labelWidth,
    houseWidth,
  };
}

function laneSpacing(width: number, compact: boolean, count: number): number {
  if (compact && width >= 600) return 24;
  if (compact) return count > 3 ? 14 : 17;
  return Math.min(76, Math.min(270, width / 4) / Math.max(1, count - 1));
}

/** Neighbouring houses stand at two heights, so their names have room on a phone. */
function homeHeight(compact: boolean, count: number, index: number): number {
  const isLower = count > 2 && index % 2 === 1;
  if (compact) return isLower ? (count > 3 ? 210 : 194) : 112;
  return isLower ? 166 : 132;
}

/**
 * Lead every road down its lane, bend it to the house at each stop it shares, and end them all
 * at one house near `height`. `lanesEnd` is how far the lanes run when there are no stops.
 */
export function drawRoads(
  frame: Frame,
  stops: Stop[],
  { lanesEnd, height }: { lanesEnd: number; height: number },
): Roads {
  const { lanes, homes } = frame;
  const middle = (lanes.length - 1) / 2;
  const goal = { x: ((lanes[0] ?? 0) + (lanes.at(-1) ?? 0)) / 2, y: height - 44 };
  const meets = stops.map((stop) => meetingLane(stop, lanes));
  const lowestHome = Math.max(...homes.map((home) => home.y));
  const last = stops.at(-1)?.y ?? lanesEnd;

  const paths = homes.map((home, index) => {
    const lane = lanes[index] ?? 0;
    const points: Point[] = [
      { x: home.x, y: lowestHome + 6 },
      { x: lane, y: frame.hillHeight + 14 },
      ...stops.map((stop, row) => ({
        x: xAtStop(stop, index, meets[row] ?? lane, lane),
        y: stop.y,
      })),
      { x: lane, y: last + 50 },
      { x: goal.x + (index - middle) * ROAD_SPACING_AT_GOAL, y: goal.y },
    ];
    return `M${round(home.x)} ${round(home.y - 4)}` + joinPoints(points);
  });
  return { paths, meets, goal };
}

/** Roads meet on a lane of their own, so the other roads can pass by. */
function meetingLane(stop: Stop, lanes: number[]): number | null {
  const lane = stop.lanes[Math.floor((stop.lanes.length - 1) / 2)];
  return lane === undefined ? null : (lanes[lane] ?? null);
}

function xAtStop(stop: Stop, index: number, meet: number, lane: number): number {
  const place = stop.lanes.indexOf(index);
  if (place < 0) return lane;
  return meet + (place - (stop.lanes.length - 1) / 2) * ROAD_SPACING_AT_STOP;
}

function joinPoints(points: Point[]): string {
  return points
    .map((point, index) => {
      const before = points[index - 1];
      return before ? bend(before, point, index > 1) : `V${round(point.y)}`;
    })
    .join("");
}

/** On a long way down, the road stays in its lane and only bends for the last stretch. */
function bend(from: Point, to: Point, mayWait: boolean): string {
  if (from.x === to.x) return `V${round(to.y)}`;
  if (mayWait && to.y - from.y > 130) {
    return `V${round(to.y - 110)}` + curve({ x: from.x, y: to.y - 110 }, to);
  }
  return curve(from, to);
}

function curve(from: Point, to: Point): string {
  const middle = round((from.y + to.y) / 2);
  return `C${round(from.x)} ${middle} ${round(to.x)} ${middle} ${round(to.x)} ${round(to.y)}`;
}

const round = (value: number) => Math.round(value * 10) / 10;
