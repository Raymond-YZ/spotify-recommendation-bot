import { useRef } from "react";
import { ArtistForm } from "./components/ArtistForm";
import { Credits } from "./components/Credits";
import { Downloads } from "./components/Downloads";
import { HowItWorks } from "./components/HowItWorks";
import { Results } from "./components/Results";
import { Sentence } from "./components/Sentence";
import { prefersStillness } from "./device";
import { announcementOf, isBuildingPicks, roadArtists, viewOf } from "./playlist/state";
import type { Track } from "./playlist/types";
import { usePlaylist } from "./playlist/usePlaylist";
import { Slope } from "./road/Slope";

const NO_TRACKS: Track[] = [];

export function App() {
  const { state, type, add, remove, addAndBuild, rebuild, restart } = usePlaylist();
  const input = useRef<HTMLInputElement>(null);
  const results = useRef<HTMLElement>(null);
  const downloads = useRef<HTMLHeadingElement>(null);
  const tracks = viewOf(state) === "ready" ? (state.playlist?.tracks ?? NO_TRACKS) : NO_TRACKS;

  const buildFromForm = () => {
    if (addAndBuild()) bringIntoView(results.current);
    else input.current?.focus();
  };
  const buildFromResults = () => {
    if (!rebuild()) input.current?.focus();
  };

  return (
    <>
      <header className="site-header">
        <div className="wrap">
          <p>Common Ground</p>
          <a
            href="#downloads-heading"
            onClick={(event) => {
              event.preventDefault();
              scrollTo(downloads.current);
              downloads.current?.focus({ preventScroll: true });
            }}
          >
            Download the app
          </a>
        </div>
      </header>
      <main>
        <div className="sky">
          <div className="wrap">
            <Sentence picks={state.picks} onRemove={remove} fallbackFocus={input} />
            <ArtistForm
              draft={state.draft}
              notice={state.notice}
              isBuilding={isBuildingPicks(state)}
              inputRef={input}
              onType={type}
              onAdd={add}
              onBuild={buildFromForm}
            />
          </div>
        </div>
        <Slope
          artists={roadArtists(state)}
          tracks={tracks}
          isBuilding={viewOf(state) === "loading"}
        >
          <Results
            state={state}
            sectionRef={results}
            onBuild={buildFromResults}
            onRestart={restart}
          />
        </Slope>
        <div className="night">
          <div className="wrap">
            <Downloads headingRef={downloads} />
            <HowItWorks />
          </div>
        </div>
      </main>
      <div className="night">
        <div className="wrap">
          <Credits />
        </div>
      </div>
      <p className="visually-hidden" role="status" data-testid="announcement">
        {announcementOf(state)}
      </p>
    </>
  );
}

/** On a phone the playlist starts below the screen, so a build from the form scrolls to it. */
function bringIntoView(element: HTMLElement | null) {
  if (element && element.getBoundingClientRect().top > window.innerHeight * 0.55) scrollTo(element);
}

function scrollTo(element: HTMLElement | null) {
  element?.scrollIntoView({ behavior: prefersStillness() ? "auto" : "smooth" });
}
