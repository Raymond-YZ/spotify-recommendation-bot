import { useState } from "react";
import { isTouchDevice } from "../device";
import { asLinks, asText } from "../playlist/text";
import type { Track } from "../playlist/types";

export interface CopyResult {
  kind: "links" | "text";
  /** Null once it is on the clipboard, or the text to copy by hand if the browser refused. */
  refusedText: string | null;
  count: number;
}

/** Copies tracks: as links for Spotify's desktop app, or as a typed list on a phone. */
export function useCopy(tracks: Track[]) {
  const kind = isTouchDevice() ? "text" : "links";
  const [latest, setLatest] = useState<{ tracks: Track[]; result: CopyResult } | null>(null);

  // The result is only about the tracks it was made from. Forgotten and not just hidden, or it
  // would come back, and take the focus, when a failed build brings the same tracks back.
  if (latest && latest.tracks !== tracks) setLatest(null);

  const copy = async () => {
    const text = kind === "links" ? asLinks(tracks) : asText(tracks);
    const isCopied = await writeToClipboard(text);
    const refusedText = isCopied ? null : text;
    setLatest({ tracks, result: { kind, refusedText, count: tracks.length } });
  };

  return {
    kind,
    copy,
    result: latest?.tracks === tracks ? latest.result : null,
    dismiss: () => setLatest(null),
  } as const;
}

async function writeToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
