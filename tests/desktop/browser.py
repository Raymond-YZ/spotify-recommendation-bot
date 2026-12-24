"""A stand-in for the browser and the person who answers Spotify's sign-in page."""

import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import parse_qs, urlencode, urlparse


class FakeBrowser:
    """Approves the sign-in page at once, by following its redirect like a browser does."""

    def __init__(self, answer: Callable[[dict[str, str]], dict[str, str]] | None = None) -> None:
        self.answer = answer or (lambda asked: {"code": "the-code", "state": asked["state"]})
        self.opened: list[dict[str, str]] = []
        self.pages: list[str] = []

    def open(self, url: str) -> bool:
        asked = {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}
        self.opened.append(asked)
        threading.Thread(target=self._follow_redirect, args=(asked,)).start()
        return True

    def _follow_redirect(self, asked: dict[str, str]) -> None:
        self._get(f"http://{urlparse(asked['redirect_uri']).netloc}/favicon.ico")
        self.pages.append(self._get(f"{asked['redirect_uri']}?{urlencode(self.answer(asked))}"))

    def _get(self, url: str) -> str:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(url, timeout=3) as page:
                return str(page.read().decode())
        except urllib.error.HTTPError as error:
            return str(error.code)
