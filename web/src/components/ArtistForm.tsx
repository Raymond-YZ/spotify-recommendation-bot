import { type RefObject, useEffect, useRef } from "react";
import type { Notice } from "../playlist/state";

interface ArtistFormProps {
  draft: string;
  notice: Notice | null;
  /** True while the artists in the sentence are already being looked up. */
  isBuilding: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  onType: (text: string) => void;
  onAdd: () => void;
  onBuild: () => void;
}

export function ArtistForm(props: ArtistFormProps) {
  const { draft, notice, isBuilding, inputRef, onType, onAdd, onBuild } = props;
  const hasNothingToBuild = isBuilding && draft.trim() === "";
  const isInvalid = notice?.isError ?? false;

  const noticeRef = useRef<HTMLParagraphElement>(null);

  // A failed lookup arrives seconds later, so it leaves a visitor alone who has moved on.
  useEffect(() => {
    if (!notice?.isError) return;
    const active = document.activeElement;
    if (active !== document.body && !active?.closest("[data-starts-builds]")) return;
    // The page may still be gliding down to the playlist, and would carry the message away.
    window.scrollTo({ top: window.scrollY, behavior: "instant" });
    inputRef.current?.focus();
    noticeRef.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [notice, inputRef]);

  return (
    <form
      data-starts-builds
      onSubmit={(event) => {
        event.preventDefault();
        onAdd();
      }}
    >
      <label className="visually-hidden" htmlFor="artist">
        Add an artist
      </label>
      <input
        id="artist"
        ref={inputRef}
        value={draft}
        placeholder="Add an artist"
        autoComplete="off"
        autoCapitalize="words"
        spellCheck={false}
        enterKeyHint="done"
        aria-describedby="artist-notice"
        aria-invalid={isInvalid || undefined}
        onChange={(event) => onType(event.target.value)}
      />
      <button className="button">Add</button>
      <button
        className="button is-main"
        type="button"
        aria-disabled={hasNothingToBuild}
        onClick={() => {
          if (!hasNothingToBuild) onBuild();
        }}
      >
        Build playlist
      </button>
      <p
        id="artist-notice"
        ref={noticeRef}
        className={isInvalid ? "notice is-error" : "notice"}
        role="status"
      >
        {notice?.text}
      </p>
    </form>
  );
}
