import { type RefObject, useLayoutEffect, useRef } from "react";
import type { PickedArtist } from "../playlist/state";
import { joinNames } from "../playlist/text";

const LONG_WORD = 13;
const OPENING = "Build a playlist from the music shared by";

interface SentenceProps {
  picks: PickedArtist[];
  onRemove: (index: number) => void;
  /** Takes the focus when no artist is left. */
  fallbackFocus: RefObject<HTMLInputElement | null>;
}

/** The page's one sentence, in which every artist can be removed. */
export function Sentence({ picks, onRemove, fallbackFocus }: SentenceProps) {
  const list = useRef<HTMLUListElement>(null);
  const removedIndex = useRef<number | null>(null);

  // The button that had the focus is gone, so its neighbour takes over.
  useLayoutEffect(() => {
    if (removedIndex.current === null) return;
    const buttons = list.current?.querySelectorAll("button") ?? [];
    const next = buttons[Math.min(removedIndex.current, buttons.length - 1)];
    removedIndex.current = null;
    (next ?? fallbackFocus.current)?.focus();
  }, [picks, fallbackFocus]);

  const remove = (index: number) => {
    removedIndex.current = index;
    onRemove(index);
  };

  const names =
    picks.length > 0 ? joinNames(picks.map((pick) => pick.name)) : "the artists you add";

  return (
    <div className="sentence">
      {/* A heading can't contain the list, so its label finishes the sentence. */}
      <h1 aria-label={`${OPENING} ${names}`}>
        {OPENING} {picks.length === 0 && <span className="blank">the artists you add.</span>}
      </h1>
      <ul ref={list} aria-label="Your artists">
        {picks.map((pick, index) => (
          <PickedName
            key={pick.slot}
            pick={pick}
            before={picks.length > 1 && index === picks.length - 1 ? "and " : ""}
            after={punctuation(index, picks.length)}
            onRemove={() => remove(index)}
          />
        ))}
      </ul>
    </div>
  );
}

function punctuation(index: number, count: number): string {
  if (index === count - 1) return ".";
  return count === 2 ? "" : ",";
}

interface PickedNameProps {
  pick: PickedArtist;
  before: string;
  after: string;
  onRemove: () => void;
}

function PickedName({ pick, before, after, onRemove }: PickedNameProps) {
  const words = pick.name.split(" ");
  const lastWord = words.pop() ?? "";
  return (
    <li className={`pick slot-${pick.slot}`}>
      {before}
      {words.length > 0 && <u>{words.join(" ")} </u>}
      {/* The last word stays on one line with its comma and button. */}
      <span className={lastWord.length > LONG_WORD ? "pick-end is-long" : "pick-end"}>
        <u>{lastWord}</u>
        {after}
        <button type="button" onClick={onRemove} aria-label={`Remove ${pick.name}`}>
          <svg viewBox="0 0 12 12" aria-hidden="true">
            <path d="M2 2l8 8M10 2l-8 8" />
          </svg>
        </button>
      </span>{" "}
    </li>
  );
}
