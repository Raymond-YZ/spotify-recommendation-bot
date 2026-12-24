"""Remembers similar artists in a database, so that a restart doesn't ask for them again."""

import json
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from common_ground.listenbrainz import Matches

type Query = Callable[..., Sequence[Mapping[str, Any]]]
"""Runs one SQL statement with its values, and returns the rows."""

_DAY_S = 24 * 60 * 60
_KEEP_S = 30 * _DAY_S
_KEEP_NOTHING_S = _DAY_S
"""An artist without similar ones may just have been added, so ask again sooner."""


class StoredAnswers:
    """Answers by Spotify artist id. Takes the place of the dict in `History.known`."""

    def __init__(self, query: Query) -> None:
        self._query = query
        query(
            "CREATE TABLE IF NOT EXISTS similar_artists"
            " (artist_id TEXT PRIMARY KEY, matches TEXT NOT NULL, expires REAL NOT NULL)"
        )
        query("CREATE INDEX IF NOT EXISTS by_expiry ON similar_artists (expires)")

    def get(self, artist_id: str, /) -> Matches | None:
        rows = self._query(
            "SELECT matches FROM similar_artists WHERE artist_id = ? AND expires > ?",
            artist_id,
            time.time(),
        )
        return [(name, score) for name, score in json.loads(rows[0]["matches"])] if rows else None

    def __setitem__(self, artist_id: str, matches: Matches, /) -> None:
        now = time.time()
        self._query("DELETE FROM similar_artists WHERE expires <= ?", now)
        self._query(
            "INSERT OR REPLACE INTO similar_artists VALUES (?, ?, ?)",
            artist_id,
            json.dumps(matches, ensure_ascii=False),
            now + (_KEEP_S if matches else _KEEP_NOTHING_S),
        )
