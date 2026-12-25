import { useEffect, useRef } from "react";
import type { CopyResult } from "./useCopy";

interface CopyNoteProps {
  result: CopyResult | null;
  onDismiss: () => void;
}

/** What to do with the copied playlist. The live region stays on the page so its text is heard. */
export function CopyNote({ result, onDismiss }: CopyNoteProps) {
  return (
    <div className={result ? "note" : "note is-empty"}>
      {result?.refusedText && <ManualCopy text={result.refusedText} />}
      <div role="status">
        {result && !result.refusedText && (
          <h3>
            {result.kind === "links"
              ? `${result.count} track links copied`
              : `${result.count} tracks copied as text`}
          </h3>
        )}
        {result?.kind === "links" && <PasteInSpotify />}
        {result?.kind === "text" && <PasteInConverter />}
      </div>
      {result && (
        <button className="button" type="button" onClick={onDismiss}>
          Close
        </button>
      )}
    </div>
  );
}

const PasteInSpotify = () => (
  <ol>
    <li>Make a new playlist in Spotify’s desktop app.</li>
    <li>Click an empty part of it, not the search bar.</li>
    <li>Press Ctrl+V, or Cmd+V on a Mac.</li>
  </ol>
);

const PasteInConverter = () => (
  <p>
    Paste them into{" "}
    <a href="https://www.tunemymusic.com/" target="_blank" rel="noopener">
      Tune My Music
    </a>
    , a separate service that builds a playlist from a typed list.
  </p>
);

function ManualCopy({ text }: { text: string }) {
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    box.current?.focus();
    box.current?.select();
  }, [text]);

  return (
    <>
      <label htmlFor="manual-copy">
        Your browser didn’t allow copying. Copy this text yourself.
      </label>
      <textarea id="manual-copy" ref={box} value={text} readOnly rows={5} />
    </>
  );
}
