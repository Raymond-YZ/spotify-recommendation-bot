import sqlite3
from collections.abc import Iterator
from contextlib import closing
from typing import Any

import pytest

from common_ground.web import stored_answers
from common_ground.web.stored_answers import StoredAnswers

DAY = 24 * 60 * 60


class Database:
    """SQLite, as the object on Cloudflare offers it."""

    def __init__(self) -> None:
        self._connection = sqlite3.connect(":memory:")
        self._connection.row_factory = sqlite3.Row

    def close(self) -> None:
        self._connection.close()

    def __call__(self, statement: str, *values: Any) -> list[dict[str, Any]]:
        return [dict(row) for row in self._connection.execute(statement, values)]


@pytest.fixture
def database() -> Iterator[Database]:
    with closing(Database()) as database:
        yield database


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [1_800_000_000.0]
    monkeypatch.setattr(stored_answers.time, "time", lambda: now[0])
    return now


def test_answers_survive_a_restart(database: Database) -> None:
    StoredAnswers(database)["1"] = [("Múm", 1.0), ("Björk", 0.25)]

    after = StoredAnswers(database)
    assert after.get("1") == [("Múm", 1.0), ("Björk", 0.25)]
    assert after.get("2") is None


def test_answers_expire_and_sooner_when_nothing_was_found(
    database: Database, clock: list[float]
) -> None:
    answers = StoredAnswers(database)
    answers["found"] = [("Múm", 1.0)]
    answers["nothing"] = []
    assert answers.get("nothing") == [], "Known to have no similar artists, so don't ask"

    clock[0] += DAY
    assert answers.get("nothing") is None
    assert answers.get("found")
    clock[0] += 29 * DAY
    assert answers.get("found") is None


def test_a_new_answer_replaces_the_old_and_clears_out_expired_ones(
    database: Database, clock: list[float]
) -> None:
    answers = StoredAnswers(database)
    answers["1"] = []
    answers["2"] = []
    clock[0] += 2 * DAY
    answers["1"] = [("Múm", 1.0)]

    assert answers.get("1") == [("Múm", 1.0)]
    assert [row["artist_id"] for row in database("SELECT * FROM similar_artists")] == ["1"]
