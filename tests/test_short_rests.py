"""The short gap a player leaves before the next note is not a rest (Cycles 165 and 200)."""

from __future__ import annotations

import json

import pytest

from app.score_construction import build_score_document, held_until, reading_reduction
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

BEAT = 0.6


def written(*notes: tuple[float, float], line: str = "other", midi: int = 60) -> list[tuple[float, float]]:
    """Start and end, in beats of bar 1, of notes given in beats, below a line of steady sixteenths."""
    # Six more bars with sixteenths, so the line is written on sixteenths at all.
    later = [(16 + step / 4, 16 + step / 4 + 0.22) for step in range(96)]
    events = [
        {"id": f"n{index:04d}", "sourceKind": line, "startSeconds": start * BEAT, "endSeconds": end * BEAT,
         "midiNote": midi, "confidence": 0.9}
        for index, (start, end) in enumerate([*notes, *later])
    ]
    document = build_score_document(events, tempo_bpm=60 / BEAT, beats_per_measure=4)
    assert document["rhythmGrids"][0]["unit"] == "sixteenth"
    return [(note["quantizedBeat"], note["quantizedEndBeat"]) for note in document["measures"][0]["notes"]]


@pytest.mark.parametrize("line", ["other", "vocals"])
def test_a_note_lasts_until_the_next_where_a_sixteenth_lies_between(line: str) -> None:
    # Played for half their length: an eighth, two sixteenths apart by one, a dotted eighth.
    assert written((0.0, 0.25), (0.5, 0.75), (1.25, 1.5), (1.75, 2.0), line=line)[:3] == [(0.0, 0.5), (0.5, 1.0), (1.25, 1.75)]


def test_a_note_lasts_until_the_next_across_up_to_a_beat() -> None:
    assert written((0.0, 0.5), (1.0, 1.5), (2.5, 3.0))[:2] == [(0.0, 1.0), (1.0, 2.5)]
    # More than a beat is a rest, and no note is held over the bar line.
    assert written((0.0, 0.5), (2.0, 3.5)) == [(0.0, 0.5), (2.0, 3.5)]
    assert held_until(2.0, 3.5, 4.5, bar_end=4.0) == 4.0 and held_until(2.0, 4.0, 4.5, bar_end=4.0) == 4.0


def test_a_rest_on_a_beat_beside_a_sixteenth_stays() -> None:
    # A tie would only take its place. The first note still fills its beat.
    assert written((0.0, 0.5), (1.25, 2.0), (3.0, 3.5))[:2] == [(0.0, 1.0), (1.25, 2.0)]


def test_triplets_are_not_tied_into_for_a_gap() -> None:
    assert held_until(0.0, 0.5, 1.5, bar_end=4.0) == 1.5
    assert held_until(0.0, 0.5, 1.5, bar_end=4.0, triplet_beats={1}) == 0.5
    assert held_until(1.0, 1 + 1 / 3, 1 + 2 / 3, bar_end=4.0, triplet_beats={1}) == pytest.approx(1 + 2 / 3)


@pytest.mark.parametrize("line", ["bass", "mix_melody"])
def test_every_line_is_held_on_eighths_too(line: str) -> None:
    events = [
        {"id": f"n{beat}", "sourceKind": line, "startSeconds": beat * BEAT, "endSeconds": (beat + 0.4) * BEAT, "midiNote": 45 + beat, "confidence": 0.9}
        for beat in range(8)
    ]
    document = build_score_document(events, tempo_bpm=60 / BEAT, beats_per_measure=4)
    notes = [note for measure in document["measures"] for note in measure["notes"]]
    assert document["rhythmGrids"][0]["unit"] == "eighth"
    assert [note["quantizedDurationBeats"] for note in notes] == [1.0] * 7 + [0.5]
    assert notes[0]["endSeconds"] == pytest.approx(0.4 * BEAT)  # what was heard stays


def test_a_hand_holds_its_chord_unless_the_musician_set_the_length() -> None:
    def note(name: str, beat: float, midi: int, **more: object) -> dict:
        return {"id": name, "quantizedBeat": beat, "quantizedEndBeat": beat + 0.5, "midiNote": midi, "confidence": 0.8, **more}

    line = [note("low", 0.0, 40), note("mid", 0.5, 43), note("a", 0.0, 67), note("b", 1.0, 69), note("c", 2.0, 67)]
    ends = lambda notes: {n["id"]: n["quantizedEndBeat"] for n in reading_reduction(notes, bar_end=lambda _end: 4.0)[0]}  # noqa: E731
    assert [ends(line)[name] for name in ("low", "a", "b", "c")] == [0.5, 1.0, 2.0, 2.5]
    line[2]["lengthSet"] = True
    assert ends(line)["a"] == 0.5


def test_a_note_let_go_a_little_after_the_beat_ends_on_it() -> None:
    assert written((0.75, 1.25), (2.5, 3.25)) == [(0.75, 1.0), (2.5, 3.0)]
    # Only a sixteenth from the next note, it reaches for that one instead.
    assert written((0.75, 1.25), (1.5, 2.0))[0] == (0.75, 1.5)
    # And one that starts on the beat keeps its length.
    assert written((1.0, 1.25), (1.25, 1.5), (3.0, 3.5))[0] == (1.0, 1.25)


def test_the_last_note_has_nothing_to_reach_for() -> None:
    assert written((0.25, 0.5)) == [(0.25, 0.5)]


def test_the_shift_is_measured_from_the_new_end() -> None:
    events = [
        {"id": f"n{index:04d}", "sourceKind": "other", "startSeconds": start * BEAT, "endSeconds": (start + 0.25) * BEAT,
         "midiNote": 60, "confidence": 0.9}
        for index, start in enumerate([0.25, 0.75, *(4 + step / 4 for step in range(64))])
    ]
    first = build_score_document(events, tempo_bpm=60 / BEAT, beats_per_measure=4)["measures"][0]["notes"][0]
    assert first["quantizedEndBeat"] == 0.75 and first["endSeconds"] == pytest.approx(0.5 * BEAT)
    assert first["quantizationShiftSeconds"] == pytest.approx(0.25 * BEAT, abs=1e-3)


@pytest.mark.parametrize("number", [47, 53])
def test_older_scores_are_flagged(number: int) -> None:
    record = {"score_version": f"score-pipeline-v{number}", "score_note_count": 40, "percussion_event_count": 0}
    assert score_outdated_reason(record) == "short-rests"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v62"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"short-rests"}}}})}}));
""")["html"]
    assert "was written as a rest" in page
