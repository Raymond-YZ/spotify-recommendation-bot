import type { RefObject } from "react";
import { type System, visitorSystem } from "../device";

const LATEST = "https://github.com/Raymond-YZ/spotify-recommendation-bot/releases/latest/download";

const APPS: { system: System; label: string; file: string }[] = [
  { system: "windows", label: "Download for Windows", file: "Common-Ground-Windows.zip" },
  { system: "mac", label: "Download for macOS (Apple silicon)", file: "Common-Ground-macOS.zip" },
];

export function Downloads({ headingRef }: { headingRef: RefObject<HTMLHeadingElement | null> }) {
  const visitor = visitorSystem();
  const apps = APPS.toSorted((a, b) => Number(b.system === visitor) - Number(a.system === visitor));

  return (
    <section className="downloads" aria-labelledby="downloads-heading">
      <div>
        <h2 id="downloads-heading" ref={headingRef} tabIndex={-1}>
          Get the app to save playlists to Spotify
        </h2>
        <p>
          The desktop app builds playlists the same way and saves them to your account. It needs
          Spotify Premium and your own Spotify Client ID, which is free to create.{" "}
          <a href="https://github.com/Raymond-YZ/spotify-recommendation-bot#set-up-the-desktop-app">
            How to set it up
          </a>
        </p>
      </div>
      <div className="download-links">
        {apps.map((app) => (
          <a key={app.system} className="button" href={`${LATEST}/${app.file}`}>
            {app.label}
          </a>
        ))}
      </div>
      <div className="first-run">
        <h3>The first time you open it</h3>
        <p>The app isn’t signed, so your computer will warn you.</p>
        <dl>
          {apps.map((app) => (
            <div key={app.system}>
              {app.system === "windows" ? (
                <>
                  <dt>Windows</dt>
                  <dd>Choose More info, then Run anyway.</dd>
                </>
              ) : (
                <>
                  <dt>macOS</dt>
                  <dd>
                    Try to open it once. Then go to System Settings &gt; Privacy &amp; Security and
                    choose Open Anyway.
                  </dd>
                </>
              )}
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
