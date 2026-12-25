"""Every beat is divided as its notes were played, not as a fixed tolerance allows (Cycle 220)."""

from __future__ import annotations

import math
import random
import time

import pytest

from app.beat_rhythm import divide_beats, in_time
from app.note_model import DOUBT_WARNING
from app.score_construction import build_score_document, detect_swing
from app.score_artifacts import _validate_rhythm_grids
from app.score_pipeline import _check_notes_on_their_grids, SCORE_PIPELINE_VERSION, score_outdated_reason
from app.transcription_pipeline import TRANSCRIPTION_VERSION

#: One bar of a tune with eighths, sixteenths, a dotted rhythm and a triplet.
BAR = [0.0, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 2.75, 3.0, 3 + 1 / 3, 3 + 2 / 3]


def seconds(beat: float, tempo: float = 84.0) -> float:
    return beat * 60.0 / tempo


def played(places, *, kind="mix_melody", tempo=84.0, off=0.0, late=0.0, seed=4, midi=60, confidence=0.9, warnings=()):
    """Notes as a person plays them: each up to a few times ``off`` seconds beside its place, the line ``late`` as a whole."""
    chance = random.Random(seed)
    starts = [max(0.0, seconds(place, tempo) + late + chance.gauss(0.0, off)) for place in places]
    ends = [*starts[1:], starts[-1] + 0.4]
    return [
        {"id": f"{kind}{index}", "sourceKind": kind, "startSeconds": start, "endSeconds": max(end, start + 0.05), "midiNote": midi + index % 5,
         "confidence": confidence, "warnings": list(warnings)}
        for index, (start, end) in enumerate(zip(starts, ends))
    ]


def written(notes, tempo=84.0, kind="mix_melody"):
    document = build_score_document(notes, tempo_bpm=tempo)
    placed = {note["id"]: note["quantizedBeat"] for measure in document["measures"] for note in measure["notes"]}
    return [placed.get(note["id"]) for note in notes if note["sourceKind"] == kind], document


def right(notes, places, **options) -> float:
    """The share of notes that are written where they belong."""
    got, _document = written(notes, **options)
    return sum(place is not None and abs(place - meant) < 0.01 for place, meant in zip(got, places)) / len(places)


@pytest.mark.parametrize(("off", "least"), [(0.0, 1.0), (0.012, 0.97), (0.022, 0.9)])
def test_a_tune_played_by_a_person_keeps_its_rhythm(off, least) -> None:
    places = [bar * 4 + place for bar in range(12) for place in BAR]
    assert right(played(places, off=off), places) >= least


def test_a_line_that_is_late_all_through_is_written_on_its_beats() -> None:
    places = [step / 2 for step in range(64)]
    notes = played(places, kind="mix_bass", late=0.055, off=0.008, midi=36)
    got, document = written(notes, kind="mix_bass")
    assert got == places
    assert document["rhythmGrids"][0]["unit"] == "eighth"


def test_triplets_that_are_all_late_are_no_sixteenths() -> None:
    places = [beat + place / 3 for beat in range(32) for place in range(3)]
    notes = played(places, kind="mix_chords", tempo=115.0, late=0.05, off=0.012)
    got, document = written(notes, kind="mix_chords", tempo=115.0)
    assert sum(abs(place - meant) < 0.01 for place, meant in zip(got, places)) >= 0.95 * len(places)
    assert document["rhythmGrids"][0]["tripletBeats"] >= 30


def test_loose_eighths_stay_eighths_and_exact_sixteenths_are_sixteenths() -> None:
    eighths = [step / 2 for step in range(64)]
    assert written(played(eighths, off=0.035))[1]["rhythmGrids"][0]["unit"] == "eighth"
    dotted = [bar * 4 + place for bar in range(8) for place in (0.0, 1.0, 1.75, 2.0, 3.0)]
    got, document = written(played(dotted, off=0.005))
    assert got == dotted and document["rhythmGrids"][0]["reason"] == "beat-rhythm"


def test_calm_beats_of_a_busy_line_have_no_sixteenths() -> None:
    # Bars of sixteenths and bars of eighths; one eighth of a calm bar comes far too early.
    places = [bar * 4 + place for bar in range(0, 8, 2) for place in [step / 4 for step in range(16)] + [4 + step / 2 for step in range(8)]]
    notes = played(places, off=0.006)
    early = places.index(5.5)
    notes[early]["startSeconds"] -= 0.085
    notes[early - 1]["endSeconds"] = notes[early]["startSeconds"]
    assert written(notes)[0][early] == 5.5


def test_triplets_are_no_swing_and_neither_is_a_dotted_rhythm() -> None:
    beats = range(32)
    assert detect_swing([beat + place for beat in beats for place in (0.0, 0.667)])["ratio"] == 0.667
    assert detect_swing([beat + place for beat in beats for place in (0.0, 0.333, 0.667)]) is None
    chance = random.Random(2)
    assert detect_swing([beat + place for beat in beats for place in (0.0, 0.74 + chance.gauss(0.0, 0.03))]) is None


def test_the_accompaniment_helps_to_tell_threes_from_twos() -> None:
    chords = {"mix_chords": [beat + place / 3 for beat in range(16) for place in range(3)]}
    # A tune that enters between a third and a half.
    tune = {"mix_melody": [beat + place for beat in range(16) for place in (0.0, 0.42)]}
    at = lambda beat: beat * 0.6  # noqa: E731
    alone = divide_beats(tune, at)["mix_melody"][0]
    beside = divide_beats({**tune, **chords}, at)["mix_melody"][0]
    assert sum(parts in (3, 6) for parts in beside.values()) >= sum(parts in (3, 6) for parts in alone.values())
    assert set(divide_beats({**tune, **chords}, at)["mix_chords"][0].values()) == {3}
    assert not set(divide_beats(chords, at, never_in_three=["mix_chords"])["mix_chords"][0].values()) & {3, 6}


def test_whatever_is_played_fits_what_the_score_says_of_it() -> None:
    chance = random.Random(11)
    for song in range(60):
        tempo = chance.uniform(90, 130)
        beats = chance.choice([(0, 1 / 3, 2 / 3), (0, 1 / 6, 1 / 3, 0.5, 2 / 3, 5 / 6), (0, 0.25, 0.5, 0.75)])
        places = [beat + place for beat in range(24) for place in (beats if chance.random() < 0.3 else (0, 0.5))]
        notes = [
            note for kind in ("mix_melody", "mix_chords", "mix_bass")
            for note in played(places, kind=kind, tempo=tempo, off=chance.uniform(0, 0.04), late=chance.choice([-0.055, 0.0, 0.055]), seed=song,
                               warnings=[DOUBT_WARNING] if chance.random() < 0.2 else ())
        ]
        document = build_score_document(sorted(notes, key=lambda note: note["startSeconds"]), tempo_bpm=tempo)
        _validate_rhythm_grids(document["rhythmGrids"], document["measures"], 27)
        _check_notes_on_their_grids(document["measures"], document["rhythmGrids"])


def test_a_late_note_is_placed_in_the_beat_it_is_counted_to() -> None:
    chance = random.Random(3)
    for _ in range(4000):
        raw, late, tempo = chance.uniform(0, 8), chance.uniform(-0.06, 0.06), chance.uniform(40, 240)
        beat, settled = in_time(raw, late, lambda place, tempo=tempo: seconds(place, tempo))
        assert abs(settled - raw) <= 0.5
        for parts in (1, 2, 3, 4, 6):
            assert beat <= round(settled * parts) / parts <= beat + 1
    # A note 20 ms before a beat is that beat's.
    assert in_time(3.97, 0.0, seconds) == (4, 3.97)


def test_doubtful_notes_have_no_say() -> None:
    eighths = [step / 2 for step in range(64)]
    ghosts = played([beat + 0.25 for beat in range(32)], kind="mix_chords", confidence=0.9, warnings=[DOUBT_WARNING], midi=72)
    chords = played(eighths, kind="mix_chords", midi=48)
    ghosts = [{**note, "id": f"ghost{note['id']}"} for note in ghosts]
    assert written([*chords, *ghosts], kind="mix_chords")[1]["rhythmGrids"][0]["unit"] == "eighth"


def test_no_line_no_rhythm_and_a_long_song_is_quick() -> None:
    assert divide_beats({}, seconds) == {} and divide_beats({"vocals": []}, seconds) == {}
    lines = {name: [step / 4 + (step % 3) * 0.01 for step in range(8000)] for name in ("mix_melody", "mix_chords", "mix_bass", "drums")}
    began = time.perf_counter()
    result = divide_beats(lines, seconds)
    assert time.perf_counter() - began < 20.0
    assert set(result) == set(lines) and all(math.isfinite(late) for _divided, late in result.values())


def test_older_scores_are_told_of_the_truer_rhythm() -> None:
    record = {"score_version": "score-pipeline-v60", "transcription_version": TRANSCRIPTION_VERSION, "score_note_count": 40, "score_chord_symbol_count": 4}
    assert score_outdated_reason(record) == "beat-rhythm"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": SCORE_PIPELINE_VERSION}) is None
