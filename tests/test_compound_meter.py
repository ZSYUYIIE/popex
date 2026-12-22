"""6/8: bars of three beats grouped as two beats of three eighths (cycle 57)."""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET

import pytest

from app.beat_grid import infer_compound, quarter_beats_from_eighths, quarter_beats_on_the_kick
from app.score_api import score_compound
from app.score_construction import ScoreConstructionError, build_score_document, score_to_midi_bytes, score_to_musicxml_text
from test_score_construction import _note


def times(count: int, seconds: float, offset: float = 0.0) -> list[float]:
    return [round(offset + index * seconds, 6) for index in range(count)]


def quarter_pulse(bars: int = 12, beat: float = 0.55, offset: float = 0.0):
    """Tracked quarter notes; 6/8 drums: kick on 1, snare on the and of 2."""
    beats = times(bars * 3 + 4, beat, offset)
    hits = [(bar * 3 * beat, "low") for bar in range(bars)] + [((bar * 3 + 1.5) * beat, "mid") for bar in range(bars)]
    bass = [time for bar in range(bars) for time in (bar * 3 * beat, (bar * 3 + 1.5) * beat)]
    return beats, hits, bass


def test_a_three_beat_bar_with_the_backbeat_on_the_and_of_two_is_six_eight():
    beats, hits, bass = quarter_pulse()
    assert infer_compound(beats, drum_hits=hits, bass_onsets=bass) == "quarter"


def test_a_doubled_kick_does_not_hide_six_eight():
    beats, hits, bass = quarter_pulse()
    hits += [(time + 0.5 * 0.55, "low") for time, voice in list(hits) if voice == "low"]
    assert infer_compound(beats, drum_hits=hits, bass_onsets=bass) == "quarter"


def test_quarters_tracked_between_the_kicks_eighths_are_moved_onto_them():
    beats, hits, bass = quarter_pulse(offset=0.275)  # every tracked beat half a beat off the kick
    assert infer_compound(beats, drum_hits=hits, bass_onsets=bass) == "quarter-offbeat"
    moved = quarter_beats_on_the_kick(beats)
    assert moved[:2] == pytest.approx([0.55, 1.1])  # on the kick's eighths


def test_tracked_eighths_with_the_kick_every_six_are_six_eight():
    eighth = 60.0 / 180.0
    beats = times(12 * 6 + 2, eighth)
    hits = [(bar * 6 * eighth, "low") for bar in range(12)] + [((bar * 6 + 3) * eighth, "mid") for bar in range(12)]
    assert infer_compound(beats, drum_hits=hits) == "eighth"
    kept = quarter_beats_from_eighths(beats, drum_hits=hits)
    assert kept[:3] == pytest.approx([0.0, 2 * eighth, 4 * eighth])
    # When the kick falls on odd eighths, those are the ones kept.
    late = [(time + eighth, voice) for time, voice in hits]
    assert quarter_beats_from_eighths(beats, drum_hits=late)[0] == pytest.approx(eighth)


@pytest.mark.parametrize("beat", [0.6, 60.0 / 170.0])
def test_a_waltz_stays_three_four(beat):
    beats = times(12 * 3 + 4, beat)
    hits = [(bar * 3 * beat, "low") for bar in range(12)]
    hits += [((bar * 3 + step) * beat, "mid") for bar in range(12) for step in (1, 2)]
    bass = [bar * 3 * beat for bar in range(12)]
    assert infer_compound(beats, drum_hits=hits, bass_onsets=bass) is None


def test_too_few_kicks_decide_nothing():
    beats, hits, bass = quarter_pulse(bars=4)
    assert infer_compound(beats, drum_hits=hits, bass_onsets=bass) is None


def test_only_a_meter_of_three_from_the_drums_and_bass_is_checked():
    beats, hits, _bass = quarter_pulse()
    analysis = {"timing": {"beatsSeconds": beats}}
    raw = {
        "percussionEvents": [
            {"timeSeconds": time, "hits": [{"kind": "kick" if voice == "low" else "snare", "confidence": 0.9}]}
            for time, voice in hits
        ],
        "pitchedNoteEvents": [],
    }
    assert score_compound(analysis, raw, beats_per_measure=3, meter_source="drums-and-bass") == "quarter"
    assert score_compound(analysis, raw, beats_per_measure=3, meter_source="analysis") is None
    assert score_compound(analysis, raw, beats_per_measure=4, meter_source="drums-and-bass") is None


def six_eight_document(**extra) -> dict:
    notes = [_note(f"n{index}", index * 0.25, index * 0.25 + 0.25, 64) for index in range(12)]
    document = build_score_document(notes, tempo_bpm=108.0, beats_per_measure=3)
    document.update(extra)
    return document


def test_musicxml_writes_six_eight_and_a_dotted_quarter_tempo():
    root = ET.fromstring(score_to_musicxml_text(six_eight_document(compound=True)))
    time = root.find(".//time")
    assert (time.find("beats").text, time.find("beat-type").text) == ("6", "8")
    metronome = root.find(".//metronome")
    assert metronome.find("beat-unit-dot") is not None and metronome.find("per-minute").text == "72"
    assert root.find(".//sound").get("tempo") == "108"  # playback stays in quarter notes
    plain = ET.fromstring(score_to_musicxml_text(six_eight_document()))
    assert plain.find(".//time/beat-type").text == "4" and plain.find(".//metronome/beat-unit-dot") is None


def test_midi_writes_a_six_eight_time_signature():
    payload = score_to_midi_bytes(six_eight_document(compound=True))
    assert b"\xff\x58\x04" + bytes((6, 3, 36, 8)) in payload
    assert b"\xff\x58\x04" + bytes((3, 2, 24, 8)) in score_to_midi_bytes(six_eight_document())


def test_only_bars_of_three_beats_can_be_six_eight():
    notes = [_note("n", 0.0, 0.5, 64)]
    document = build_score_document(notes, tempo_bpm=100.0, beats_per_measure=4)
    with pytest.raises(ScoreConstructionError):
        score_to_musicxml_text({**document, "compound": True})
    with pytest.raises(ScoreConstructionError):
        score_to_midi_bytes({**document, "compound": "yes"})


def test_saved_scores_record_the_compound_meter_and_reject_tampering(tmp_path):
    from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    assert document["schemaVersion"] == 19
    assert document["timing"]["compound"] is False
    for bad in (True, "6/8", None):  # this score has bars of four beats
        tampered = copy.deepcopy(document)
        tampered["timing"]["compound"] = bad
        with pytest.raises(ScoreArtifactValidationError):
            validate_score_artifact(tampered)
    older = copy.deepcopy(document)
    older["schemaVersion"] = 12
    older["percussion"].pop("gridUnit")  # from schema 19
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)  # schema 12 has no compound flag


@pytest.mark.skipif(not __import__("os").environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_six_eight_musicxml_validates_against_the_schema():
    import os

    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    text = score_to_musicxml_text(six_eight_document(compound=True))
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


# ---------------------------------------------------------------------------
# Without drums (cycle 59)


def bass_notes_six_eight(bars: int = 12, beat: float = 0.55, offset: float = 0.0):
    """Root on the downbeat, fifth on the and of beat 2, as (seconds, midi)."""
    return [
        note
        for bar in range(bars)
        for note in (((bar * 3) * beat + offset, 38), ((bar * 3 + 1.5) * beat + offset, 45))
    ]


def test_without_drums_the_bass_root_and_fifth_mark_six_eight():
    beats = times(12 * 3 + 4, 0.55)
    notes = bass_notes_six_eight()
    assert infer_compound(beats, drum_hits=[], bass_notes=notes) == "quarter"
    # Tracked quarters between the bass's eighths: the grid moves onto them.
    shifted = bass_notes_six_eight(offset=0.275)
    assert infer_compound(beats, drum_hits=[], bass_notes=shifted) == "quarter-offbeat"


def test_the_lower_bass_note_is_the_downbeat():
    beats = times(12 * 3 + 4, 0.55)
    # The low root sits on the and of beat 2 of the tracked bar: the downbeat
    # is half a beat off the tracked beats.
    notes = [(seconds, 45 if midi == 38 else 38) for seconds, midi in bass_notes_six_eight()]
    assert infer_compound(beats, drum_hits=[], bass_notes=notes) == "quarter-offbeat"


@pytest.mark.parametrize(
    "pattern",
    [
        (0.0,),  # a waltz bass on beat 1 only
        (0.0, 1.0, 2.0),  # a walking bass on every beat
        (0.0, 1.5, 1.0, 2.0),  # root and fifth plus beats 2 and 3 as often
    ],
)
def test_bass_lines_that_do_not_mark_six_eight_decide_nothing(pattern):
    beats = times(12 * 3 + 4, 0.55)
    notes = [((bar * 3 + step) * 0.55, 38 + index) for bar in range(12) for index, step in enumerate(pattern)]
    assert infer_compound(beats, drum_hits=[], bass_notes=notes) is None


def test_fast_three_beat_bars_carry_a_six_eight_note():
    from app.beat_grid import BeatGrid  # noqa: F401  (grids are optional here)
    from app.score_api import score_evidence_warnings

    base = {"warnings": []}
    evidence = {
        "beatsPerMeasure": 3, "compound": False, "beatGrid": None, "tempoBpm": 150.0, "meterSource": "drums-and-bass",
        "meterConfidence": 0.6, "tempoConfidence": 0.9, "tempoStable": True, "percussionEventCount": 0,
    }
    notes = score_evidence_warnings(base, evidence, single_draft_part_warning=False)
    assert any(note.startswith("Bars of three quick beats (150 per minute) could also be half of a 6/8 bar") for note in notes)
    for change in ({"tempoBpm": 110.0}, {"compound": True}, {"beatsPerMeasure": 4}):
        notes = score_evidence_warnings(base, {**evidence, **change}, single_draft_part_warning=False)
        assert not any("could also be half of a 6/8 bar" in note for note in notes)
