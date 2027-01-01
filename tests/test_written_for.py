"""A line of the score written for the instrument that plays it (Cycle 131)."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.score_construction import score_to_musicxml_text
from app.score_pipeline import part_for_instrument, score_export_document
from app.spelling import move_symbol
from app.written_for import INSTRUMENTS, WrittenForError, best_octave
from test_key_changes import _saved_document
from test_playing_techniques import _line
from test_score_notation import notation_node

CLASS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SCALE = (0, 2, 4, 5, 7, 9, 11)


def score(fifths: int = 0, low: int = 60, *, changes: dict[int, int] | None = None, source: str = "mix_melody") -> dict:
    """Eight bars that climb a major scale, with the tonic chord and a borrowed one in every bar."""
    changes = changes or {}
    measures, now = [], fifths
    for bar in range(8):
        now = changes.get(bar, now)
        tonic = now * 7 % 12
        name = {0: "C", 7: "G", 2: "D", 9: "A", 4: "E", 11: "B", 6: "F#", 5: "F", 10: "Bb", 3: "Eb", 8: "Ab", 1: "Db"}[tonic]
        notes = [
            {"id": f"n{bar}-{beat}", "startSeconds": bar * 2 + beat / 2, "endSeconds": bar * 2 + beat / 2 + 0.5,
             "midiNote": low + (tonic - low) % 12 + SCALE[(bar + beat) % 7], "confidence": 0.9, "sourceKind": source,
             "quantizedBeat": bar * 4.0 + beat, "quantizedEndBeat": bar * 4.0 + beat + 1, "tab": None}
            for beat in range(4)
        ]
        measures.append({"measureIndex": bar, "startSeconds": bar * 2.0, "endSeconds": bar * 2.0 + 2, "notes": notes,
                         "chordSymbol": None, "chordChanges": [{"beat": 0, "symbol": name}, {"beat": 2, "symbol": f"{name}m7/{name}"}]})
    return {
        "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "divisions": 480},
        "measures": measures,
        "scoreParts": [{"id": "melody"}],
        "tonality": {"keySignature": {"fifths": fifths, "mode": "ionian"},
                     "keyChanges": [{"startMeasure": bar, "keySignature": {"fifths": value, "mode": "ionian"}} for bar, value in changes.items()]},
    }


def xml(document: dict, instrument: str | None, part: str = "melody") -> tuple[ET.Element, dict]:
    export = part_for_instrument(document, part, instrument) if instrument else score_export_document(document)
    text = score_to_musicxml_text(export, only_part=part)
    schema_path = os.environ.get("POPEX_MUSICXML_XSD")
    if schema_path and Path(schema_path).is_file():
        from lxml import etree

        etree.XMLSchema(etree.parse(schema_path)).assertValid(etree.fromstring(text.encode()))
    return ET.fromstring(text), export.get("writtenFor") or {}


def pitches(root: ET.Element) -> list[int]:
    return [
        CLASS[item.findtext("step")] + int(item.findtext("alter") or 0) + 12 * (int(item.findtext("octave")) + 1)
        for item in root.iter("pitch")
    ]


def chords(root: ET.Element) -> list[str]:
    sign = {None: "", "1": "#", "-1": "b"}
    return [item.findtext("root/root-step") + sign[item.findtext("root/root-alter")] for item in root.iter("harmony")]


@pytest.mark.parametrize("fifths", range(-6, 7))
@pytest.mark.parametrize("instrument", INSTRUMENTS)
def test_what_is_written_sounds_as_the_score(instrument: str, fifths: int) -> None:
    document = score(fifths)
    concert, _ = xml(document, None)
    root, written = xml(document, instrument)
    transpose = root.find(".//transpose")
    down = 0 if transpose is None else int(transpose.findtext("chromatic")) + 12 * int(transpose.findtext("octave-change") or 0)
    assert down == -INSTRUMENTS[instrument].semitones
    assert [pitch + down - 12 * written["octave"] for pitch in pitches(root)] == pitches(concert)
    assert -6 <= int(root.findtext(".//fifths")) <= 6
    # The scale lies in the key it is written in, so it needs no more accidentals than before.
    assert len(root.findall(".//accidental")) == len(concert.findall(".//accidental")) == 0
    assert root.findtext(".//clef/sign") == ("F" if INSTRUMENTS[instrument].clef == "bass" else "G")


def test_a_song_in_b_major_reads_in_a_flat_for_an_alto_saxophone() -> None:
    root, _written = xml(score(5), "alto-saxophone")
    assert root.findtext(".//fifths") == "-4" and set(chords(root)) == {"Ab"}
    transpose = root.find(".//transpose")
    assert (transpose.findtext("diatonic"), transpose.findtext("chromatic")) == ("-6", "-9")
    plain, _written = xml(score(0), "alto-saxophone")
    transpose = plain.find(".//transpose")
    assert plain.findtext(".//fifths") == "3" and (transpose.findtext("diatonic"), transpose.findtext("chromatic")) == ("-5", "-9")
    tenor, _written = xml(score(0), "tenor-saxophone")
    transpose = tenor.find(".//transpose")
    assert [transpose.findtext(name) for name in ("diatonic", "chromatic", "octave-change")] == ["-1", "-2", "-1"]


def test_every_key_of_the_song_moves() -> None:
    root, _written = xml(score(0, changes={4: 2}), "trumpet")
    assert [item.text for item in root.iter("fifths")] == ["2", "4"]
    assert chords(root)[0] == "D" and chords(root)[-1] == "E"


def test_chords_move_with_their_bass_and_words_stay() -> None:
    assert move_symbol("Bbm7/F", 2) == "Cm7/G" and move_symbol("F#", 3) == "D#" and move_symbol("F#", -9) == "Eb"
    assert move_symbol("Am(add9)", 2) == "Bm(add9)" and move_symbol("G", 0) == "G"
    assert move_symbol("N.C.", 2) == "N.C." and move_symbol(None, 2) is None


def test_the_octave_follows_the_instrument() -> None:
    trumpet, alto = INSTRUMENTS["trumpet"], INSTRUMENTS["alto-saxophone"]
    assert best_octave([64, 67, 72], trumpet) == 0
    assert best_octave([45, 48, 50], trumpet) == 1  # a low voice
    assert best_octave([84, 86, 88], alto) == -1
    # One note outside in a hundred is not worth an octave.
    assert best_octave([64] * 99 + [40], trumpet) == 0
    _root, written = xml(score(0, low=43), "trumpet")
    assert written["octave"] == 1


@pytest.mark.parametrize("instrument, line, stray, written", (("trombone", 84, 33, 21), ("baritone-saxophone", 45, 107, 116)))
def test_a_stray_note_far_from_the_line_can_still_be_written(instrument: str, line: int, stray: int, written: int) -> None:
    document = score()
    notes = [note for measure in document["measures"] for note in measure["notes"]]
    for note in notes:
        note["midiNote"] = line
    notes[-1]["midiNote"] = stray
    root, _told = xml(document, instrument)
    assert pitches(root)[-1] == written and pitches(root)[0] not in (line, written)


def test_only_single_lines_can_be_written_for_an_instrument() -> None:
    for part, instrument in (("accompaniment", "trumpet"), ("bass-tab", "trumpet"), ("guitar-tab", "trumpet"), ("melody", "kazoo"), ("lead-vocal", "trumpet")):
        with pytest.raises(WrittenForError):
            part_for_instrument(score(), part, instrument)
    assert xml(score(source="vocals"), "horn", "lead-vocal")[0].findtext(".//part-name") == "Lead vocal for Horn in F"


def test_the_bass_part_can_be_written_for_another_instrument() -> None:
    bass = _line(notes={0.0: {"into": "legato"}, 1.0: {"played": "tap"}, 1.5: {"played": "accent"}})
    sounding = [note["midiNote"] for note in bass["measures"][0]["notes"] if note["tab"]]
    root, told = xml(bass, "tuba", "bass-tab")
    assert root.findtext(".//part-name") == "Bass for Tuba" and told["octave"] == 0 and len(root.findall("part")) == 1
    assert pitches(root)[:3] == sounding[:3]
    assert root.find(".//staff-details") is None and root.find(".//technical") is None and root.find(".//accent") is not None
    assert [slur.get("type") for slur in root.iter("slur")] == ["start", "stop"]  # a hammer-on is slurred
    low, _told = xml(bass, "double-bass", "bass-tab")
    assert pitches(low)[:3] == [pitch + 12 for pitch in sounding[:3]]
    assert low.findtext(".//transpose/octave-change") == "-1" and low.findtext(".//transpose/chromatic") == "0"


def test_the_bass_part_remembers_its_own_instrument() -> None:
    result = notation_node('''
const pick=t.element("notation-instrument"),show=async name=>{t.element("notation-part").value=name;await t.show();return pick.value;};
const melody=await show("melody"),bass=await show("bass-tab");
pick.value="tuba";pick.listeners.change();for(let i=0;i<40;i++)await new Promise(resolve=>setImmediate(resolve));
const words=t.element("notation-rendered").textContent;
console.log(JSON.stringify({melody,bass,words,kept}));
''', audio_setup='''
global.kept={"popex-notation-instrument":"tuba"};global.localStorage={getItem:key=>kept[key]??null,setItem:(key,value)=>{kept[key]=value;}};
parts=[{id:"melody",name:"Melody",instruments:true},{id:"bass-tab",name:"Bass with TAB",instruments:true}];
const plain=global.fetch;global.fetch=async url=>{const answer=await plain(url);if(!url.includes("/score/saved?"))return answer;return new Response(JSON.stringify({...await answer.json(),instruments:[{id:"tuba",name:"Tuba"}]}));};
''')
    assert result["melody"] == "tuba" and result["bass"] == "" and "Bass for Tuba" in result["words"]
    assert result["kept"] == {"popex-notation-instrument": "tuba", "popex-notation-instrument-bass": "tuba"}


def test_the_download_takes_an_instrument(tmp_path) -> None:
    settings, job_id, document = _saved_document(tmp_path)
    url = f"/api/jobs/{job_id}/score/saved"
    with TestClient(create_app(settings)) as client:
        saved = client.get(url).json()
        assert {"id": "clarinet", "name": "Clarinet in B♭"} in saved["instruments"]
        parts = {item["id"]: item.get("instruments") for item in saved["exportParts"]}
        line = next(part for part, can in parts.items() if can)
        got = client.get(f"{url}/download?format=musicxml&part={line}&instrument=clarinet")
        assert got.status_code == 200 and ' - for Clarinet in Bb.musicxml"' in got.headers["content-disposition"]
        assert int(got.headers["x-popex-octaves-moved"]) in range(-2, 3) and "Clarinet in B♭" in got.text
        for wrong in (f"part={line}&instrument=kazoo", "instrument=clarinet"):
            assert client.get(f"{url}/download?format=musicxml&{wrong}").status_code == 422
        plain = client.get(f"{url}/download?format=musicxml&part={line}")
        assert "x-popex-octaves-moved" not in plain.headers and "<transpose>" not in plain.text
        assert client.get(url).json()["createdAt"] == document["createdAt"]


def test_the_page_offers_instruments_for_a_single_line_and_remembers_the_choice() -> None:
    result = notation_node('''
const kept={};global.localStorage={getItem:key=>kept[key]??null,setItem:(key,value)=>{kept[key]=value;}};
const box=t.element("notation-instrument-choice"),pick=t.element("notation-instrument"),whole=box.hidden;
t.element("notation-part").value="melody";await t.show();const line=box.hidden,names=pick.options.map(item=>item.value);
pick.value="alto-saxophone";pick.listeners.change();for(let i=0;i<40;i++)await new Promise(resolve=>setImmediate(resolve));
const shown=requested.filter(url=>url.includes("/download?")).at(-1),words=t.element("notation-rendered").textContent;
t.element("notation-part").value="drums";await t.show();
console.log(JSON.stringify({whole,line,names,shown,words,kept:Object.values(kept),drums:box.hidden,last:requested.filter(url=>url.includes("/download?")).at(-1)}));
''', audio_setup='''
parts=[{id:"melody",name:"Melody",instruments:true},{id:"drums",name:"Drums"}];
const plain=global.fetch;global.fetch=async url=>{const answer=await plain(url);if(!url.includes("/score/saved?"))return answer.headers.set("X-PopEx-Octaves-Moved","1"),answer;return new Response(JSON.stringify({...await answer.json(),instruments:[{id:"alto-saxophone",name:"Alto saxophone in E♭"}]}));};
''')
    assert result["whole"] is True and result["line"] is False and result["drums"] is True
    assert result["names"] == ["", "alto-saxophone"] and result["kept"] == ["alto-saxophone"]
    assert "part=melody&instrument=alto-saxophone" in result["shown"] and "instrument" not in result["last"]
    assert "Melody for Alto saxophone in E♭" in result["words"]
    assert "It sounds an octave higher than in the recording" in result["words"]
