"""What the window shows, without the window. The widgets only draw a State."""

import csv
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import Self

from common_ground.models import CommonGroundError, Playlist
from common_ground.playlist import MAX_ARTISTS


class Job(Enum):
    BUILD = auto()
    SHUFFLE = auto()
    SAVE = auto()


IN_BROWSER = "Sign in to Spotify in your browser, then come back here."
RUNNING = {
    Job.BUILD: "Building your playlist…",
    Job.SHUFFLE: "Finding other tracks…",
    Job.SAVE: "Saving to Spotify…",
}
NAMES_HINT = (
    f'Up to {MAX_ARTISTS}. Put quotes around a name with a comma, like "Tyler, The Creator".'
)
INTRO = (
    "You get 12 tracks: half by your artists, half by artists near them. "
    "Nothing is saved to Spotify until you say so."
)
SAVE_HINT = "Keep this playlist in your Spotify account."
SAVED = "Saved as a private playlist."


@dataclass(frozen=True, slots=True)
class State:
    playlist: Playlist | None = None
    saved_url: str | None = None
    job: Job | None = None
    """What is running. One job at a time."""
    in_browser: bool = False
    failed_job: Job | None = None
    error: str = ""

    @property
    def busy(self) -> bool:
        return self.job is not None

    @property
    def can_cancel(self) -> bool:
        """Not while saving, as that could leave half a playlist, unless it is still signing in."""
        return self.in_browser or self.job in (Job.BUILD, Job.SHUFFLE)

    @property
    def can_save(self) -> bool:
        """False while saving and once saved, so that one list cannot be saved twice."""
        return self.playlist is not None and self.saved_url is None and not self.busy

    def error_of(self, job: Job) -> str:
        return self.error if job is self.failed_job else ""

    def message(self, job: Job) -> str:
        """The line of text next to the button that starts this job."""
        if self.job is job:
            return IN_BROWSER if self.in_browser else RUNNING[job]
        return self.error_of(job) or self._hint(job)

    def start(self, job: Job) -> Self:
        return replace(self._idle(), job=job)

    def browser(self, waiting: bool) -> Self:
        return replace(self, in_browser=waiting and self.busy)

    def built(self, playlist: Playlist) -> Self:
        same_tracks = self.playlist is not None and track_ids(playlist) == track_ids(self.playlist)
        saved_url = self.saved_url if same_tracks else None
        return replace(self._idle(), playlist=playlist, saved_url=saved_url)

    def saved(self, url: str) -> Self:
        return replace(self._idle(), saved_url=url)

    def failed(self, message: str) -> Self:
        return replace(self._idle(), failed_job=self.job, error=message)

    def refused(self, job: Job, message: str) -> Self:
        """The job could not even start."""
        return self.start(job).failed(message)

    def cancelled(self) -> Self:
        return self._idle()

    def _hint(self, job: Job) -> str:
        match job:
            case Job.BUILD:
                return NAMES_HINT
            case Job.SHUFFLE:
                return f"{len(self.playlist.picks)} tracks" if self.playlist else ""
            case Job.SAVE if self.playlist is None:
                return INTRO
            case Job.SAVE:
                return SAVED if self.saved_url else SAVE_HINT

    def _idle(self) -> Self:
        return replace(self, job=None, in_browser=False, failed_job=None, error="")


def track_ids(playlist: Playlist) -> frozenset[str]:
    return frozenset(pick.track.id for pick in playlist.picks)


def parse_artists(typed: str) -> tuple[str, ...]:
    """Split at commas and line breaks. Quotes keep a name like "Tyler, The Creator" whole."""
    one_line = " ".join(",".join(typed.splitlines()).split())
    straight = one_line.replace("“", '"').replace("”", '"')
    [parts] = csv.reader([straight], skipinitialspace=True) if straight else [[]]
    unique: dict[str, str] = {}
    for part in parts:
        if name := part.strip():
            unique.setdefault(name.casefold(), name)
    if not unique:
        raise CommonGroundError("Type at least one artist.")
    if len(unique) > MAX_ARTISTS:
        raise CommonGroundError(f"That's {len(unique)} artists. Use up to {MAX_ARTISTS}.")
    return tuple(unique.values())


def duration_text(milliseconds: int) -> str:
    minutes, seconds = divmod(milliseconds // 1000, 60)
    return f"{minutes}:{seconds:02}"
