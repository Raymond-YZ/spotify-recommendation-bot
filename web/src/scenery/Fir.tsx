import { memo } from "react";

const TIERS = 5;
const TIER_GAP = 176 / (TIERS + 1.1);
const TIER_HEIGHT = TIER_GAP * 1.95;
const COLORS = {
  day: { lit: "#7d9f90", shaded: "#557a6c", snow: "#fff", shadedSnow: "#cfdcde" },
  night: { lit: "#2f6460", shaded: "#1b4041", snow: "#dfe9e6", shadedSnow: "#9dbab8" },
};

interface FirProps {
  x: number;
  /** Where the trunk meets the ground. */
  y: number;
  width: number;
  time?: keyof typeof COLORS;
}

/** A fir of five overlapping tiers, lit from the left, with snow on each tier. */
export const Fir = memo(function Fir({ x, y, width, time = "day" }: FirProps) {
  const scale = width / 120;
  const color = COLORS[time];
  return (
    <g transform={`translate(${x - 60 * scale} ${y - 194 * scale}) scale(${scale})`}>
      <path d="M55 176h10v20H55z" fill="#5b4a40" />
      {TIER_PATHS.map((tier) => (
        <g key={tier.litSide}>
          <path d={tier.litSide} fill={color.lit} />
          <path d={tier.shadedSide} fill={color.shaded} />
          <path d={tier.litSnow} fill={color.snow} />
          <path d={tier.shadedSnow} fill={color.shadedSnow} />
        </g>
      ))}
    </g>
  );
});

const TIER_PATHS = [4, 3, 2, 1, 0].map((tier) => {
  const top = 6 + tier * TIER_GAP;
  const half = 13 + (tier + 1) * (40 / TIERS);
  const bottom = top + TIER_HEIGHT;
  const at = (across: number, down: number) =>
    `${(60 + across * half).toFixed(1)} ${(top + down * TIER_HEIGHT).toFixed(1)}`;
  const side = (sign: 1 | -1) =>
    `M${at(0, 0)}C${at(sign * 0.22, 0.5)} ${at(sign * 0.62, 0.82)} ${at(sign, 1)}` +
    `Q${60 + sign * 0.45 * half} ${bottom + 5} 60 ${bottom + 1}z`;
  return {
    litSide: side(-1),
    shadedSide: side(1),
    litSnow:
      `M60 ${top - 1}C${at(-0.22, 0.5)} ${at(-0.62, 0.82)} ${59 - half} ${bottom + 0.5}` +
      `C${at(-0.7, 0.92)} ${at(-0.55, 0.9)} ${at(-0.42, 0.74)}S${at(-0.12, 0.62)} ${at(0, 0.53)}z`,
    shadedSnow:
      `M60 ${top - 1}C${at(0.22, 0.5)} ${at(0.5, 0.74)} ${at(0.72, 0.86)}` +
      `C${at(0.5, 0.86)} ${at(0.35, 0.62)} ${at(0, 0.53)}z`,
  };
});
