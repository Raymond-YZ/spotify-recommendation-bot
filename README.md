# Common Ground

Type a few artists and get a playlist from the music they share: half by the artists you typed, half by similar artists you didn't.

A web page that needs no sign-in, and a desktop app for Windows and macOS that saves the playlist to your Spotify account. One Python engine drives both. It finds similar artists through [ListenBrainz](https://listenbrainz.org), an open database of what people listen to, and ranks them by how many of yours they are close to.

## Install the desktop app

Download the app for your computer from [Releases](https://github.com/Raymond-YZ/spotify-recommendation-bot/releases). The macOS app needs an Apple silicon Mac.

The app isn't signed, so your computer will warn you the first time you open it:

- **Windows:** choose **More info**, then **Run anyway**.
- **macOS:** try to open it once, then go to **System Settings > Privacy & Security** and choose **Open Anyway**.

## Set up the desktop app

The app asks for a free Spotify Client ID the first time it runs. It stays on your computer.

Create an app in the [Spotify dashboard](https://developer.spotify.com/dashboard) with the redirect URI `http://127.0.0.1:8888/callback`, choose **Web API**, and copy its Client ID. Spotify requires Premium for this. You don't need the Client Secret.

Finding similar artists needs no key. The app looks your artists up in [MusicBrainz](https://musicbrainz.org), then asks its sister project ListenBrainz who is played alongside them. ListenBrainz allows one request a second, so a playlist from five artists takes a few seconds longer than one from a single artist.

## How it works

| Part | Job |
| --- | --- |
| [`engine.py`](src/common_ground/engine.py) | Ranks similar artists and chooses the 12 tracks. Pure functions with no network calls. |
| [`playlist.py`](src/common_ground/playlist.py) | Looks up the artists and tracks at the same time, then hands them to the engine. |
| [`spotify.py`](src/common_ground/spotify.py), [`listenbrainz.py`](src/common_ground/listenbrainz.py) | Talk to Spotify, MusicBrainz and ListenBrainz, and turn their failures into messages a person can act on. |
| [`desktop/`](src/common_ground/desktop) | The tkinter window. Sign-in uses PKCE, so the app contains no secret, and requests run in the background so the window never freezes. |
| [`web/`](web) | The page, in React and TypeScript. |
| [`src/common_ground/web/`](src/common_ground/web) | The page's API, in FastAPI. It signs in to Spotify with the app's own keys, remembers similar artists for 30 days (or one day when it found none), and tells visitors what went wrong without details that only help the owner. |
| [`worker/`](worker) | Runs the API on Cloudflare Workers, and serves the page beside it. |

The engine depends only on `httpx`, so it runs the same in both places.

On Cloudflare's free plan, a Worker may compute for 10 ms, which is too short to build a playlist in Python. So the Worker only limits how often each visitor may ask, and passes the request to a single Durable Object, which may take 30 seconds. As there is just one, all visitors share its memory and take turns at ListenBrainz's one request a second.

## Develop

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras
uv run python main.py
uv run pytest
uv run ruff check .
uv run mypy --strict src
```

For the page, which also needs [Node.js](https://nodejs.org) 24:

```bash
npm ci --prefix web
npm run build --prefix web
uv run python tests/server/page_server.py
```

This serves the built page and the real API at `http://localhost:8787`, with invented music services. While it runs, `npm run dev --prefix web` shows changes to the page at once. In `web/`, `npm test` runs the unit tests. The browser tests need `npx playwright install chromium` once. Then `npm run e2e` tests the page with prepared answers, and `npm run e2e:server` tests it with the real API and invented music services.

To run the real Worker on your computer:

```bash
npm ci --prefix worker
npm run dev --prefix worker
```

Without Spotify keys it answers that playlists aren't available. To add keys, put `SPOTIFY_CLIENT_ID=...` and `SPOTIFY_CLIENT_SECRET=...` in `worker/.dev.vars`, which Git ignores. After a change in `src/`, run `npm run sync --prefix worker`. Wrangler's local server doesn't pass on that a visitor left, so abandoned builds only stop once deployed.

The tests use made-up replies, so they need no internet connection and no Client ID. To build the app on Windows or macOS, run `uv run pyinstaller common-ground.spec`.

To release, set the version with `uv version 2.0.1`, commit `pyproject.toml` and `uv.lock`, and push a matching tag, such as `v2.0.1`. GitHub Actions runs the tests, builds both apps and publishes them.

## Deploy the page

Publish a release first, as the page's download buttons link to the latest one.

1. In the Cloudflare dashboard, go to **Workers & Pages**, create an application, and import this repository. Name the Worker `common-ground`, as in [`wrangler.jsonc`](worker/wrangler.jsonc).
2. Set the build up like this:

   | Setting | Value |
   | --- | --- |
   | Root directory | `worker` |
   | Build command | `npm ci && npm ci --prefix ../web && npm run build --prefix ../web` |
   | Deploy command | `npm run deploy` |

   Then turn off **Enable Preview Builds** under **Settings > Build > Branch control**, as previews would need a command and keys of their own.
3. After the first deploy, open the Worker's **Settings > Variables and Secrets** and add two secrets: `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`, from an app in the [Spotify dashboard](https://developer.spotify.com/dashboard). Until then, the page says that playlists aren't available.
4. Build a few playlists at once. The free plan's limits don't apply on your own computer, so if any fail, check the Worker's **Metrics** for CPU time and its **Logs** for "Couldn't reach", which is also how too many outside requests show up.

Every push to `main` then deploys the page.

Common Ground isn't made or endorsed by Spotify, MusicBrainz or ListenBrainz.
