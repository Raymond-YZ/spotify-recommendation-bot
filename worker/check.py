"""Checks a Worker that runs without Spotify keys: python check.py <address>"""

import http.client
import json
import sys
from urllib.parse import urlsplit

ADDRESS = urlsplit(sys.argv[1]).netloc
ASK = json.dumps({"artists": ["Etta Corvane"]}).encode()


def send(method: str, path: str, body: bytes | None = None) -> tuple[int, str]:
    connection = http.client.HTTPConnection(ADDRESS, timeout=60)
    connection.request(method, path, body, {"Content-Type": "application/json"})
    response = connection.getresponse()
    return response.status, response.read().decode()


def headers_of(path: str) -> http.client.HTTPMessage:
    connection = http.client.HTTPConnection(ADDRESS, timeout=60)
    connection.request("GET", path)
    return connection.getresponse().headers


def expect_refusal(status: int, code: str, method: str, path: str, body: bytes | None) -> None:
    answer = send(method, path, body)
    assert answer[0] == status, answer
    assert json.loads(answer[1])["error"]["code"] == code, answer


status, page = send("GET", "/")
assert status == 200, status
assert '<div id="root">' in page, page
headers = headers_of("/")
assert "default-src 'none'" in (headers["Content-Security-Policy"] or ""), headers
assert headers["X-Content-Type-Options"] == "nosniff", headers

for missing in ("/nope", "/assets/nope.js"):
    status, page = send("GET", missing)
    assert status == 404, (missing, status)
    assert "This page doesn't exist" in page, (missing, page)
    kept = headers_of(missing)["Cache-Control"] or ""
    assert "max-age=0" in kept, (missing, kept)

expect_refusal(422, "invalid_request", "POST", "/api/playlist", b" " * 20_000)
expect_refusal(404, "invalid_request", "GET", "/api/nope", None)
expect_refusal(405, "invalid_request", "GET", "/api/playlist", None)
expect_refusal(422, "invalid_request", "POST", "/api/playlist", b"{}")
expect_refusal(503, "unavailable", "POST", "/api/playlist", ASK)
# Two minutes' worth, as the limit may start anew halfway.
statuses = [send("POST", "/api/playlist", ASK)[0] for _ in range(20)]
assert set(statuses) == {503, 429}, statuses
print("The page is served, and /api refuses what it should.")
