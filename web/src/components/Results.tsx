import { type RefObject, useRef } from "react";
import { type State, isSample, isStale, viewOf } from "../playlist/state";
import { joinNames } from "../playlist/text";
import type { Track } from "../playlist/types";
import { CopyNote } from "./CopyNote";
import { SpotifyIcon } from "./SpotifyIcon";
import { TrackRow } from "./TrackRow";
import { useCopy } from "./useCopy";
import { type Wait, useWait } from "./useWait";

const PLACEHOLDER_ROWS = 12;
const NO_TRACKS: Track[] = [];

const WAIT_TEXT: Record<Wait, string> = {
  short: "Looking up who is near your artists.",
  // Kept short, so that the rows below barely move when it appears.
  slow: "Still looking. ListenBrainz allows one lookup a second, so this can take 10 seconds or more.",
  "very slow": "This is taking longer than usual, but it’s still going.",
};

interface ResultsProps {
  state: State;
  sectionRef: RefObject<HTMLElement | null>;
  onBuild: () => void;
  onRestart: () => void;
  onOpenSample: () => void;
}

export function Results({ state, sectionRef, onBuild, onRestart, onOpenSample }: ResultsProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const view = viewOf(state);
  const wait = useWait(view === "loading");
  const tracks = view === "ready" ? (state.playlist?.tracks ?? NO_TRACKS) : NO_TRACKS;
  const { kind, copy, result, dismiss } = useCopy(tracks);
  const isShowingSample = view === "ready" && isSample(state);
  const hasButtons = view === "loading" || (view === "ready" && !isShowingSample);

  /** These buttons disappear when pressed, so the heading above the result takes the focus. */
  const thenFocusHeading = (action: () => void) => () => {
    action();
    heading.current?.focus({ preventScroll: true });
  };

  return (
    <section
      className="results wrap"
      ref={sectionRef}
      data-lanes-end
      aria-labelledby="results-heading"
      aria-busy={view === "loading"}
    >
      <div className="results-bar">
        <h2 id="results-heading" ref={heading} tabIndex={-1}>
          {headingFor(state)}
        </h2>
        {hasButtons && (
          <div className="results-buttons">
            <button
              className={isStale(state) ? "button is-main" : "button"}
              type="button"
              aria-disabled={view === "loading"}
              onClick={() => view === "ready" && onBuild()}
            >
              {isStale(state) ? "Update playlist" : "Shuffle again"}
            </button>
            <button
              className="button"
              type="button"
              aria-disabled={view === "loading"}
              onClick={() => view === "ready" && void copy()}
            >
              {kind === "links" ? "Copy for Spotify" : "Copy as text"}
            </button>
          </div>
        )}
      </div>

      {view === "loading" && <p className="hint">{WAIT_TEXT[wait]}</p>}
      {view === "ready" && <ReadyHint state={state} />}
      <CopyNote result={result} onDismiss={dismiss} />

      {state.request.kind === "failed" && (
        <div className="note">
          <p>{state.request.error.message}</p>
          <div className="results-buttons">
            <button className="button is-main" type="button" onClick={thenFocusHeading(onBuild)}>
              Try again
            </button>
            {!isShowingSample && (
              <button className="button" type="button" onClick={thenFocusHeading(onOpenSample)}>
                Show a sample playlist
              </button>
            )}
          </div>
        </div>
      )}
      {isShowingSample && state.request.kind !== "failed" && (
        <button className="button is-main" type="button" onClick={thenFocusHeading(onBuild)}>
          Try your artists again
        </button>
      )}

      {view === "empty" && (
        <div className="void">
          <p>Add one to five artists, or start with these three.</p>
          <button className="button" type="button" onClick={thenFocusHeading(onRestart)}>
            Use Daft Punk, Tame Impala and Gorillaz
          </button>
        </div>
      )}
      {view === "waiting" && (
        <p className="void">Press Build playlist when the sentence has the artists you want.</p>
      )}

      {(view === "loading" || view === "ready") && (
        <ul className="tracks">
          {view === "loading"
            ? Array.from({ length: PLACEHOLDER_ROWS }, (_, index) => (
                <li key={index} className="track is-placeholder" />
              ))
            : tracks.map((track) => <TrackRow key={track.id} track={track} />)}
        </ul>
      )}
      {view === "ready" && (
        <p className="source">
          {isShowingSample ? (
            "Sample artists and tracks"
          ) : (
            <>
              <SpotifyIcon /> Music data from Spotify
            </>
          )}
        </p>
      )}
    </section>
  );
}

function headingFor(state: State): string {
  switch (viewOf(state)) {
    case "empty":
      return "No artists yet";
    case "waiting":
      return "No playlist yet";
    case "failed":
      return "The playlist didn’t arrive";
    case "loading":
      return "Building your playlist";
    case "ready":
      return isSample(state) ? "Sample playlist" : "Your playlist";
  }
}

function ReadyHint({ state }: { state: State }) {
  const artists = state.playlist?.artists ?? [];
  if (isSample(state)) {
    return (
      <p className="hint">
        These artists and tracks are invented, to show how the page works. Roads meet at a lit house
        when artists share someone.
      </p>
    );
  }
  if (isStale(state)) {
    return (
      <p className="hint is-stale">
        Your artists have changed. This playlist is still the one for {joinNames(artists)}.
      </p>
    );
  }
  return (
    <p className="hint">
      {artists.length > 1
        ? "Roads meet at a lit house when those artists share someone."
        : "Each house is a track by someone near your artist. Add another artist to see roads meet."}
    </p>
  );
}
