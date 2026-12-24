"""The order of the chords says which note of a key is home (Cycle 136)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.home_note import BIAS, DEGREES, MODES, WEIGHTS, home_chances, home_signs
from app.score_pipeline import score_outdated_reason
from app.tonal_context import build_tonal_context
from test_frontend_score import SUMMARY, _run_node
from test_tonal_context import chord_bars


def home(measures: list[dict]) -> tuple[str, str, float]:
    primary = build_tonal_context(measures)["primaryCandidate"]
    return primary["tonalCenter"], primary["collection"], primary["confidence"]


def test_long_dominants_do_not_make_a_new_home() -> None:
    # Half the song stands on G, but it opens and closes on C and G leads back there.
    center, collection, confidence = home(chord_bars(["C", "G", "G", "G", "F", "G", "G", "C"], [67, 71, 74, 65]))
    assert (center, collection) == ("C", "ionian") and confidence >= 0.5


@pytest.mark.parametrize(("loop", "tune", "center", "mode"), [
    ("G F C G", [67, 71, 65, 62], "G", "mixolydian"), ("D C G D", [62, 66, 69, 72], "D", "mixolydian"),
    ("Dm G Dm G", [62, 65, 69, 71], "D", "dorian"), ("Am G D Am", [69, 72, 76, 66], "A", "dorian"),
    ("Em F Em Dm", [64, 65, 67, 71], "E", "phrygian"),
])
def test_loops_that_rest_on_another_note_keep_their_mode(loop: str, tune: list[int], center: str, mode: str) -> None:
    assert home(chord_bars(loop.split(), tune))[:2] == (center, mode)


def test_a_minor_song_is_not_named_after_its_relative_major() -> None:
    center, collection, _confidence = home(chord_bars(["Am", "F", "G", "E", "Am", "Dm", "E", "Am"], [69, 72, 76, 71]))
    assert center == "A" and collection in {"aeolian", "harmonic_minor", "melodic_minor"}


@pytest.mark.parametrize("shift", range(12))
def test_every_key_is_judged_alike(shift: int) -> None:
    names = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
    pattern = [names[(root + shift) % 12] + quality for root, quality in ((0, ""), (9, "m"), (5, ""), (7, ""))]
    measures = chord_bars(pattern, [60 + shift, 64 + shift, 67 + shift, 65 + shift])
    chances = home_chances(measures, shift)
    assert int(np.argmax(chances)) == 0 and sum(chances) == pytest.approx(1.0)
    assert home(measures)[0] in (names[shift], {"C#": "Db", "Eb": "D#", "Ab": "G#", "Bb": "A#", "F#": "Gb"}.get(names[shift]))


def test_the_readings_are_listed_by_how_likely_their_home_is() -> None:
    result = build_tonal_context(chord_bars(["C", "Am", "F", "G"], [60, 64, 65, 71]))
    confidences = [item["confidence"] for item in result["candidates"]]
    assert confidences == sorted(confidences, reverse=True) and len(confidences) == 8
    assert result["candidates"][0] == result["primaryCandidate"] and sum(confidences) <= 1.01


def test_few_or_unreadable_chords_leave_the_notes_to_decide() -> None:
    assert home_chances(chord_bars(["C"], [60, 64, 67]), 0) is None
    assert home_chances(chord_bars(["N.C.", "?"], [60]), 0) is None
    broken = chord_bars(["C", "G", "Am", "F", "C"], [60], repeats=1)
    for measure in broken:
        measure["harmony"][0]["endBeat"] = None
    assert home_chances(broken, 0) is None


def test_signs_and_weights_fit_together() -> None:
    assert home_signs([], []).shape == (len(DEGREES), len(WEIGHTS)) and len(BIAS) == len(MODES) == len(DEGREES)
    assert np.isfinite(home_signs([(4.0, 0, False)], [(0.0, 1.0, 0)])).all()


def test_resting_on_another_chord_of_the_key_is_no_other_key() -> None:
    measures = chord_bars(["C", "F", "G", "C"], [60, 64, 67, 72], repeats=4)
    measures += [{**measure, "measureIndex": 16 + index} for index, measure in enumerate(chord_bars(["G", "G", "Em", "G"], [67, 71, 74, 64], repeats=2))]
    for index, measure in enumerate(measures):
        measure["notes"] = [{**note, "id": f"{index}-{j}", "quantizedBeat": index * 4.0 + j} for j, note in enumerate(measure["notes"])]
    assert not any(region["differsFromWhole"] for region in build_tonal_context(measures)["localRegions"])


def test_older_scores_with_chords_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v41", "score_note_count": 40, "score_chord_symbol_count": 12,
        "percussion_event_count": 40, "transcription_version": "stem-notes-onset-v24", "separation_status": "completed",
    }
    assert score_outdated_reason(record) == "home-note"
    assert score_outdated_reason({**record, "score_chord_symbol_count": 0}) != "home-note"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v53"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"home-note"}}}})}}));
""")["html"]
    assert "the order of the chords said which note of the key is home" in page
