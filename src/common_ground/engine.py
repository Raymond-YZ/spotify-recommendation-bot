"""Decides which artists and tracks go in a playlist. Pure functions: callers fetch the data."""

import random
import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from common_ground.models import Pick, Track

PLAYLIST_SIZE = 12
PER_GROUP = PLAYLIST_SIZE // 2
"""Half the playlist is by typed artists, half by similar ones."""

_PUNCTUATION = str.maketrans(
    {
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{HYPHEN}": "-",
        "\N{EN DASH}": "-",
    }
)
_LATIN_ACCENTS = re.compile("[\u0300-\u036f]")
"""Only these marks are dropped: in Japanese, for one, a combining mark makes another letter."""

_EDITION = (
    r"(?:\d{4} )?(?:digital )?remaster(?:ed)?(?: version)?(?: \d{4})?"
    r"|(?:single|album|mono|stereo) (?:version|mix)|mono|stereo|radio edit"
)
_EDITION_SUFFIX = re.compile(
    rf"(?: - (?:{_EDITION})| ?[(\[](?:{_EDITION}|(?:feat|ft)\.? [^)\]]*)[)\]])+$"
)
"""Live takes and remixes are left out on purpose: they are other recordings."""


@dataclass(frozen=True, slots=True)
class SimilarArtist:
    name: str
    near: tuple[str, ...]
    """The typed artists that this artist is similar to."""
    score: float


def plain_punctuation(text: str) -> str:
    """People and search boxes use the keyboard's own quotes and hyphens."""
    return text.translate(_PUNCTUATION)


def normalise(text: str) -> str:
    """Services and people spell one name differently, so compare names in this form."""
    plain = plain_punctuation(_LATIN_ACCENTS.sub("", unicodedata.normalize("NFKD", text)))
    return " ".join(plain.casefold().split())


def recording_key(track: Track) -> tuple[str, str]:
    """Equal for the editions under which Spotify lists one recording."""
    return _EDITION_SUFFIX.sub("", normalise(track.title)), normalise(track.artist)


def rank_similar(similar: Mapping[str, Iterable[tuple[str, float]]]) -> list[SimilarArtist]:
    """Rank the artists near the typed ones, those near the most typed artists first.

    `similar` maps each typed artist to (name, score) pairs.
    """
    typed = {normalise(name) for name in similar}
    names: dict[str, str] = {}
    scores: dict[str, dict[str, float]] = {}
    for typed_name, matches in similar.items():
        for name, score in matches:
            key = normalise(name)
            if key not in typed:
                names.setdefault(key, name)
                scores.setdefault(key, {}).setdefault(typed_name, score)

    ranked = sorted(scores, key=lambda key: (-len(scores[key]), -sum(scores[key].values()), key))
    return [
        SimilarArtist(names[key], tuple(scores[key]), sum(scores[key].values())) for key in ranked
    ]


def select_neighbours(ranked: Iterable[SimilarArtist], count: int) -> list[SimilarArtist]:
    """Take the best-ranked artists, but first the best one for each typed artist.

    Rank alone could leave out a typed artist whose neighbours all score low.
    """
    needed: list[SimilarArtist] = []
    others: list[SimilarArtist] = []
    covered: set[str] = set()
    for artist in ranked:
        (others if covered.issuperset(artist.near) else needed).append(artist)
        covered.update(artist.near)
    return [*needed, *others][:count]


def choose_picks(
    typed: Sequence[Pick],
    similar: Sequence[Pick],
    *,
    rng: random.Random,
    just_shown: Collection[str] = (),
) -> tuple[Pick, ...]:
    """Choose half the playlist from each group, spread evenly over the artists in it.

    One group fills in for the other only when that runs out of tracks.

    `just_shown` holds the ids of tracks to avoid while their group has others.
    """
    offered = [*typed, *similar]
    stale = {recording_key(pick.track) for pick in offered if pick.track.id in just_shown}
    remaining = list(_distinct(offered))
    rng.shuffle(remaining)

    chosen: list[Pick] = []
    by_artist: Counter[str] = Counter()
    by_group: Counter[bool] = Counter()

    def drawbacks(pick: Pick) -> tuple[bool, bool, int]:
        """What counts against a pick, worst first."""
        return (
            by_group[_is_typed(pick)] >= PER_GROUP,
            recording_key(pick.track) in stale,
            by_artist[pick.track.artist],
        )

    while remaining and len(chosen) < PLAYLIST_SIZE:
        best = min(remaining, key=drawbacks)
        remaining.remove(best)
        chosen.append(best)
        by_artist[best.track.artist] += 1
        by_group[_is_typed(best)] += 1

    return _alternate(chosen)


def _is_typed(pick: Pick) -> bool:
    return not pick.near


def _distinct(picks: Iterable[Pick]) -> Iterator[Pick]:
    """Drop repeats: a duet is found under both artists, a remaster beside its original."""
    seen: set[str | tuple[str, str]] = set()
    for pick in picks:
        keys: set[str | tuple[str, str]] = {pick.track.id, recording_key(pick.track)}
        if seen.isdisjoint(keys):
            yield pick
        seen |= keys


def _alternate(picks: Iterable[Pick]) -> tuple[Pick, ...]:
    """Spread both groups evenly over the playlist, also when one is larger."""
    groups: dict[bool, list[Pick]] = {True: [], False: []}
    for pick in picks:
        groups[_is_typed(pick)].append(pick)
    placed = [
        ((index + 0.5) / len(group), pick)
        for group in groups.values()
        for index, pick in enumerate(group)
    ]
    return tuple(pick for _, pick in sorted(placed, key=lambda place: place[0]))
