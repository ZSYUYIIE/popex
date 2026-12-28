"""A tune that is sung or played alone is written as one line (Cycle 181)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import note_model
from app.score_pipeline import SCORE_PIPELINE_VERSION, score_outdated_reason
from app.single_line import SINGLE_LINE_NOTE, is_bass, is_single_line, single_line, written_as_one_line
from app.transcription_pipeline import TRANSCRIPTION_VERSION
from test_mix_lines import _tone

TUNE = [67, 69, 71, 72, 74, 72, 71, 69, 67, 74, 72, 67]


def tune(pitches: list[int] = TUNE, ring: float = 0.15) -> list[tuple[float, float, int, float]]:
    """Half-second notes, each ringing a little into the next."""
    return [(index * 0.5, index * 0.5 + 0.5 + ring, midi, 0.7) for index, midi in enumerate(pitches)]


def test_notes_that_ring_into_each_other_are_one_line() -> None:
    notes = tune()
    assert is_single_line(notes, {})
    line = single_line(notes, {})
    assert [note[2] for note in line] == TUNE
    assert all(first[1] <= second[0] for first, second in zip(line, line[1:]))
    assert line[-1][1] == notes[-1][1]  # the last one rings as long as it does


def test_a_tune_with_chords_or_a_second_voice_is_not() -> None:
    chords = [(bar * 2.0, bar * 2.0 + 1.9, midi, 0.6) for bar in range(3) for midi in (48, 52, 55)]
    assert not is_single_line(tune() + chords, {})
    second = [(start, end, midi - 4, 0.6) for start, end, midi, _ in tune()]
    assert not is_single_line(tune() + second, {})
    assert not is_single_line(tune()[:7], {})  # too few to tell


def test_a_band_heard_thinly_is_not_one_line() -> None:
    # Bass, chords and tune by turns: hardly two notes meet, but they reach over four octaves.
    band = tune([36, 60, 79, 43, 64, 84, 36, 67, 79, 41, 60, 81])
    assert not is_single_line(band, {})
    # A violin that plays alone over its whole range leaves no notes ringing for long.
    assert is_single_line(tune([55, 62, 69, 76, 83, 88, 93, 88, 83, 76, 69, 62], ring=0.03), {})
    # One wrong note far away changes nothing.
    assert is_single_line(tune([*TUNE, *TUNE, 28]), {})


def test_echoes_neither_hide_the_line_nor_join_it() -> None:
    notes = tune()
    echoes = [(start + 0.1, end + 0.6, midi + 7, 0.5) for start, end, midi, _ in notes]
    chances = {(note[0], note[2]): 0.1 for note in echoes}
    assert not is_single_line(notes + echoes, {})
    assert is_single_line(notes + echoes, chances)
    assert [note[2] for note in single_line(notes + echoes, chances)] == TUNE


def test_overtones_do_not_make_a_short_phrase_two_voices() -> None:
    # A phrase of a few notes says too little to judge echoes by, so there are no chances.
    notes = tune()
    overtones = [(start, end, midi + 19, 0.3) for start, end, midi, _ in notes]
    assert is_single_line(notes + overtones, {})
    assert [note[2] for note in single_line(notes + overtones, {})] == TUNE
    loud = [(start, end, midi + 19, 0.7) for start, end, midi, _ in notes]
    assert not is_single_line(notes + loud, {})  # as loud as the tune, it is a voice of its own


def test_a_held_note_heard_twice_goes_on() -> None:
    notes = [(0.0, 1.0, 67, 0.7), (1.05, 2.0, 67, 0.6), (2.0, 3.0, 69, 0.7)]
    assert single_line(notes, {(1.05, 67): 0.1}) == [(0.0, 2.0, 67, 0.7), (2.0, 3.0, 69, 0.7)]
    assert [note[2] for note in single_line(notes, {(1.05, 67): 0.9})] == [67, 67, 69]  # struck again


def test_the_surer_of_two_notes_at_once_and_no_overtones() -> None:
    assert [note[2] for note in single_line([(0.0, 1.0, 67, 0.4), (0.03, 1.0, 71, 0.8), (1.0, 2.0, 69, 0.7)], {})] == [71, 69]
    assert [note[2] for note in single_line([(0.0, 2.0, 60, 0.8), (0.5, 1.0, 72, 0.3), (2.0, 3.0, 62, 0.8)], {})] == [60, 62]


def test_a_note_is_as_likely_struck_as_its_overtone() -> None:
    notes = [(0.0, 1.0, 41, 0.7), (0.0, 1.0, 60, 0.4), (1.0, 2.0, 43, 0.7)]
    assert [note[2] for note in single_line(notes, {(0.0, 41): 0.29, (0.0, 60): 0.35})] == [41, 43]
    # Both doubtful: still an echo.
    assert [note[2] for note in single_line(notes, {(0.0, 41): 0.1, (0.0, 60): 0.2})] == [43]


def test_a_low_line_is_a_bass() -> None:
    assert is_bass(tune([36, 43, 45, 38])) and not is_bass(tune()) and not is_bass([])


def test_a_man_who_sings_alone_is_no_bass() -> None:
    low = [47, 50, 52, 50, 45, 47, 49, 54, 52, 50, 47, 45, 43, 45, 47, 50, 52, 50, 49, 47]
    assert not is_bass(tune(low)) and is_bass(tune([midi - 12 for midi in low]))
    # One wrong low note among many changes nothing.
    assert not is_bass(tune([*low, *low, 28]))


# Of 47 pitches from 34 semitones below to 12 above, the line of this plain tone misses or adds a note at four, all of them low.
@pytest.mark.parametrize(("shift", "kind", "missed"), [(0, "mix_melody", 0), (-29, "mix_bass", 0), (-30, "mix_bass", 1)])
def test_a_recording_of_a_tune_alone_has_one_line_and_says_so(tmp_path: Path, shift: int, kind: str, missed: int) -> None:
    audio = np.concatenate([_tone(midi + shift, 0.5, 0.4) for midi in TUNE])
    sf.write(tmp_path / "tune.wav", audio, note_model.SAMPLE_RATE)
    results = {item["sourceKind"]: item for item in note_model.transcribe_mix_lines(tmp_path / "tune.wav")}
    assert set(results) == set(note_model.MIX_LINE_KINDS)
    line, tune_played = [event["midiNote"] for event in results[kind]["events"]], [midi + shift for midi in TUNE]
    assert line == tune_played or missed and line in [tune_played[:gone] + tune_played[gone + 1 :] for gone in range(len(TUNE))]
    for other in set(results) - {kind}:
        # What else was heard stays in the raw result, marked, and the score leaves it out.
        assert all(note_model.ECHO_WARNING in event["warnings"] for event in results[other]["events"])
    assert written_as_one_line([f"mix_melody: {results['mix_melody']['warnings'][0]}"])
    assert not written_as_one_line(["mix_melody: Something else.", 3]) and "chord symbols" in SINGLE_LINE_NOTE


def test_only_scores_that_may_be_a_voice_alone_are_told() -> None:
    record = {"score_version": SCORE_PIPELINE_VERSION, "transcription_version": "stem-notes-onset-v33", "score_note_count": 40,
              "percussion_event_count": 0, "score_chord_symbol_count": 0}
    assert score_outdated_reason(record) == "low-voice"
    for other in ({"percussion_event_count": 80, "separation_status": "completed"}, {"score_chord_symbol_count": 12}, {"transcription_version": TRANSCRIPTION_VERSION}):
        assert score_outdated_reason({**record, **other}) is None


def test_only_scores_that_may_be_a_band_written_as_one_line_are_told() -> None:
    record = {"score_version": SCORE_PIPELINE_VERSION, "transcription_version": "stem-notes-onset-v37", "score_note_count": 100,
              "percussion_event_count": 80, "score_chord_symbol_count": 0}
    assert score_outdated_reason(record) == "band-as-line"
    for other in (
        {"percussion_event_count": 0}, {"score_chord_symbol_count": 12}, {"separation_status": "completed"},
        {"transcription_version": TRANSCRIPTION_VERSION},
    ):
        assert score_outdated_reason({**record, **other}) is None
