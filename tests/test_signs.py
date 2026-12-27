"""Names of notes, chords and keys have the flats and sharps of printed music (Cycle 323)."""

from __future__ import annotations

import json

from test_roll_corrections import SONG, _roll
from app.score_construction import parse_chord_symbol


def test_only_flats_and_sharps_become_signs() -> None:
    names = ["Bb7", "F#m7b5", "C7#9", "C7b9(#11)", "Dbm(maj7)/Ab", "Abdim", "Bbaug?", "Bb major", "G# minor", "Eb Dorian", "A#3", "Bb-1", "B", "Am7", "Cadd9", "G6/B", "C then Bb", "D Aeolian", ""]
    result = _roll(f"console.log(JSON.stringify({json.dumps(names)}.map(R.signs)));")
    assert result == ["B♭7", "F♯m7♭5", "C7♯9", "C7♭9(♯11)", "D♭m(maj7)/A♭", "A♭dim", "B♭aug?", "B♭ major", "G♯ minor", "E♭ Dorian", "A♯3", "B♭-1", "B", "Am7", "Cadd9", "G6/B", "C then B♭", "D Aeolian", ""]


def test_a_chord_reads_the_same_everywhere_and_is_typed_with_letters() -> None:
    song = {**SONG, "measures": [{**SONG["measures"][0], "chordSymbol": "Bb7", "doubtfulChords": [{"beat": 0, "others": ["F#m7b5"]}]}, SONG["measures"][1]]}
    result = _roll(f"""
t.setDetail("s",{json.dumps(song)});const detail={json.dumps(song)};R.rollChoices.set("s","chord:0");const panel=R.renderRollPanel(job,detail);
console.log(JSON.stringify({{panel,page:t.renderScore(job),sent:R.chordOperation(detail,0,[{{beat:0,value:"Bbm7"}}])}}));
""")
    assert "<strong>B♭7</strong> bar 1" in result["panel"] and 'value="Bb7"' in result["panel"]
    # The button sends the name the score knows.
    assert 'data-symbol="F#m7b5" aria-label="Write F♯m7♭5 instead">F♯m7♭5</button>' in result["panel"]
    assert ">B♭7?</text>" in result["page"] and ">Bb7" not in result["page"]
    assert result["sent"]["operation"]["symbol"] == "Bbm7" and result["sent"]["done"] == "Bar 1 now has B♭m7."
    assert parse_chord_symbol("B♭m7") == parse_chord_symbol("Bbm7") is not None


def test_a_note_has_one_name_in_a_key_with_flats() -> None:
    flat = {**SONG, "tonality": {"keySignature": {"fifths": -2}}, "measures": [{**SONG["measures"][0], "notes": [{**SONG["measures"][0]["notes"][0], "midiNote": 58, "noteName": "Bb3"}]}]}
    result = _roll(f"""
const detail={json.dumps(flat)};t.setDetail("s",detail);t.setEdit("s");console.log(JSON.stringify({{html:t.renderScore(job)}}));
""")
    assert 'aria-label="Delete B♭3"' in result["html"] and "A♯3" not in result["html"] and "A#3" not in result["html"]
