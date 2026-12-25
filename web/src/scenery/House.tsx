import { memo } from "react";

interface Walls {
  wall: string;
  shaded: string;
  roof: string;
}

const CABIN: Walls = { wall: "#c9a08b", shaded: "#a57f6c", roof: "#6d4c47" };

/** One pair of wall colors for each road, in the same order as the road colors. */
const HOME_WALLS: Walls[] = [
  { wall: "#cc8373", shaded: "#a86253", roof: "#6d4c47" },
  { wall: "#8aa9c4", shaded: "#67879f", roof: "#43545c" },
  { wall: "#cfae74", shaded: "#aa8a52", roof: "#6d4c47" },
  { wall: "#b095b8", shaded: "#8c7196", roof: "#43545c" },
  { wall: "#86b0a8", shaded: "#648d86", roof: "#43545c" },
];

const GLASS = "#3f4f57";
const LAMPLIGHT = "#ffd05f";
const WINDOWS = "M28 84h13v18H28zM72 84h13v18H72zM103 82h18v20h-18zM48 50h16v16H48z";
const BARS = "M34.5 84v18M28 93h13M78.5 84v18M72 93h13M112 82v20M103 92h18M56 50v16M48 58h16";

interface HouseProps {
  x: number;
  /** Where the walls meet the ground. */
  y: number;
  width: number;
  /** The road that starts here, for an artist's own house. */
  slot?: number;
  isLit?: boolean;
}

export const House = memo(function House({ x, y, width, slot, isLit = false }: HouseProps) {
  const scale = width / 150;
  const { wall, shaded, roof } = (slot === undefined ? undefined : HOME_WALLS[slot]) ?? CABIN;
  return (
    <g transform={`translate(${x - 76 * scale} ${y - 124 * scale}) scale(${scale})`}>
      {isLit && <ellipse cx="76" cy="126" rx="76" ry="10" fill="#ffcf6b" opacity=".6" />}
      <path d="M84 0h13v30H84z" fill={shaded} />
      <path d="M20 62h72v62H20z" fill={wall} />
      <path d="M92 62h40v62H92z" fill={shaded} />
      <path d="M56 22 92 66H20z" fill={wall} />
      <path d="M56 20h46l38 46H94z" fill={roof} />
      <path d="M56 20 14 70" stroke={roof} strokeWidth="5" />
      <path d="M48 92h17v32H48z" fill={shaded} />
      {isLit && (
        <path
          d={WINDOWS}
          fill="none"
          stroke={LAMPLIGHT}
          strokeWidth="9"
          strokeLinejoin="round"
          opacity=".4"
        />
      )}
      <path d={WINDOWS} fill={isLit ? LAMPLIGHT : GLASS} />
      <path d={BARS} stroke={isLit ? "#8a6a3c" : wall} strokeWidth="1.6" />
      <path d="M82-6h17v7H82z" fill="#fff" />
      <path
        d="M55 15h48q5 0 8 4l28 34q-6 8-13 2-8 7-15 0-9 6-15-2-6 2-9-3L58 23 17 70l-5-5z"
        fill="#fff"
      />
    </g>
  );
});
