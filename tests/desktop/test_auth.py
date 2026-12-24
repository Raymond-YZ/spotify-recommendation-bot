"""Sign-in runs for real, against a fake browser and a fake token service."""

import asyncio
import json
import stat
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import pytest
import requests

from common_ground.desktop import auth
from common_ground.desktop.auth import SignIn
from common_ground.models import CommonGroundError, NotAllowedError, ServiceError

Json = dict[str, Any]


def token(name: str = "new", **changes: Any) -> Json:
    return {
        "access_token": name,
        "refresh_token": "refresh",
        "expires_in": 3600,
        "scope": auth.SCOPE,
    } | changes


class FakeTokenService(requests.Session):
    """Answers each token request with the next reply, and remembers what it was sent."""

    def __init__(self, *replies: tuple[int, Json] | Exception) -> None:
        super().__init__()
        self.replies = list(replies)
        self.sent: list[Json] = []

    def post(self, url: Any, data: Any = None, json: Any = None, **options: Any) -> Any:
        assert options["timeout"], "A request without a timeout could wait for ever"
        self.sent.append(dict(data))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        response = requests.Response()
        response.status_code = reply[0]
        response._content = _dump(reply[1])
        return response


def _dump(value: Json) -> bytes:
    return json.dumps(value).encode()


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


@pytest.fixture
def token_file(tmp_path: Path) -> Path:
    return tmp_path / "config" / "token.json"


@pytest.fixture
def sign_in(token_file: Path, unused_tcp_port: int) -> Callable[..., SignIn]:
    def make(service: FakeTokenService, browser: FakeBrowser, **options: Any) -> SignIn:
        return SignIn(
            "client",
            token_file=token_file,
            open_browser=browser.open,
            http=service,
            redirect_uri=f"http://127.0.0.1:{unused_tcp_port}/callback",
            **options,
        )

    return make


def cache(token_file: Path, *, expires_in: int, **changes: Any) -> None:
    token_file.parent.mkdir()
    saved = token("cached", expires_at=int(time.time()) + expires_in, **changes)
    token_file.write_text(json.dumps(saved))


async def test_first_sign_in_uses_the_browser_and_keeps_the_token(
    sign_in: Callable[..., SignIn], token_file: Path
) -> None:
    service, browser, waiting = FakeTokenService((200, token())), FakeBrowser(), list[bool]()
    signed_in = sign_in(service, browser, on_waiting=waiting.append)

    assert await signed_in.get_token() == "new"
    assert await signed_in.get_token() == "new"

    [asked] = browser.opened
    assert asked["scope"] == "playlist-modify-private"
    assert asked["code_challenge_method"] == "S256"
    [sent] = service.sent
    assert sent["code"] == "the-code"
    assert "client_secret" not in sent
    assert waiting == [True, False]
    assert json.loads(token_file.read_text())["access_token"] == "new"
    if sys.platform != "win32":
        assert stat.S_IMODE(token_file.stat().st_mode) == 0o600


async def test_browser_is_told_to_go_back_to_the_app(sign_in: Callable[..., SignIn]) -> None:
    browser = FakeBrowser()

    await sign_in(FakeTokenService((200, token())), browser).get_token()
    while not browser.pages:
        await asyncio.sleep(0.01)

    assert "Go back to Common Ground" in browser.pages[0]


async def test_requests_at_the_same_time_share_one_sign_in(
    sign_in: Callable[..., SignIn],
) -> None:
    browser = FakeBrowser()
    signed_in = sign_in(FakeTokenService((200, token())), browser)

    tokens = await asyncio.gather(*(signed_in.get_token() for _ in range(4)))

    assert tokens == ["new"] * 4
    assert len(browser.opened) == 1


async def test_expired_token_is_refreshed_without_the_browser(
    sign_in: Callable[..., SignIn], token_file: Path
) -> None:
    cache(token_file, expires_in=-10)
    service, browser = FakeTokenService((200, token("refreshed"))), FakeBrowser()

    assert await sign_in(service, browser).get_token() == "refreshed"
    assert service.sent[0]["grant_type"] == "refresh_token"
    assert not browser.opened


async def test_refused_refresh_signs_in_again(
    sign_in: Callable[..., SignIn], token_file: Path
) -> None:
    cache(token_file, expires_in=-10)
    service = FakeTokenService((400, {"error": "invalid_grant"}), (200, token()))
    browser = FakeBrowser()

    assert await sign_in(service, browser).get_token() == "new"
    assert len(browser.opened) == 1


@pytest.mark.parametrize("failure", [requests.ConnectionError(), (503, {"error": "server_error"})])
async def test_refresh_that_fails_for_another_reason_keeps_the_sign_in(
    sign_in: Callable[..., SignIn], token_file: Path, failure: Any
) -> None:
    cache(token_file, expires_in=-10)
    browser = FakeBrowser()

    with pytest.raises(ServiceError, match="Couldn't reach Spotify"):
        await sign_in(FakeTokenService(failure), browser).get_token()

    assert token_file.exists()
    assert not browser.opened


@pytest.mark.parametrize("content", ["{", "[]", "{}", '{"scope": "playlist-modify-private"}'])
async def test_damaged_token_file_signs_in_again(
    sign_in: Callable[..., SignIn], token_file: Path, content: str
) -> None:
    token_file.parent.mkdir()
    token_file.write_text(content)

    assert await sign_in(FakeTokenService((200, token())), FakeBrowser()).get_token() == "new"


async def test_saying_no_on_spotifys_page_is_explained(sign_in: Callable[..., SignIn]) -> None:
    browser = FakeBrowser(lambda asked: {"error": "access_denied", "state": asked["state"]})

    with pytest.raises(NotAllowedError, match="didn't give Common Ground access"):
        await sign_in(FakeTokenService(), browser).get_token()


async def test_redirect_with_a_wrong_state_is_ignored(sign_in: Callable[..., SignIn]) -> None:
    browser = FakeBrowser(lambda asked: {"code": "forged", "state": "forged"})
    waiting: list[bool] = []

    with pytest.raises(CommonGroundError, match="took too long"):
        await sign_in(
            FakeTokenService(), browser, on_waiting=waiting.append, timeout=0.3
        ).get_token()

    assert waiting == [True, False]


async def test_no_browser_is_explained(
    sign_in: Callable[..., SignIn], monkeypatch: pytest.MonkeyPatch
) -> None:
    browser = FakeBrowser()
    monkeypatch.setattr(browser, "open", lambda url: False)

    with pytest.raises(CommonGroundError, match="Couldn't open your browser"):
        await sign_in(FakeTokenService(), browser).get_token()


async def test_busy_port_is_explained(sign_in: Callable[..., SignIn], unused_tcp_port: int) -> None:
    async def ignore(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None: ...

    async with await asyncio.start_server(ignore, "127.0.0.1", unused_tcp_port):
        with pytest.raises(CommonGroundError, match=f"port {unused_tcp_port}"):
            await sign_in(FakeTokenService(), FakeBrowser()).get_token()


async def test_cancelled_sign_in_frees_the_port(sign_in: Callable[..., SignIn]) -> None:
    opened = asyncio.Event()
    loop = asyncio.get_running_loop()
    quiet_browser = FakeBrowser()
    quiet_browser.open = lambda url: not loop.call_soon_threadsafe(opened.set)  # type: ignore

    first: Coroutine[Any, Any, str] = sign_in(FakeTokenService(), quiet_browser).get_token()
    job = asyncio.create_task(first)
    await opened.wait()
    job.cancel()
    await asyncio.gather(job, return_exceptions=True)

    assert await sign_in(FakeTokenService((200, token())), FakeBrowser()).get_token() == "new"


def test_sign_out_forgets_the_token(token_file: Path) -> None:
    cache(token_file, expires_in=3600)
    assert auth.is_signed_in(token_file)

    auth.sign_out(token_file)
    auth.sign_out(token_file)

    assert not auth.is_signed_in(token_file)
