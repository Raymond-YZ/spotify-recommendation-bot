import type { ReactNode } from "react";

/** Covers for the invented sample tracks. */
export function DrawnCover({ drawing }: { drawing: number }) {
  return (
    <svg className="cover" data-stop viewBox="0 0 100 100" aria-hidden="true">
      {DRAWINGS[drawing % DRAWINGS.length]}
    </svg>
  );
}

const paint = (background: string, shapes: ReactNode) => (
  <>
    <path d="M0 0h100v100H0z" fill={background} />
    {shapes}
  </>
);

const stripes = (background: string, first: string, second: string) =>
  paint(
    background,
    <>
      <path d="M12 0h12L-2 100h-12zM60 0h12L46 100H34zM108 0h12L94 100H82z" fill={first} />
      <path d="M36 0h12L22 100H10zM84 0h12L70 100H58z" fill={second} />
    </>,
  );

const hills = (background: string, far: string, near: string) =>
  paint(
    background,
    <>
      <path d="M0 76 28 48 46 63 54 30 100 72v28H0z" fill={far} />
      <path d="M0 88 34 70 62 84 100 66v34H0z" fill={near} />
    </>,
  );

const cottage = (background: string, wall: string, roof: string) =>
  paint(
    background,
    <>
      <path d="M14 38h72v48H14z" fill={wall} />
      <path d="M8 38 50 10l42 28z" fill={roof} />
      <path d="M42 86V62h16v24z" fill={background} />
    </>,
  );

const DRAWINGS = [
  paint(
    "#1f3a5f",
    <>
      <path d="M42 24h34v34H42z" fill="#f2c14e" />
      <path d="M0 58h100v42H0zM14 36h7v22h-7z" fill="#f7f0e3" />
      <path d="M0 67h100M0 74h62M44 81h56" stroke="#1f3a5f" strokeWidth="1.6" />
    </>,
  ),
  hills("#bcd4e6", "#143642", "#ec9a29"),
  stripes("#7d4f50", "#f9dec9", "#2f2a3a"),
  paint(
    "#e9d8e4",
    <>
      <path d="M20 14h60v72H20z" fill="#7a2e4d" />
      <path d="M50 14v72M20 46h60" stroke="#e9d8e4" strokeWidth="4" />
      <path d="M27 62h18v18H27z" fill="#d98e04" />
    </>,
  ),
  cottage("#c8553d", "#ffd5c2", "#28536b"),
  stripes("#e8e4da", "#2b4c7e", "#e07a3f"),
  stripes("#f0a202", "#3a1772", "#fbe9c6"),
  hills("#e9d8e4", "#7a2e4d", "#d98e04"),
  paint(
    "#d1495b",
    <>
      <path d="M12 60h10v40H12zM46 30h10v70H46zM80 48h10v52H80z" fill="#f4d6cc" />
      <path d="M29 44h10v56H29zM63 66h10v34H63z" fill="#30323d" />
    </>,
  ),
  paint(
    "#26547c",
    <>
      <circle cx="46" cy="42" r="26" fill="#ffd9a0" />
      <path d="M0 100V80l100-22v42z" fill="#ef767a" />
    </>,
  ),
  cottage("#4a4e8f", "#f5b0a1", "#f7f3ea"),
  paint(
    "#f6e27f",
    <>
      <path d="M50 96Q22 62 10 40q20 14 40 56M50 96Q78 62 90 40q-20 14-40 56" fill="#e2574c" />
      <path d="M50 96Q36 58 32 26q16 26 18 70M50 96q14-38 18-70-16 26-18 70" fill="#253237" />
    </>,
  ),
];
