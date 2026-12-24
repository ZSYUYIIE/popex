"""The key signature follows a clearly heard note the usual mode lacks (cycle 67)."""

from __future__ import annotations

import json

import pytest

from app import tonal_context as tc
from app.score_pipeline import score_outdated_reason
from test_frontend_score import SUMMARY, _run_node

NAMES = "C C# D D# E F F# G G# A A# B".split()


def histogram(counts):
    values = [0.0] * 12
    for name, count in counts.items():
        values[NAMES.index(name)] = float(count)
    total = sum(values)
    return [value / total for value in values]


def leader(counts):
    best = tc._rank(histogram(counts), None, None)[0]
    return NAMES[best["root"]], best["collection"], tc.key_signature(best["root"], best["collection"])["fifths"]


def test_a_heard_f_natural_keeps_g_mixolydian_without_a_sharp():
    # The browser-journey song: chords C Am F G, F natural 19 of 330 notes (5.8%), no F sharp.
    counts = {"C": 61, "D": 47, "E": 36, "F": 19, "G": 95, "G#": 11, "A": 40, "B": 21}
    centre, collection, fifths = leader(counts)
    assert fifths == 0, (centre, collection)  # the notes of C major: no F sharp
    assert (centre, collection) in {("G", "mixolydian"), ("C", "ionian")}


def test_without_any_seventh_degree_the_usual_ionian_is_written():
    counts = {"C": 61, "D": 47, "E": 36, "G": 95, "A": 40, "B": 21, "G#": 3, "F": 2, "F#": 2}
    assert leader(counts) == ("G", "ionian", 1)


def test_a_heard_f_sharp_keeps_g_major():
    counts = {"C": 61, "D": 47, "E": 36, "F#": 19, "G": 95, "G#": 5, "A": 40, "B": 21}
    assert leader(counts)[2] == 1


@pytest.mark.parametrize("f_count, f_sharp_count", [(2, 0), (0, 2), (3, 3)])
def test_stray_notes_at_the_noise_level_do_not_decide(f_count, f_sharp_count):
    # Stray pitch classes outside both readings at 3 counts each: a seventh
    # degree heard at that level is noise, so Ionian stays.
    counts = {"C": 61, "D": 47, "E": 36, "G": 95, "A": 40, "B": 21, "G#": 3, "C#": 3,
              "F": f_count, "F#": f_sharp_count}
    counts = {name: count for name, count in counts.items() if count}
    assert leader(counts) == ("G", "ionian", 1)


def test_older_scores_with_notes_are_flagged_and_the_page_says_why():
    record = {"score_version": "score-pipeline-v22", "score_note_count": 12}
    assert score_outdated_reason(record) == "key-signature-notes"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v48"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"key-signature-notes"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "key signature followed every clearly heard note" in result["stale"]


def test_the_drafted_histogram_with_noisy_audio_chroma_has_no_sharp():
    # The histogram the browser-journey draft built: notes, the full mix's
    # chroma (every pitch class at 5-14%) and chord tones. F is 3.5% against
    # F sharp's 1.4% and the loudest stray pitch class (G sharp) at 2.3%.
    shares = {"C": 0.159, "C#": 0.017, "D": 0.151, "D#": 0.016, "E": 0.126, "F": 0.035, "F#": 0.014,
              "G": 0.237, "G#": 0.023, "A": 0.093, "A#": 0.013, "B": 0.115}
    best = tc._rank([shares[name] for name in NAMES], None, None)[0]
    assert tc.key_signature(best["root"], best["collection"])["fifths"] == 0
