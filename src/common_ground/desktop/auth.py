"""Signs in to Spotify with PKCE, which needs no client secret."""

import asyncio
import json
import secrets
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests
from spotipy.cache_handler import CacheHandler
from spotipy.exceptions import SpotifyOauthError
from spotipy.oauth2 import SpotifyPKCE

from common_ground.desktop.loopback import RedirectServer
from common_ground.desktop.settings import config_dir, write_private
from common_ground.models import CommonGroundError, NotAllowedError, ServiceError

REDIRECT_URI = "http://127.0.0.1:8888/callback"
SCOPE = "playlist-modify-private"
BROWSER_TIMEOUT_S = 300
REQUEST_TIMEOUT_S = 10
REFUSED = {"invalid_grant", "invalid_client"}
"""Errors that mean the sign-in itself is no longer good. Refresh tokens last six months."""


def default_token_file() -> Path:
    return config_dir() / "token.json"


def is_signed_in(token_file: Path | None = None) -> bool:
    return (token_file or default_token_file()).exists()


def sign_out(token_file: Path | None = None) -> None:
    (token_file or default_token_file()).unlink(missing_ok=True)


class TokenFile(CacheHandler):  # type: ignore[misc]  # spotipy has no types
    """spotipy's own file cache is readable by others for a moment. This one never is."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._was_read = False

    def get_cached_token(self) -> dict[str, Any] | None:
        try:
            token = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        needed = {"access_token", "refresh_token", "expires_at", "scope"}
        if not isinstance(token, dict) or not needed <= token.keys():
            return None
        self._was_read = True
        return token

    def save_token_to_cache(self, token_info: dict[str, Any]) -> None:
        if self._was_read and not self._path.exists():
            return  # The person signed out while the token was being refreshed.
        write_private(self._path, json.dumps(token_info))


class SignIn:
    """Gives out access tokens, and opens the browser when there is no other way to get one."""

    def __init__(
        self,
        client_id: str,
        *,
        on_waiting: Callable[[bool], None] = lambda waiting: None,
        token_file: Path | None = None,
        open_browser: Callable[[str], bool] = webbrowser.open,
        http: requests.Session | None = None,
        redirect_uri: str = REDIRECT_URI,
        timeout: float = BROWSER_TIMEOUT_S,
    ) -> None:
        self._client_id = client_id
        self._on_waiting = on_waiting
        self._token_file = token_file or default_token_file()
        self._open_browser = open_browser
        self._http = http
        self._redirect_uri = redirect_uri
        self._timeout = timeout
        self._lock = asyncio.Lock()

    async def get_token(self) -> str:
        """The current access token. Callers at the same time share one sign-in."""
        async with self._lock:
            return await self._saved_token() or await self._token_from_browser()

    def forget(self) -> None:
        """Drop a token that Spotify refused, so that the next request signs in again."""
        sign_out(self._token_file)

    async def _saved_token(self) -> str | None:
        spotify = self._spotify()
        try:
            token = await asyncio.to_thread(
                lambda: spotify.validate_token(spotify.cache_handler.get_cached_token())
            )
        except (SpotifyOauthError, requests.RequestException) as error:
            if not _was_refused(error):
                raise _unreachable() from error
            self.forget()
            return None
        return token["access_token"] if token else None

    async def _token_from_browser(self) -> str:
        state = secrets.token_urlsafe(16)
        spotify = self._spotify()
        code = await self._ask_in_browser(spotify.get_authorize_url(state), state)
        try:
            token: str = await asyncio.to_thread(spotify.get_access_token, code, check_cache=False)
        except (SpotifyOauthError, requests.RequestException) as error:
            if not _was_refused(error):
                raise _unreachable() from error
            raise NotAllowedError(
                "Spotify refused the sign-in. Check the Client ID in Settings, then try again."
            ) from error
        return token

    async def _ask_in_browser(self, url: str, state: str) -> str:
        """Open Spotify's sign-in page and wait for the code it sends back."""
        try:
            async with RedirectServer(self._redirect_uri, state) as server:
                if not await asyncio.to_thread(self._open_browser, url):
                    raise CommonGroundError(
                        "Couldn't open your browser to sign in. Set a default browser, "
                        "then try again."
                    )
                self._on_waiting(True)
                try:
                    async with asyncio.timeout(self._timeout):
                        answer = await server.answer()
                finally:
                    self._on_waiting(False)
        except TimeoutError as error:
            raise CommonGroundError("Signing in took too long. Try again.") from error
        except OSError as error:
            port = self._redirect_uri.rsplit(":", 1)[1].split("/")[0]
            raise CommonGroundError(
                f"Another program is using port {port}, which sign-in needs. "
                "Close it, then try again."
            ) from error
        if "code" not in answer:
            raise NotAllowedError(
                "You didn't give Common Ground access to Spotify. Try again to sign in."
            )
        return answer["code"]

    def _spotify(self) -> SpotifyPKCE:
        """A new one for each sign-in, because spotipy would reuse the one-time PKCE secret."""
        return SpotifyPKCE(
            client_id=self._client_id,
            redirect_uri=self._redirect_uri,
            scope=SCOPE,
            requests_timeout=REQUEST_TIMEOUT_S,
            requests_session=self._http or True,
            cache_handler=TokenFile(self._token_file),
        )


def _was_refused(error: Exception) -> bool:
    return isinstance(error, SpotifyOauthError) and error.error in REFUSED


def _unreachable() -> ServiceError:
    return ServiceError(
        "Couldn't reach Spotify to sign in. Check your internet connection, then try again."
    )
