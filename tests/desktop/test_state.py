import pytest

from common_ground.desktop.state import Job, State, duration_text, parse_artists
from common_ground.models import CommonGroundError

from .samples import playlist

LINK = "https://open.spotify.com/playlist/saved"


@pytest.mark.parametrize(
    ("typed", "names"),
    [
        ("Etta Corvane", ("Etta Corvane",)),
        ("  Etta   Corvane ,, Pale Kiosk, ", ("Etta Corvane", "Pale Kiosk")),
        ("Pale Kiosk, pale kiosk, PALE KIOSK", ("Pale Kiosk",)),
        ('Pale Kiosk, "Tyler, The Creator"', ("Pale Kiosk", "Tyler, The Creator")),
        ("“Earth, Wind & Fire”, Pale Kiosk", ("Earth, Wind & Fire", "Pale Kiosk")),
        (
            "Etta Corvane\r\nPale Kiosk,\nMoth Parade\n",
            ("Etta Corvane", "Pale Kiosk", "Moth Parade"),
        ),
        ("a, b, c, d, e", ("a", "b", "c", "d", "e")),
    ],
)
def test_artists_are_read_from_the_field(typed: str, names: tuple[str, ...]) -> None:
    assert parse_artists(typed) == names


@pytest.mark.parametrize("typed", ["", "  ", " , ,", '""'])
def test_no_artist_is_refused(typed: str) -> None:
    with pytest.raises(CommonGroundError, match="Type at least one artist"):
        parse_artists(typed)


def test_too_many_artists_are_refused() -> None:
    with pytest.raises(CommonGroundError, match="6 artists"):
        parse_artists("a, b, c, d, e, f")


@pytest.mark.parametrize(
    ("milliseconds", "text"), [(0, "0:00"), (61_499, "1:01"), (3_600_000, "60:00")]
)
def test_duration(milliseconds: int, text: str) -> None:
    assert duration_text(milliseconds) == text


def test_a_new_list_can_be_saved_once() -> None:
    ready = State().start(Job.BUILD).built(playlist())
    assert ready.can_save

    saving = ready.start(Job.SAVE)
    assert saving.busy
    assert not saving.can_save

    saved = saving.saved(LINK)
    assert saved.saved_url == LINK
    assert not saved.can_save


def test_a_shuffled_list_can_be_saved_again() -> None:
    saved = State().built(playlist("a")).saved(LINK)

    assert saved.built(playlist("b")).can_save


def test_the_same_tracks_again_still_count_as_saved() -> None:
    saved = State().built(playlist("a")).saved(LINK)

    assert not saved.built(playlist("a")).can_save


def test_a_failure_keeps_the_list_and_belongs_to_its_job() -> None:
    state = State().built(playlist()).start(Job.SAVE).failed("No connection.")

    assert not state.busy
    assert state.can_save
    assert state.error_of(Job.SAVE) == "No connection."
    assert state.error_of(Job.BUILD) == ""


def test_starting_again_clears_the_error() -> None:
    state = State().start(Job.BUILD).failed("No connection.").start(Job.BUILD)

    assert state.error_of(Job.BUILD) == ""


def test_input_can_be_refused_before_a_job_starts() -> None:
    state = State().built(playlist()).refused(Job.BUILD, "Type at least one artist.")

    assert not state.busy
    assert state.error_of(Job.BUILD) == "Type at least one artist."


def test_waiting_for_the_browser_ends_with_the_job() -> None:
    waiting = State().start(Job.BUILD).browser(True)
    assert waiting.in_browser

    assert not waiting.browser(False).in_browser
    assert not waiting.failed("No.").in_browser
    assert not waiting.cancelled().in_browser
    assert not waiting.cancelled().busy


def test_a_late_browser_message_after_cancelling_changes_nothing() -> None:
    cancelled = State().start(Job.BUILD).cancelled()

    assert cancelled.browser(True) == cancelled


def test_a_message_says_what_is_running() -> None:
    state = State().start(Job.BUILD)

    assert state.message(Job.BUILD) == "Building your playlist…"
    assert "browser" in state.browser(True).message(Job.BUILD)


def test_a_message_says_what_went_wrong_and_where() -> None:
    state = State().built(playlist()).start(Job.SHUFFLE).failed("No connection.")

    assert state.message(Job.SHUFFLE) == "No connection."
    assert state.message(Job.BUILD).startswith("Up to 5")


def test_a_message_says_that_the_list_is_saved() -> None:
    ready = State().built(playlist())

    assert ready.message(Job.SHUFFLE) == "12 tracks"
    assert ready.message(Job.SAVE) == "Keep this playlist in your Spotify account."
    assert ready.saved(LINK).message(Job.SAVE) == "Saved as a private playlist."


def test_before_the_first_list_a_message_says_what_to_expect() -> None:
    assert State().message(Job.SAVE).startswith("You get 12 tracks")
