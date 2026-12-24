# Common Ground

Type a few artists and get a playlist from the music they share: half by the artists you typed, half by similar artists you didn't.

A Python desktop app for Windows and macOS. It finds similar artists through [ListenBrainz](https://listenbrainz.org), an open database of what people listen to, ranks them by how many of yours they are close to, and saves the playlist to your Spotify account.

## Install

Download the app for your computer from [Releases](https://github.com/Raymond-YZ/spotify-recommendation-bot/releases). The macOS app needs an Apple silicon Mac.

The app isn't signed, so your computer will warn you the first time you open it:

- **Windows:** choose **More info**, then **Run anyway**.
- **macOS:** try to open it once, then go to **System Settings > Privacy & Security** and choose **Open Anyway**.

## Set up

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

Everything outside `desktop/` depends only on `httpx`, so the same engine can run on a server.

## Develop

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras
uv run python main.py
uv run pytest
uv run ruff check .
uv run mypy --strict src
```

The tests use made-up replies, so they need no internet connection and no Client ID. To build the app on Windows or macOS, run `uv run pyinstaller common-ground.spec`.

To release, set the version with `uv version 2.0.1`, commit `pyproject.toml` and `uv.lock`, and push a matching tag, such as `v2.0.1`. GitHub Actions runs the tests, builds both apps and publishes them.

Common Ground isn't made or endorsed by Spotify, MusicBrainz or ListenBrainz.
