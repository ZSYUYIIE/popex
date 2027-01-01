"""Playing techniques of fretted notes, written by a musician (Cycle 426)."""

from __future__ import annotations

import copy
import json
import os
from xml.etree import ElementTree

import pytest

from app.playing_techniques import ARTICULATIONS
from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, correction_step, new_operation, note_step, validate_operation
from app.score_pipeline import score_export_document
from test_copy_drums import _groove_song
from test_old_drafts import _draft
from test_roll_corrections import _roll

# A bass: string 1 is G2 (43), string 2 is D2 (38). Every note is half a beat long.
LINE = [(0.0, 48, 1, 5), (0.5, 50, 1, 7), (1.0, 48, 1, 5), (1.5, 43, 1, 0), (2.0, 40, 2, 2), (2.5, 40, 2, 2), (3.0, 45, 2, 7), (3.5, 47, 2, 9)]


def _line(version: int = 27, notes: dict[float, dict] | None = None, length: float = 0.5) -> dict:
    items = [
        {"beat": beat, "durationBeats": length, "midiNote": midi, "string": string, "fret": fret,
         **({"technique": {"played": None, "into": None, **notes[beat]}} if notes and beat in notes else {})}
        for beat, midi, string, fret in LINE
    ]
    empty = {"op": "set_bar_notes", "target": {"measureIndex": 1}, "line": "mix_bass", "notes": []}
    step = correction_step([{"op": "set_bar_notes", "target": {"measureIndex": 0}, "line": "mix_bass", "notes": items}])
    return apply_corrections(_draft(version), [*step, *correction_step([empty])])[0]


def _at(document: dict, beat: float) -> dict:
    return next(note for note in document["measures"][0]["notes"] if note["sourceKind"] == "mix_bass" and note["quantizedBeat"] == beat)


def _set(beat: float, document: dict, played: str | None = None, into: str | None = None) -> dict:
    return {"op": "set_technique", "target": {"noteId": _at(document, beat)["id"]}, "played": played, "into": into}


def _bass(document: dict) -> ElementTree.Element:
    text = score_to_musicxml_text(score_export_document(document))
    assert "popex-note" not in text
    return next(part for part in ElementTree.fromstring(text).iter("part") if part.find(".//staff-details") is not None)


def _on_strings(part: ElementTree.Element) -> list[ElementTree.Element]:
    return [note for note in part.find("measure").iter("note") if note.findtext("staff") == "2" and note.find("rest") is None]


def test_only_the_named_techniques_are_taken() -> None:
    target = {"noteId": "n"}
    good = validate_operation({"op": "set_technique", "target": target, "played": "tap", "into": "legato"})
    assert (good["played"], good["into"]) == ("tap", "legato")
    for played, into in (("slap", None), (None, "tap"), (1, None), (["tap"], None), (None, True)):
        with pytest.raises(CorrectionError):
            validate_operation({"op": "set_technique", "target": target, "played": played, "into": into})
    with pytest.raises(CorrectionError):
        validate_operation({"op": "set_technique", "target": target, "played": "tap"})


def test_hammer_ons_and_pull_offs_follow_the_frets() -> None:
    part = _bass(_line(notes={0.0: {"into": "legato"}, 0.5: {"played": "tap", "into": "legato"}, 3.0: {"into": "slide"}}))
    notes = _on_strings(part)
    assert notes[0].find(".//hammer-on[@type='start']").text == "H"
    assert notes[1].find(".//hammer-on[@type='stop']") is not None and notes[1].find(".//tap") is not None
    assert notes[1].find(".//pull-off[@type='start']").text == "P" and notes[2].find(".//pull-off[@type='stop']") is not None
    assert [slide.get("type") for slide in part.iter("slide")] == ["start", "stop"] * 2  # on the staff and on the strings
    assert all(note.find(".//tap") is None for note in part.iter("note") if note.findtext("staff") == "1")


def test_each_way_of_playing_reaches_the_file_once() -> None:
    ways = ["tap", "harmonic", "bend_half", "bend_full", "vibrato", "muted", "palm_mute", "palm_mute"]
    part = _bass(_line(notes={index / 2: {"played": played} for index, played in enumerate(ways)}))
    notes = _on_strings(part)
    for index, path in enumerate((".//tap", ".//harmonic")):
        assert [note for note in part.iter("note") if note.find(path) is not None] == [notes[index]]
    assert [item.text for item in part.iter("bend-alter")] == ["1", "2"]
    assert notes[4].find(".//wavy-line[@type='stop']") is not None
    assert [note.findtext("notehead") for note in notes] == [None] * 5 + ["x"] + [None] * 2
    bar = list(part.find("measure"))
    marks = [(bar.index(item), item.findtext(".//words"), item.find(".//dashes").get("type")) for item in bar if item.find(".//dashes") is not None]
    assert marks == [(bar.index(notes[6]) - 1, "P.M.", "start"), (bar.index(notes[7]) + 1, None, "stop")]


def test_a_tied_note_is_struck_once_and_goes_on_from_its_end() -> None:
    corrected = _line(notes={0.0: {"played": "tap"}})
    first, second = _at(corrected, 0.0), _at(corrected, 1.0)
    for beat in (0.5, 1.5, 2.0, 2.5, 3.0, 3.5):
        corrected["measures"][0]["notes"].remove(_at(corrected, beat))
    second.update(quantizedBeat=3.0, quantizedEndBeat=3.5, midiNote=50, tab={**second["tab"], "fret": 7})
    first.update(quantizedEndBeat=2.5, quantizedDurationBeats=2.5, technique={"played": "tap", "into": "legato"})
    chain = _on_strings(_bass(corrected))
    assert len(chain) == 3 and chain[1].find("tie[@type='stop']") is not None
    assert [note.find(".//tap") is not None for note in chain] == [True, False, False]
    assert [note.find(".//hammer-on[@type='start']") is not None for note in chain] == [False, True, False]


@pytest.mark.parametrize("version", (12, 27))
def test_a_correction_sets_and_takes_back_a_technique(version: int) -> None:
    draft = _draft(version)
    note = next(note for measure in draft["measures"] for note in measure["notes"] if (note.get("tab") or {}).get("status") == "assigned")
    target = {"noteId": note["id"]}
    on = new_operation({"op": "set_technique", "target": target, "played": "palm_mute", "into": None})
    off = new_operation({"op": "set_technique", "target": target, "played": None, "into": None})
    corrected, report = apply_corrections(draft, [on])
    validate_score_artifact(corrected)
    found = next(item for measure in corrected["measures"] for item in measure["notes"] if item["id"] == note["id"])
    assert found["technique"] == {"played": "palm_mute", "into": None} and "technique" not in note
    assert note["id"] in report["notes"]
    back, report = apply_corrections(draft, [on, off])
    assert not report["notes"]
    assert score_to_musicxml_text(score_export_document(back)) == score_to_musicxml_text(score_export_document(draft))
    assert score_to_midi_bytes(score_export_document(corrected)) == score_to_midi_bytes(score_export_document(draft))


def test_a_note_goes_on_only_to_another_fret_of_its_string() -> None:
    base = _line()
    for beat, fits in ((0.0, True), (1.5, False), (2.0, False), (2.5, True), (3.5, False)):  # 1.5 is the last on its string
        _corrected, report = apply_corrections(base, [new_operation(_set(beat, base, into="legato"))])
        assert bool(report["applied"]) is fits, beat
    melody = next(note for measure in base["measures"] for note in measure["notes"] if not note.get("tab"))
    off_strings = {"op": "set_technique", "target": {"noteId": melody["id"]}, "played": "tap", "into": None}
    assert not apply_corrections(base, [new_operation(off_strings)])[1]["applied"]


def test_several_notes_take_a_technique_at_one_press_and_keep_it_when_moved() -> None:
    base = _line()
    step = note_step([_set(beat, base, played="palm_mute") for beat in (0.0, 0.5, 1.0)])
    higher = {"op": "set_pitch", "target": {"noteId": _at(base, 0.0)["id"]}, "midiNote": 49}
    corrected, report = apply_corrections(base, [*step, new_operation(higher)])
    assert len(report["applied"]) == 4
    assert [_at(corrected, beat)["technique"]["played"] for beat in (0.0, 0.5, 1.0)] == ["palm_mute"] * 3


def test_copying_a_bar_copies_its_techniques() -> None:
    base = _line(notes={0.0: {"into": "legato"}})
    plain = _line()
    items = [{"beat": beat, "durationBeats": 0.5, "midiNote": midi, "string": string, "fret": fret} for beat, midi, string, fret in LINE]
    again = correction_step([{"op": "set_bar_notes", "target": {"measureIndex": 0}, "line": "mix_bass", "notes": items}])
    assert "technique" not in _at(apply_corrections(base, again)[0], 0.0)
    items[0]["technique"] = {"played": None, "into": "legato"}
    again = correction_step([{"op": "set_bar_notes", "target": {"measureIndex": 0}, "line": "mix_bass", "notes": items}])
    assert _at(apply_corrections(plain, again)[0], 0.0)["technique"]["into"] == "legato"


def test_a_made_up_technique_is_refused_in_a_saved_score() -> None:
    corrected = copy.deepcopy(_line())
    _at(corrected, 0.0)["technique"] = {"played": "slap", "into": None}
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(corrected)


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_techniques_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    ways = ["tap", "harmonic", "bend_half", "bend_full", "vibrato", "muted", "palm_mute", "palm_mute"]
    notes = {index / 2: {"played": played, "into": ("legato", "slide")[index % 2]} for index, played in enumerate(ways)}
    for document in (_line(notes=notes), _with_melody("accent")[1]):
        text = score_to_musicxml_text(score_export_document(document))
        assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log


def test_the_page_offers_what_fits_the_notes() -> None:
    song = _groove_song()

    def at(place: int, fret: int) -> dict:
        tab = {"instrument": "bass", "status": "assigned", "string": 2, "fret": fret}
        return {"id": f"n{place}", "midiNote": 38 + fret, "noteName": "D2", "sourceKind": "bass", "quantizedBeat": place,
                "quantizedEndBeat": place + 1, "quantizedDurationBeats": 1, "tab": tab}

    song["measures"][0]["notes"] = [at(0, 3), at(1, 5), at(3, 5)]
    song["measures"][1]["notes"] = [at(5, 7)]
    result = _roll(f"const g={json.dumps(song)};" + """
t.setDetail("s",g);const [a,b,c]=g.measures[0].notes,last=g.measures[1].notes[0];
a.technique={played:"tap",into:null};
const said=(item,change)=>R.rollOperation(g,item,change);R.rollChoices.set("s","n0");
console.log(JSON.stringify({joined:said(a,"into:legato"),plain:said(a,"played:"),same:said(b,"into:slide"),across:said(c,"into:slide"),end:said(last,"into:slide"),panel:R.renderRollPanel(job,g),
all:R.groupOperations(g,[a,b,c,last].map(note=>({note,index:0})),"into:slide"),muted:R.groupOperations(g,[a,b].map(note=>({note,index:0})),"played:palm_mute"),copied:R.copiedBars(g,0,1,1,1,"bass")}));
""")
    assert result["joined"]["operation"] == {"op": "set_technique", "target": {"noteId": "n0"}, "played": "tap", "into": "legato"}
    assert result["plain"]["operation"]["played"] is None
    assert result["same"] is None and result["end"] is None  # the same fret, and nothing after
    assert result["across"]["operation"]["into"] == "slide"
    assert 'value="played:tap" selected' in result["panel"] and 'value="into:legato"' in result["panel"]
    assert [item["target"]["noteId"] for item in result["all"]["operations"]] == ["n0", "n3"]
    assert result["muted"]["said"] == "2 notes are now palm muted. Undo takes all of them back."
    assert result["copied"][0]["notes"][0]["technique"] == {"played": "tap", "into": None}
    for made in (result["joined"]["operation"], *result["all"]["operations"], result["copied"][0]):
        assert validate_operation(made)


def _with_melody(played: str | None) -> tuple[dict, dict]:
    draft = _draft(27)
    melody = [note for measure in draft["measures"] for note in measure["notes"] if not note.get("tab")]
    step = note_step([{"op": "set_technique", "target": {"noteId": note["id"]}, "played": played, "into": None} for note in melody])
    return draft, apply_corrections(draft, step)[0]


@pytest.mark.parametrize("played, sign", (
    ("staccato", "articulations/staccato"), ("tenuto", "articulations/tenuto"), ("accent", "articulations/accent"),
    ("marcato", "articulations/strong-accent"), ("trill", "ornaments/trill-mark"), ("mordent", "ornaments/mordent"),
    ("upper_mordent", "ornaments/inverted-mordent"), ("turn", "ornaments/turn"), ("fermata", "fermata"),
))
def test_every_note_can_have_a_sign(played: str, sign: str) -> None:
    _plain, corrected = _with_melody(played)
    validate_score_artifact(corrected)
    root = ElementTree.fromstring(score_to_musicxml_text(score_export_document(corrected)))
    heads = [note for part in root.iter("part") if part.find(".//staff-details") is None for note in part.iter("note")
             if note.find("pitch") is not None and note.find("chord") is None]
    other = "start" if played == "fermata" else "stop"  # a fermata stands at the last of tied notes
    assert heads and all((note.find(f"notations/{sign}") is not None) == (note.find(f"tie[@type='{other}']") is None) for note in heads)
    assert not any(note.find("chord") is not None and note.find(f"notations/{sign}") is not None for note in root.iter("note"))


def test_an_accent_on_a_bass_note_stands_on_the_staff_and_goes_along_to_another_line() -> None:
    base = _line(notes={0.0: {"played": "accent"}, 0.5: {"played": "tap"}})
    found = [note.findtext("staff") for note in _bass(base).iter("note") if note.find(".//accent") is not None]
    assert found == ["1"]
    moves = [{"op": "set_line", "target": {"noteId": _at(base, beat)["id"]}, "line": "mix_melody"} for beat in (0.0, 0.5)]
    moved, report = apply_corrections(base, note_step(moves))
    assert len(report["applied"]) == 2
    validate_score_artifact(moved)
    techniques = {note["id"]: note.get("technique") for note in moved["measures"][0]["notes"]}
    assert techniques[_at(base, 0.0)["id"]] == {"played": "accent", "into": None} and techniques[_at(base, 0.5)["id"]] is None


@pytest.mark.parametrize("part", ("melody", "accompaniment", "bass-tab", "drums"))
def test_every_part_opens_alone_when_the_bass_has_techniques(part: str) -> None:
    document = score_export_document(_line(notes={0.0: {"into": "legato"}, 0.5: {"played": "tap"}}))
    text = score_to_musicxml_text(document, only_part=part)
    assert text.count("<part ") == 1 and "popex-note" not in text and ("<tap" in text) == (part == "bass-tab")


def test_the_page_offers_every_note_its_articulations() -> None:
    song = _groove_song()
    song["measures"][0]["notes"] = [{"id": "m", "midiNote": 60, "noteName": "C4", "sourceKind": "mix_melody", "quantizedBeat": 0,
                                     "quantizedEndBeat": 1, "quantizedDurationBeats": 1, "tab": None}]
    result = _roll(f"const g={json.dumps(song)};" + """
t.setDetail("s",g);R.rollChoices.set("s","m");const m=g.measures[0].notes[0];
console.log(JSON.stringify({panel:R.renderRollPanel(job,g),short:R.rollOperation(g,m,"played:staccato"),tap:R.rollOperation(g,m,"played:tap"),slide:R.rollOperation(g,m,"into:slide")}));
""")
    assert result["short"]["operation"]["played"] == "staccato" and result["tap"] is None and result["slide"] is None
    assert all(f'value="played:{sign}"' in result["panel"] for sign in ARTICULATIONS)
    assert "played:tap" not in result["panel"] and "into:slide" not in result["panel"]
    assert 'aria-label="On to the next note of the line" disabled' in result["panel"]  # nothing follows
