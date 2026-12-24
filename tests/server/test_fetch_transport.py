"""The Worker's transport, with stand-ins for what only exists inside Cloudflare."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import httpx
import pytest

SOURCE = Path(__file__).parents[2] / "worker" / "src" / "fetch_transport.py"


class JsException(Exception):
    pass


class Fetch:
    """Notes what it was asked, and gives the prepared answer."""

    def __init__(self) -> None:
        self.answer: httpx.Response | Exception = httpx.Response(200)
        self.url = ""
        self.options: dict[str, Any] = {}

    async def __call__(self, url: str, **options: Any) -> SimpleNamespace:
        self.url, self.options = url, options
        if isinstance(self.answer, Exception):
            raise self.answer
        content = self.answer.content

        async def read() -> bytes:
            return content

        return SimpleNamespace(
            status=self.answer.status_code, headers=self.answer.headers, bytes=read
        )


@pytest.fixture
def fetch() -> Fetch:
    return Fetch()


@pytest.fixture
def http(fetch: Fetch, monkeypatch: pytest.MonkeyPatch) -> httpx.AsyncClient:
    stand_ins = {
        "js": {"AbortSignal": SimpleNamespace(timeout=lambda ms: f"after {ms} ms")},
        "pyodide": {},
        "pyodide.ffi": {"JsException": JsException},
        "workers": {"fetch": fetch},
    }
    for name, contents in stand_ins.items():
        module = ModuleType(name)
        vars(module).update(contents)
        monkeypatch.setitem(sys.modules, name, module)
    spec = importlib.util.spec_from_file_location("fetch_transport", SOURCE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return httpx.AsyncClient(transport=module.FetchTransport(), timeout=10)


async def test_passes_a_request_on(fetch: Fetch, http: httpx.AsyncClient) -> None:
    await http.get("https://service/search", params={"q": "Björk"}, headers={"User-Agent": "Us"})

    assert fetch.url == "https://service/search?q=Bj%C3%B6rk"
    assert fetch.options["method"] == "GET"
    assert fetch.options["headers"]["user-agent"] == "Us"
    assert not {"host", "accept-encoding", "connection"} & fetch.options["headers"].keys()
    assert fetch.options["signal"] == "after 10000 ms"
    assert "body" not in fetch.options, "fetch refuses a GET with a body"


async def test_sends_a_form(fetch: Fetch, http: httpx.AsyncClient) -> None:
    await http.post("https://service/token", data={"grant_type": "client_credentials"})

    assert fetch.options["body"] == b"grant_type=client_credentials"
    assert fetch.options["headers"]["content-type"] == "application/x-www-form-urlencoded"
    assert "content-length" not in fetch.options["headers"]


async def test_does_not_unpack_an_answer_twice(fetch: Fetch, http: httpx.AsyncClient) -> None:
    fetch.answer = httpx.Response(429, content=b'{"a": 1}', headers={"Retry-After": "3"})
    fetch.answer.headers["Content-Encoding"] = "gzip"

    response = await http.get("https://service/")

    assert response.status_code == 429
    assert response.headers["Retry-After"] == "3"
    assert response.json() == {"a": 1}


@pytest.mark.parametrize("problem", [JsException("TimeoutError"), OSError("lost")])
async def test_a_failure_is_one_that_the_clients_expect(
    fetch: Fetch, http: httpx.AsyncClient, problem: Exception
) -> None:
    fetch.answer = problem

    with pytest.raises(httpx.HTTPError):
        await http.get("https://service/")
