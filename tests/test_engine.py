import random
from collections import Counter

import pytest

from common_ground.engine import (
    choose_picks,
    normalise,
    rank_similar,
    recording_key,
    select_neighbours,
)
from common_ground.models import Pick, Track


def track(artist: str, title: str = "Song", track_id: str | None = None) -> Track:
    return Track(
        id=track_id or f"{artist}/{title}",
        title=title,
        artist=artist,
        url="https://open.spotify.com/track/1",
        duration_ms=200_000,
    )


def typed(*artists: str, songs: int = 10) -> list[Pick]:
    return [Pick(track(artist, f"Song {n}"), ()) for artist in artists for n in range(songs)]


def similar(*artists: str, songs: int = 10) -> list[Pick]:
    return [Pick(track(artist, f"Song {n}"), ("A",)) for artist in artists for n in range(songs)]


def choose(
    by_typed: list[Pick], by_similar: list[Pick], just_shown: set[str] | None = None, seed: int = 1
) -> tuple[Pick, ...]:
    return choose_picks(
        by_typed, by_similar, rng=random.Random(seed), just_shown=just_shown or set()
    )


def per_artist(picks: tuple[Pick, ...]) -> Counter[str]:
    return Counter(pick.track.artist for pick in picks)


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Beyoncé", "BEYONCE"),
        ("Beyonce\u0301", "Beyoncé"),
        ("Guns N\N{RIGHT SINGLE QUOTATION MARK} Roses", "Guns N' Roses"),
        ("a\N{HYPHEN}ha", "A-ha"),
        ("  The   xx ", "the xx"),
    ],
)
def test_normalise_ignores_spelling_details(one: str, other: str) -> None:
    assert normalise(one) == normalise(other)


@pytest.mark.parametrize(("one", "other"), [("ハス", "バス"), ("Кино", "Kino"), ("!!!", "???")])
def test_normalise_keeps_different_names_apart(one: str, other: str) -> None:
    assert normalise(one) != normalise(other)


@pytest.mark.parametrize(
    "title",
    [
        "Déjà Vu",
        "deja vu - Remastered 2011",
        "Deja Vu - 2011 Remaster",
        "Deja Vu (Remastered)",
        "Deja Vu [2009 Digital Remaster]",
        "Deja Vu - Remastered 2009 - Mono",
        "Deja Vu - Single Version",
        "Deja Vu (feat. JAY-Z) - Radio Edit",
    ],
)
def test_editions_of_one_recording_match(title: str) -> None:
    assert recording_key(track("Beyoncé", title)) == recording_key(track("BEYONCE", "Deja Vu"))


@pytest.mark.parametrize(
    "title", ["Deja Vu - Live", "Deja Vu - Live / Remastered", "Deja Vu (Remix)", "Deja Vu 2"]
)
def test_other_recordings_do_not_match(title: str) -> None:
    assert recording_key(track("A", title)) != recording_key(track("A", "Deja Vu"))


def test_ranks_by_typed_artists_then_score_then_name() -> None:
    ranked = rank_similar(
        {
            "A": [("Solo", 1.0), ("Zed", 0.5), ("Shared", 0.1), ("Abe", 0.5)],
            "B": [("shared", 0.2)],
        }
    )

    assert [artist.name for artist in ranked] == ["Shared", "Solo", "Abe", "Zed"]
    assert ranked[0].near == ("A", "B")


def test_sums_scores_across_typed_artists() -> None:
    ranked = rank_similar({"A": [("Low", 0.6), ("High", 0.5)], "B": [("Low", 0.1), ("High", 0.5)]})

    assert [artist.name for artist in ranked] == ["High", "Low"]


def test_typed_artists_are_never_candidates() -> None:
    ranked = rank_similar(
        {"Beyoncé": [("Rihanna", 1.0), ("SZA", 0.5)], "Rihanna": [("Beyonce", 1)]}
    )

    assert [artist.name for artist in ranked] == ["SZA"]


def test_a_name_listed_twice_for_one_typed_artist_counts_once() -> None:
    ranked = rank_similar({"A": [("Sigur Rós", 0.4), ("Sigur Ros", 0.4), ("Best", 0.5)]})

    assert [(artist.name, artist.near) for artist in ranked] == [
        ("Best", ("A",)),
        ("Sigur Rós", ("A",)),
    ]


def test_ranks_artists_that_share_nobody() -> None:
    ranked = rank_similar({name: [(f"Near {name}", 1.0)] for name in "ABCDE"})

    assert [artist.near for artist in ranked] == [("A",), ("B",), ("C",), ("D",), ("E",)]


def test_every_typed_artist_has_a_neighbour_when_they_share_nobody() -> None:
    ranked = rank_similar(
        {
            "A": [(f"A{n}", 1.0) for n in range(9)],
            "B": [("B0", 0.3), ("B1", 0.2)],
            "C": [("C0", 0.1)],
            "D": [],
        }
    )

    names = [artist.name for artist in select_neighbours(ranked, 5)]

    assert names == ["A0", "B0", "C0", "A1", "A2"]


def test_a_shared_neighbour_stands_for_all_its_typed_artists() -> None:
    ranked = rank_similar(
        {"A": [("Both", 0.1), ("A0", 1.0), ("A1", 0.9)], "B": [("Both", 0.1), ("B0", 0.2)]}
    )

    assert [artist.name for artist in select_neighbours(ranked, 3)] == ["Both", "A0", "A1"]


@pytest.mark.parametrize("seed", range(20))
def test_alternates_six_typed_and_six_similar(seed: int) -> None:
    picks = choose(typed("A", "B", "C"), similar("X", "Y", "Z", "W"), seed=seed)

    assert [bool(pick.near) for pick in picks] == [False, True] * 6
    assert max(per_artist(picks).values()) == 2


@pytest.mark.parametrize("seed", range(20))
def test_every_typed_artist_gets_a_track(seed: int) -> None:
    picks = choose(typed(*"ABCDE"), similar(*"VWXYZ"), seed=seed)

    assert set("ABCDE") <= set(per_artist(picks))


def test_one_typed_artist_still_gets_half_the_playlist() -> None:
    picks = choose(typed("A"), similar("U", "V", "W"))

    assert per_artist(picks) == {"A": 6, "U": 2, "V": 2, "W": 2}
    assert [bool(pick.near) for pick in picks] == [False, True] * 6


def test_two_typed_artists_share_their_half_evenly() -> None:
    picks = choose(typed("A", "B"), similar(*"UVWXYZ"))

    assert per_artist(picks) == {"A": 3, "B": 3} | dict.fromkeys("UVWXYZ", 1)


def test_an_artist_with_few_tracks_leaves_the_rest_to_others_in_the_group() -> None:
    picks = choose(typed("A") + typed("B", songs=1), similar("X"))

    assert per_artist(picks) == {"A": 5, "B": 1, "X": 6}


def test_fills_from_typed_artists_when_similar_ones_run_out() -> None:
    picks = choose(typed("A", "B"), similar("X", songs=2))

    assert per_artist(picks) == {"A": 5, "B": 5, "X": 2}


def test_fills_from_similar_artists_when_typed_ones_have_no_tracks() -> None:
    picks = choose([], similar(*"UVWXYZ"))

    assert len(picks) == 12


def test_returns_what_there_is_when_tracks_run_out() -> None:
    assert len(choose(typed("A", songs=3), similar("X", songs=1))) == 4
    assert choose([], []) == ()


def test_just_shown_tracks_wait_until_their_group_has_no_others() -> None:
    by_typed = typed("A", songs=8)
    shown = {pick.track.id for pick in by_typed[:3]}
    picks = choose(by_typed, similar("X", songs=8), shown)

    assert sum(pick.track.id in shown for pick in picks) == 1
    assert len(picks) == 12


def test_an_even_split_comes_before_unseen_tracks() -> None:
    by_typed = typed("A", songs=8)
    shown = {pick.track.id for pick in by_typed[:6]}

    picks = choose(by_typed, similar("X", songs=12), shown)

    assert per_artist(picks) == {"A": 6, "X": 6}
    assert {pick.track.id for pick in by_typed[6:]} <= {pick.track.id for pick in picks}


def test_everything_just_shown_still_gives_a_full_playlist() -> None:
    by_typed, by_similar = typed("A", "B", "C"), similar("X", "Y", "Z")
    shown = {pick.track.id for pick in by_typed + by_similar}

    assert len(choose(by_typed, by_similar, shown)) == 12


def test_another_edition_of_a_just_shown_track_is_not_fresh() -> None:
    other_edition = Pick(track("A", "Song 0 - Remastered 2011"), ())
    by_typed = [other_edition, *typed("A", songs=13)]

    picks = choose(by_typed, [], {"A/Song 0"})

    assert other_edition not in picks


def test_a_recording_listed_twice_appears_once() -> None:
    picks = choose([Pick(track("A", title), ()) for title in ("Hey", "hey - Remastered 2011")], [])

    assert [pick.track.title for pick in picks] == ["Hey"]


def test_a_collaboration_found_under_two_artists_appears_once() -> None:
    duet = [Pick(track("A", "Duet", "7"), ()), Pick(track("X", "Duet", "7"), ("A",))]

    assert choose(duet[:1], duet[1:]) == (duet[0],)


def test_the_seed_decides_the_choice() -> None:
    lists = typed("A", "B", "C"), similar("X", "Y", "Z")

    assert choose(*lists, seed=1) == choose(*lists, seed=1)
    assert choose(*lists, seed=1) != choose(*lists, seed=2)
