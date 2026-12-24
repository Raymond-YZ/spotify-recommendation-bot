"""What the page is told when something goes wrong, in the shape that it expects."""

from typing import Literal

type Code = Literal["artist_not_found", "invalid_request", "too_many_requests", "unavailable"]

UNAVAILABLE = "Playlists aren't available right now. Wait a few minutes and try again."
SERVICES_BUSY = "The music services are busy right now. Wait a minute and try again."
ASKED_TOO_OFTEN = "You've asked for a lot of playlists. Wait a minute and try again."
UNREADABLE = "The page sent something the server can't read. Reload the page and try again."


def problem(code: Code, message: str, **details: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": code, "message": message, **details}}
