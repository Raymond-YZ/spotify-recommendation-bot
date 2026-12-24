export type System = "windows" | "mac" | "other";

/** Phones and tablets, where Spotify has no place to paste a list of links. */
export const isTouchDevice = () => window.matchMedia("(hover: none) and (pointer: coarse)").matches;

export const prefersStillness = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function visitorSystem(): System {
  const agent = navigator.userAgent;
  if (agent.includes("Windows")) return "windows";
  // An iPad says it is a Mac, but no Mac has a touch screen.
  if (agent.includes("Macintosh") && navigator.maxTouchPoints < 2) return "mac";
  return "other";
}
