import { type RefObject, useEffect } from "react";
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
  const isInvalid = notice?.isError ?? false;

  // A failed lookup arrives seconds later, so it only takes the focus if nothing else has it.
  useEffect(() => {
    if (!notice?.isError) return;
    const active = document.activeElement;
    if (active === document.body || inputRef.current?.form?.contains(active)) {
      inputRef.current?.focus();
    }
  }, [notice, inputRef]);

  return (
    <form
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
        aria-disabled={isBuilding}
        onClick={() => {
          if (!isBuilding || draft.trim() !== "") onBuild();
        }}
      >
        Build playlist
      </button>
      <p id="artist-notice" className={isInvalid ? "notice is-error" : "notice"} role="status">
        {notice?.text}
      </p>
    </form>
  );
}
