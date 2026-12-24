import { useId } from "react";

/** Five patterns, so a road can be told apart without its color: solid, twin, dashed, dotted, thin. */
export function RoadLine({ d, slot }: { d: string; slot: number }) {
  const maskId = useId();
  const road = { d, fill: "none", className: `road slot-${slot}` };
  switch (slot) {
    case 1:
      return (
        <>
          <mask id={maskId} maskUnits="userSpaceOnUse" x="-50" y="-50" width="9999" height="9999">
            <rect x="-50" y="-50" width="9999" height="9999" fill="#fff" />
            <path d={d} fill="none" stroke="#000" strokeWidth="3" />
          </mask>
          <g mask={`url(#${maskId})`}>
            <path {...road} strokeWidth="9" />
          </g>
        </>
      );
    case 2:
      return <path {...road} strokeWidth="6" strokeDasharray="13 7" />;
    case 3:
      return <path {...road} strokeWidth="8" strokeDasharray="0 12" strokeLinecap="round" />;
    case 4:
      return <path {...road} strokeWidth="3" />;
    default:
      return <path {...road} strokeWidth="7" />;
  }
}
