"""The key signature is the one that holds most of the heard notes (Cycle 99)."""

from __future__ import annotations

import json

import pytest

from app.score_pipeline import score_outdated_reason
from app.tonal_context import build_tonal_context, key_signature_for, signature_chances
from test_frontend_score import SUMMARY, _run_node

A_FLAT = (0, 1, 3, 5, 7, 8, 10)
MAJOR = (0, 2, 4, 5, 7, 9, 11)


def notes_of(pitches: dict[int, float], *, source: str = "mix_chords", octave: int = 60) -> list[dict]:
    """One note per pitch class, held for the given beats in all, as half notes."""
    out = []
    for pitch, beats in pitches.items():
        for _ in range(max(1, round(beats / 2))):
            out.append(
                {"midiNote": octave + pitch, "quantizedBeat": 0.0, "quantizedDurationBeats": min(2.0, beats),
                 "confidence": 0.9, "sourceKind": source}
            )
    return out


def bars_of(notes: list[dict]) -> list[dict]:
    return [{"measureIndex": index // 4, "notes": notes[index : index + 4]} for index in range(0, len(notes), 4)]


@pytest.mark.parametrize(("tonic", "fifths"), [(0, 0), (7, 1), (9, 3), (6, 6), (1, -5), (8, -4), (5, -1)])
def test_the_signature_holds_the_notes_whatever_their_tonic(tonic: int, fifths: int) -> None:
    heard = {(tonic + step) % 12: 8.0 for step in MAJOR} | {(tonic + 6) % 12: 2.0}
    chances = signature_chances(notes_of(heard))
    assert max(chances, key=chances.get) == fifths and chances[fifths] > 0.9
    assert sum(chances.values()) == pytest.approx(1.0) and len(chances) == 12


def test_a_misheard_mode_does_not_write_the_wrong_sharps() -> None:
    # A flat major with a stray B natural and E natural, the way a full mix can
    # sound: the ranking alone reads it as G sharp harmonic minor.
    heard = {pitch: 8.0 for pitch in A_FLAT} | {8: 24.0, 3: 20.0, 11: 7.0, 4: 5.0, 0: 9.0, 1: 5.0, 5: 5.0, 10: 5.0, 7: 7.0}
    tonality = build_tonal_context(bars_of(notes_of(heard)))
    assert tonality["keySignature"] is not None and tonality["keySignature"]["fifths"] == -4
    assert tonality["primaryCandidate"]["collection"] != "locrian"
    leader = tonality["primaryCandidate"]
    assert tonality["keySignature"] == key_signature_for(
        leader["confidence"], tonality["signatureConfidence"], leader["rootPitchClass"], leader["collection"]
    )
    assert all(candidate["confidence"] <= leader["confidence"] for candidate in tonality["candidates"])


def test_music_that_changes_key_is_not_forced_into_one_signature() -> None:
    both = {(tonic + step) % 12: 8.0 for tonic in (0, 6) for step in MAJOR}
    assert signature_chances(notes_of(both)) is None


def test_five_notes_shared_by_two_signatures_do_not_choose() -> None:
    chances = signature_chances(notes_of({9: 8.0, 0: 8.0, 2: 8.0, 4: 8.0, 7: 8.0}))
    assert chances[0] == pytest.approx(chances[-1]) == pytest.approx(chances[1])
    assert max(chances.values()) < 0.5


def test_a_few_notes_say_little_and_none_say_nothing() -> None:
    few = signature_chances(notes_of({(7 + step) % 12: 0.25 for step in MAJOR}))
    assert max(few.values()) < 0.5
    assert signature_chances([]) is None


def test_older_scores_with_notes_are_flagged() -> None:
    record = {"score_version": "score-pipeline-v33", "score_note_count": 40}
    assert score_outdated_reason(record) == "signature-share"
    assert score_outdated_reason({**record, "score_note_count": 0}) is None
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v60"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"signature-share"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "notes that are heard most" in result["stale"]


# -- the chords have a say where the notes leave it open (Cycle 163) -----------------

F_MAJOR, B_FLAT, C_MAJOR, D_MINOR = (5, 9, 0), (10, 2, 5), (0, 4, 7), (2, 5, 9)


def tones(*chords: tuple[int, ...], beats: float = 8.0) -> list[float]:
    heard = [0.0] * 12
    for chord in chords:
        for pitch in chord:
            heard[pitch] += beats
    return heard


def test_a_tune_on_five_notes_gets_the_key_of_its_chords() -> None:
    # F G A C D belong to F, C and B flat major. The fourth chord names B flat.
    notes = notes_of({5: 16.0, 7: 12.0, 9: 12.0, 0: 16.0, 2: 12.0})
    alone = signature_chances(notes)
    assert max(alone.values()) < 0.5
    chances = signature_chances(notes, tones(F_MAJOR, B_FLAT, C_MAJOR, F_MAJOR))
    assert max(chances, key=chances.get) == -1 and chances[-1] > 0.5
    assert sum(chances.values()) == pytest.approx(1.0) and len(chances) == 12


def test_borrowed_chords_do_not_overrule_clear_notes() -> None:
    # D natural minor with A major chords, whose C sharp the scale does not have.
    notes = notes_of({(5 + step) % 12: 12.0 for step in MAJOR})
    a_major = (9, 1, 4)
    chances = signature_chances(notes, tones(D_MINOR, a_major, a_major, a_major))
    assert max(chances, key=chances.get) == -1 and chances[-1] > 0.9


def test_a_single_chord_says_little() -> None:
    notes = notes_of({5: 16.0, 7: 12.0, 9: 12.0, 0: 16.0, 2: 12.0})
    alone, chord = signature_chances(notes), signature_chances(notes, tones(B_FLAT, beats=1.0))
    assert all(abs(alone[fifths] - chord[fifths]) < 0.12 for fifths in alone)


def test_a_score_takes_the_signature_of_its_chords() -> None:
    bars = bars_of(notes_of({5: 16.0, 7: 12.0, 9: 12.0, 0: 16.0, 2: 12.0}))
    assert build_tonal_context(bars)["keySignature"] is None
    symbols = ("F", "Bb", "C", "F")
    for bar in bars:
        symbol = symbols[bar["measureIndex"] % 4]
        bar["harmony"] = [{"symbol": symbol, "startBeat": 0.0, "endBeat": 4.0, "confidence": 0.9, "unresolved": False}]
    tonality = build_tonal_context(bars)
    assert tonality["keySignature"]["fifths"] == -1 and tonality["signatureConfidence"] >= 0.5


def test_older_scores_with_chords_are_flagged() -> None:
    record = {"score_version": "score-pipeline-" + "v46", "score_note_count": 40, "score_chord_symbol_count": 12, "percussion_event_count": 0}
    assert score_outdated_reason(record) == "chord-signature"
    assert score_outdated_reason({**record, "score_chord_symbol_count": 0}) != "chord-signature"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v60"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"chord-signature"}}}})}}));
""")["html"]
    assert "before the chords could help to choose the key signature" in page
