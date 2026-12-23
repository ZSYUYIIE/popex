"""Notes far below the voice are not sung (Cycle 127)."""

from __future__ import annotations

from app.note_model import ECHO_WARNING, STRAY_WARNING, _events_from_notes, far_below_the_voice
from app.score_api import load_raw_transcription
from app.transcription_events import write_raw_transcription
from test_harmony_api import create_job, make_settings, raw_payload
from test_score_corrections import build, client_for, notes_of, saved


def voice(*pitches: int) -> list[tuple[float, float, int, float]]:
    return [(index * 0.5, index * 0.5 + 0.4, midi, 0.7) for index, midi in enumerate(pitches)]


def low(*pitches: int) -> list[int]:
    return sorted(midi for _start, midi in far_below_the_voice(voice(*pitches)))


TUNE = (67, 69, 71, 72, 71, 69, 67)


def test_a_few_notes_far_below_are_found() -> None:
    assert low(*TUNE, 45, *TUNE) == [45]
    assert low(*TUNE, 45, 47, 43, *TUNE) == [43, 45, 47]
    assert low(45, *TUNE) == low(*TUNE, 45) == [45]


def test_an_octave_down_and_a_longer_low_passage_stay() -> None:
    assert low(*TUNE, 57, *TUNE) == []
    assert low(*TUNE, 45, 47, 43, 45, *TUNE) == []
    assert low(*TUNE, *(midi - 24 for midi in TUNE), *TUNE) == []


def test_a_handful_of_notes_is_not_judged() -> None:
    assert low(67, 40, 69, 71) == [] and far_below_the_voice([]) == set()


def test_the_mark_goes_with_the_note() -> None:
    notes = voice(*TUNE, 45, *TUNE)
    events, _evidence = _events_from_notes(notes, "vocals", 10.0, strays=far_below_the_voice(notes))
    assert [event["midiNote"] for event in events if STRAY_WARNING in event["warnings"]] == [45]
    assert not any(ECHO_WARNING in event["warnings"] for event in events)


def test_the_score_leaves_it_out_and_says_so(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    payload = raw_payload()
    marked = payload["pitchedNoteEvents"][-1]
    marked["warnings"] = [STRAY_WARNING]
    write_raw_transcription(job_id, settings, payload)
    with client_for(settings) as client:
        build(client, job_id)
        details = saved(client, job_id)
    assert marked["id"] not in {note["id"] for note in notes_of(details)}
    assert marked["id"] in {event["id"] for event in load_raw_transcription(job_id, settings)["pitchedNoteEvents"]}
    assert any(text.startswith("1 note far below the voice is probably another instrument") for text in details["warnings"])
    assert not any("overtone or an echo" in text for text in details["warnings"])
