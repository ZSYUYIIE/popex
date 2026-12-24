"""Each hand of a written accompaniment gets chords it can play (Cycle 199)."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET

import numpy as np

from app.score_construction import build_score_document, plan_score_parts, reading_reduction, score_to_musicxml_text
from app.two_hands import right_hand


def note(beat: float, midi: int, length: float = 1.0) -> dict:
    return {"id": f"{beat}-{midi}", "quantizedBeat": beat, "quantizedEndBeat": beat + length, "midiNote": midi, "confidence": 0.8}


def hands(*chords: tuple[int, ...]) -> list[tuple[list[int], list[int]]]:
    """Left and right hand of chords on every beat."""
    notes = [note(beat, midi) for beat, chord in enumerate(chords) for midi in chord]
    right = right_hand(notes)
    return [
        (
            [n["midiNote"] for n, r in zip(notes, right) if n["quantizedBeat"] == beat and not r],
            [n["midiNote"] for n, r in zip(notes, right) if n["quantizedBeat"] == beat and r],
        )
        for beat in range(len(chords))
    ]


def test_a_chord_across_middle_c_stays_in_one_hand() -> None:
    # G minor and Eb around middle C, over a low note: the chord in the right hand, the low note in the left.
    assert hands((43, 55, 58, 62), (51, 55, 58, 63), (43, 55, 58, 62))[0] == ([43], [55, 58, 62])


def test_no_hand_reaches_more_than_an_octave_where_two_can_share() -> None:
    for left, right in hands((40, 47, 52, 59, 64), (45, 52, 57, 60, 69), (43, 50, 59, 62, 67)):
        assert left and right
        assert left[-1] - left[0] <= 12 and right[-1] - right[0] <= 12


def test_the_hands_do_not_jump_with_every_note() -> None:
    # A right-hand figure that dips below middle C for single notes stays on its staff.
    figure = [(64,), (59,), (67,), (57,), (64,), (59,), (67,), (57,)]
    assert all(right for _left, right in hands(*figure))


def test_a_low_and_a_high_part_keep_their_staves() -> None:
    assert hands((36, 43), (72, 76), (36, 43), (72, 76)) == [([36, 43], []), ([], [72, 76])] * 2
    assert right_hand([]) == []


def test_the_order_of_the_notes_does_not_matter_and_a_long_song_is_quick() -> None:
    pick = np.random.default_rng(199)
    notes = [note(float(beat) / 2, int(midi)) for beat in range(4_000) for midi in pick.choice(np.arange(45, 76), 3, replace=False)]
    started = time.perf_counter()
    right = dict(zip((n["id"] for n in notes), right_hand(notes)))
    assert time.perf_counter() - started < 5
    mixed = [notes[i] for i in pick.permutation(len(notes))]
    assert dict(zip((n["id"] for n in mixed), right_hand(mixed))) == right


def test_the_notation_writes_the_hands_and_the_data_keeps_every_note() -> None:
    events = [
        {
            "id": f"{beat}-{midi}", "startSeconds": beat * 0.5, "endSeconds": beat * 0.5 + 0.45, "midiNote": midi,
            "confidence": 0.8, "sourceKind": "other",
        }
        for beat in range(8) for midi in (43, 55, 58, 62)
    ]
    document = build_score_document(events, tempo_bpm=120.0)
    for measure in document["measures"]:
        for written in measure["notes"]:
            written["tab"] = None
    document["scoreParts"] = plan_score_parts([n for measure in document["measures"] for n in measure["notes"]])
    root = ET.fromstring(score_to_musicxml_text(document))
    staves: dict[str, set[str]] = {}
    for written in root.iter("note"):
        if written.find("pitch") is not None:
            staves.setdefault(written.findtext("staff"), set()).add(written.findtext("pitch/step") + written.findtext("pitch/octave"))
    assert staves == {"1": {"G3", "B3", "D4"}, "2": {"G2"}}
    kept = [n for measure in document["measures"] for n in measure["notes"]]
    assert len(kept) == len(events) and not any("rightHand" in n for n in kept)
    reduced, left_out = reading_reduction(kept)
    assert left_out == 0 and {n["midiNote"] for n in reduced if n["rightHand"]} == {55, 58, 62}
