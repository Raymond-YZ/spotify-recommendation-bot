import { useEffect, useState } from "react";

const SLOW_AFTER_MS = 4_000;
const VERY_SLOW_AFTER_MS = 15_000;

export type Wait = "short" | "slow" | "very slow";

/** How long the current wait has taken, in the steps that the page explains. */
export function useWait(isWaiting: boolean): Wait {
  const [wait, setWait] = useState<Wait>("short");
  useEffect(() => {
    if (!isWaiting) return;
    const timers = [
      setTimeout(() => setWait("slow"), SLOW_AFTER_MS),
      setTimeout(() => setWait("very slow"), VERY_SLOW_AFTER_MS),
    ];
    return () => {
      timers.forEach(clearTimeout);
      setWait("short");
    };
  }, [isWaiting]);
  return wait;
}
