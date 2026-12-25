import { Fir } from "../scenery/Fir";
import type { Frame } from "./geometry";

interface Tree {
  /** How far across the hill, from 0 to 1. */
  across: number;
  /** From the top of the hill, or from its foot when negative. */
  y: number;
  width: number;
}

const WIDE_TREES: Tree[] = [
  { across: 0.035, y: 150, width: 68 },
  { across: 0.068, y: 166, width: 50 },
  { across: 0.94, y: 152, width: 72 },
  { across: 0.973, y: 170, width: 52 },
  { across: 0.915, y: 262, width: 60 },
  { across: 0.955, y: 282, width: 76 },
];
const NARROW_TREES: Tree[] = [
  { across: 0.9, y: -42, width: 34 },
  { across: 0.97, y: -28, width: 46 },
];
const WIDE_ENOUGH_FOR_ALL = 1240;

/** The snowy ground under the artists' houses, with firs at its edges. */
export function Hill({ frame }: { frame: Frame }) {
  const { width: w, hillHeight: h, compact, homes } = frame;
  const far = compact ? 78 : 84;
  const trees = homes.length === 0 ? [] : compact ? NARROW_TREES : WIDE_TREES;
  return (
    <svg className="hill" viewBox={`0 0 ${w} ${h}`} width={w} height={h} aria-hidden="true">
      <path
        className="far-hill"
        d={`M0 ${far}Q${w * 0.22} ${far - 46} ${w * 0.45} ${far - 8}T${w} ${far - 20}V${h}H0z`}
      />
      <path
        className="near-hill"
        d={`M0 ${far + 26}Q${w * 0.3} ${far - 14} ${w * 0.6} ${far + 14}T${w} ${far + 4}V${h}H0z`}
      />
      {trees
        .filter((tree) => compact || w >= WIDE_ENOUGH_FOR_ALL || tree.y > 200)
        .map((tree) => (
          <Fir
            key={tree.across}
            x={w * tree.across}
            y={tree.y < 0 ? h + tree.y : tree.y}
            width={tree.width}
          />
        ))}
    </svg>
  );
}
