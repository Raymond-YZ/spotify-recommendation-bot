"""Serves the built page with the real API, but invented music services. Needs no keys.

    npm --prefix web run build
    uv run python tests/server/page_server.py

Every artist exists, except for "Nobody". "Too Busy" and "Out Of Order" make Spotify fail.
"""

import sys
from pathlib import Path

import uvicorn
from fastapi import Response
from fastapi.staticfiles import StaticFiles
from services import KEYS, Services

from common_ground.web.app import create_app

PAGE = Path(__file__).parents[2] / "web" / "dist"

app = create_app(Services(), KEYS)


@app.get("/covers/{number}.svg")
async def cover(number: int) -> Response:
    drawing = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300">'
        f'<rect width="300" height="300" fill="hsl({number * 36} 45% 45%)"/>'
        '<circle cx="150" cy="150" r="70" fill="#fff"/></svg>'
    )
    return Response(drawing, media_type="image/svg+xml")


app.mount("/", StaticFiles(directory=PAGE, html=True))

if __name__ == "__main__":
    uvicorn.run(app, port=int(sys.argv[1]) if len(sys.argv) > 1 else 8787)
