"""The data that the engine, the desktop app and the web backend share."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Artist:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class Track:
    id: str
    title: str
    artist: str
    url: str
    duration_ms: int
    cover_url: str | None = None

    @property
    def uri(self) -> str:
        return f"spotify:track:{self.id}"


@dataclass(frozen=True, slots=True)
class Pick:
    """A track in the playlist, and which typed artists it is there for."""

    track: Track
    near: tuple[str, ...]
    """The typed artists that this track's artist is similar to. Empty when the artist was typed."""

    @property
    def reason(self) -> str:
        if not self.near:
            return "You picked this artist"
        *others, last = self.near
        return f"Near {', '.join(others)} and {last}" if others else f"Near {last}"


@dataclass(frozen=True, slots=True)
class Playlist:
    artists: tuple[Artist, ...]
    """The typed artists, under the names Spotify gives them."""
    picks: tuple[Pick, ...]


class CommonGroundError(Exception):
    """Something the person using the app can be told about. str() is the message to show."""


class ArtistNotFoundError(CommonGroundError):
    def __init__(self, name: str) -> None:
        super().__init__(f'Couldn\'t find "{name}" on Spotify. Check the spelling and try again.')
        self.name = name


class SignInNeededError(CommonGroundError):
    """Spotify no longer accepts the sign-in."""


class NotAllowedError(CommonGroundError):
    """Spotify accepts the sign-in but refuses this account or request."""


class TooManyRequestsError(CommonGroundError):
    """Spotify or Last.fm asked us to slow down."""


class ServiceError(CommonGroundError):
    """Spotify or Last.fm failed, or could not be reached."""
