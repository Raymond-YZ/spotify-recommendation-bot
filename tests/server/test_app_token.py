import asyncio

import httpx
import pytest

from common_ground.models import ServiceError
from common_ground.web import app_token
from common_ground.web.app_token import AppToken
from server.services import KEYS, Services


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(app_token.time, "monotonic", lambda: now[0])
    return now


async def test_keeps_a_token_until_shortly_before_it_runs_out(clock: list[float]) -> None:
    http, token = httpx.AsyncClient(transport=Services()), AppToken(KEYS)

    assert await token.get(http) == "token 1"
    clock[0] += 3600 - 61
    assert await token.get(http) == "token 1"
    clock[0] += 1
    assert await token.get(http) == "token 2"


async def test_many_askers_get_one_token() -> None:
    services, token = Services(), AppToken(KEYS)
    http = httpx.AsyncClient(transport=services)

    assert set(await asyncio.gather(*(token.get(http) for _ in range(9)))) == {"token 1"}
    assert services.tokens == 1


async def test_a_late_refusal_of_an_old_token_keeps_the_new_one() -> None:
    services, token = Services(), AppToken(KEYS)
    http = httpx.AsyncClient(transport=services)
    old = await token.get(http)
    token.forget(old)
    assert await token.get(http) == "token 2"

    token.forget(old)
    assert await token.get(http) == "token 2"


async def test_an_asker_who_leaves_does_not_stop_the_others() -> None:
    first = True

    async def slow_at_first(request: httpx.Request) -> httpx.Response:
        nonlocal first
        if first:
            first = False
            await asyncio.sleep(60)
        return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})

    http, token = httpx.AsyncClient(transport=httpx.MockTransport(slow_at_first)), AppToken(KEYS)
    leaving = asyncio.create_task(token.get(http))
    await asyncio.sleep(0)
    staying = asyncio.create_task(token.get(http))
    await asyncio.sleep(0)
    leaving.cancel()

    assert await asyncio.wait_for(staying, 1) == "token"


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(400, json={"error": "invalid_client"}),
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"access_token": "token"}),
        httpx.Response(200, json=[]),
    ],
)
async def test_failures_do_not_show_the_keys(answer: httpx.Response) -> None:
    services = Services()
    services.token_answer = answer
    token = AppToken(KEYS)

    with pytest.raises(ServiceError) as failure:
        await token.get(httpx.AsyncClient(transport=services))
    assert "the-" not in str(failure.value)
    assert "the-secret" not in repr(KEYS)

    services.token_answer = None
    assert await token.get(httpx.AsyncClient(transport=services)) == "token 1"


async def test_a_network_failure_is_a_service_error() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    with pytest.raises(ServiceError):
        await AppToken(KEYS).get(httpx.AsyncClient(transport=httpx.MockTransport(fail)))
