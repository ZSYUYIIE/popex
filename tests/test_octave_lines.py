"""8va lines over passages far above the staff (Cycle 439)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

from app.score_construction import score_to_midi_bytes, score_to_musicxml_text
from app.score_pipeline import part_for_instrument, score_export_document
from test_grace_notes import _song

# E5 C6, then a run up to C7 and back, and down to C5.
HIGH = (76, 84, 91, 93, 95, 96, 93, 91, 91, 88, 86, 84, 79, 76, 72, 72)


def _eighths(pitches, line: str = "mix_melody") -> dict:
    return _song([(index * 0.5, 0.5, midi, None) for index, midi in enumerate(pitches) if midi], line)


def _shifts(document: dict) -> list[tuple]:
    """``(part, kind, staff, the pitch beside it)``: the next note after a start, the one before after an end."""
    found = []
    for part in ElementTree.fromstring(score_to_musicxml_text(score_export_document(document))).iter("part"):
        for measure in part.iter("measure"):
            items = list(measure)
            for index, item in enumerate(items):
                if (shift := item.find("direction-type/octave-shift")) is not None:
                    beside = items[index + (1 if shift.get("type") == "down" else -1)]
                    found.append((part.get("id"), shift.get("type"), item.findtext("staff"),
                                  beside.findtext("pitch/step") + beside.findtext("pitch/octave")))
    return found


def test_a_passage_far_above_the_staff_is_written_an_octave_lower() -> None:
    document = _eighths(HIGH)
    assert _shifts(document) == [("P1", "down", "1", "C6"), ("P1", "stop", "1", "C6")]
    # The pitches in the file stay those that sound.
    assert "<octave>7</octave>" in score_to_musicxml_text(score_export_document(document))


def test_two_far_notes_or_a_melody_near_the_staff_have_no_line() -> None:
    assert _shifts(_eighths((76, 84, 91, 93, 88, 84, 84, 76))) == []
    assert _shifts(_eighths((72, 76, 79, 84, 86, 88, 84, 79) * 2)) == []


def test_a_line_for_a_flute_keeps_its_ledger_lines() -> None:
    written = part_for_instrument(_eighths(HIGH), "melody", "flute")
    assert "octave-shift" not in score_to_musicxml_text(written, only_part="melody")


def test_a_line_ends_before_a_low_note() -> None:
    assert [kind for _part, kind, _staff, _note in _shifts(_eighths((91, 93, 95, 60, 91, 93, 95, 60)))] == ["down", "stop"] * 2


def test_a_bass_high_on_the_neck_has_it_on_the_staff_and_not_on_the_tab() -> None:
    shifts = _shifts(_eighths((50, 55, 57, 59, 60, 62, 60, 59), "mix_bass"))
    assert [(kind, staff) for _part, kind, staff, _note in shifts] == [("down", "1"), ("stop", "1")]


def test_the_sound_is_the_same_without_it(monkeypatch: pytest.MonkeyPatch) -> None:
    document = score_export_document(_eighths(HIGH))
    sound = score_to_midi_bytes(document)
    monkeypatch.setattr("app.score_construction.write_octave_lines", lambda root: None)
    assert score_to_midi_bytes(document) == sound and "octave-shift" not in score_to_musicxml_text(document)


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 4.0 schema")
def test_octave_lines_validate_against_musicxml_schema() -> None:
    etree = pytest.importorskip("lxml.etree")
    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    schema.assertValid(etree.fromstring(score_to_musicxml_text(score_export_document(_eighths(HIGH))).encode()))


_TREE = """
class Item{constructor(name,attributes={},children=[],text=""){Object.assign(this,{localName:name,attributes,children:[],text,parentNode:null});for(const child of children)this.append(child)}
get textContent(){return this.text+this.children.map(item=>item.textContent).join("")}
get firstChild(){return this.children[0]||null}
get nextSibling(){return this.parentNode.children[this.parentNode.children.indexOf(this)+1]||null}
getAttribute(name){return this.attributes[name]??null}setAttribute(name,value){this.attributes[name]=value}
append(item){this.insertBefore(item,null)}
insertBefore(item,before){this.children.splice(before?this.children.indexOf(before):this.children.length,0,item);item.parentNode=this}
after(item){this.parentNode.insertBefore(item,this.nextSibling)}
remove(){this.parentNode.children.splice(this.parentNode.children.indexOf(this),1)}
replaceWith(item){this.parentNode.insertBefore(item,this);this.remove()}
cloneNode(){return new Item(this.localName,{...this.attributes},this.children.map(item=>item.cloneNode()),this.text)}
getElementsByTagName(name){return this.children.flatMap(item=>[...(item.localName===name?[item]:[]),...item.getElementsByTagName(name)])}}
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is needed")
@pytest.mark.parametrize("start, end, expected", (
    (1, 4, [["down", "n"], ["n"], ["n", "stop", "n"], ["n"]]),
    (1, 1, [["down", "n", "stop"]]),
    (2, 2, [["attributes", "down", "n", "stop"]]),
    (2, 3, [["attributes", "down", "n"], ["n", "stop", "n"]]),
    (4, 4, [["attributes", "n"]]),
))
def test_some_bars_shown_alone_keep_the_line(start: int, end: int, expected: list) -> None:
    source = (Path(__file__).resolve().parents[1] / "app/static/score-notation.js").read_text(encoding="utf-8")
    function = source[source.index("  function keepBars("):source.index("  async function reload(")]
    script = _TREE + function + f"""
const n=()=>new Item("note",{{}},[new Item("staff",{{}},[],"1")]);
const shift=type=>new Item("direction",{{}},[new Item("direction-type",{{}},[new Item("octave-shift",{{type}})]),new Item("staff",{{}},[],"1")]);
const bar=(number,items)=>new Item("measure",{{number}},items);
const score=new Item("score",{{}},[new Item("part",{{}},[bar("1",[new Item("attributes"),shift("down"),n()]),bar("2",[n()]),bar("3",[n(),shift("stop"),n()]),bar("4",[n()])])]);
keepBars(score,{start},{end});
console.log(JSON.stringify(score.getElementsByTagName("measure").map(measure=>measure.children.map(item=>item.localName==="note"?"n":item.getElementsByTagName("octave-shift")[0]?.getAttribute("type")??item.localName))));
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    found = json.loads(done.stdout)
    assert [[item for item in bar if start > 1 or item != "attributes"] for bar in found] == expected
