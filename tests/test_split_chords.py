"""A chord that is written in several tied pieces stays a chord in every piece (Cycle 265)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from app.score_construction import _DIVISIONS, _lane_elements, _write_measure_voices

ROOT = Path(__file__).resolve().parents[1]


def fragment(start: float, end: float, midi: int) -> dict:
    return {
        "id": f"{start}-{midi}", "localStartBeat": start, "localEndBeat": end, "midiNote": midi, "tieStop": False, "tieStart": False,
        "spelled": ({58: "A", 60: "C", 64: "E", 67: "G"}[midi], 0),
    }  # fmt: skip


# A held chord that ends on the last third of beat 2, after which another note completes the triplet.
CHORD = [fragment(0, 5 / 3, midi) for midi in (60, 64, 67)] + [fragment(5 / 3, 2, 58)]


def test_every_piece_holds_the_whole_chord() -> None:
    elements = [item for item in _lane_elements(CHORD, 4 * _DIVISIONS) if item["kind"] == "note"]
    third = _DIVISIONS // 3
    pieces = [(0, 3 * third), (3 * third, 5 * third)]
    chord = [(item["start"], item["end"], item["fragment"]["midiNote"], item["chord"]) for item in elements[:6]]
    assert chord == [(*piece, midi, midi != 60) for piece in pieces for midi in (60, 64, 67)]
    assert [(item["tieStop"], item["tieStart"]) for item in elements[:6]] == [(False, True)] * 3 + [(True, False)] * 3
    assert [item["tuplet"] for item in elements] == [None] * 3 + ["start", None, None, "stop"]


def written(fragments: list[dict]) -> list[tuple[int, int, str]]:
    """What a reader finds: a chord note starts with the note before it."""
    measure, place, before, notes = ET.Element("measure"), 0, 0, []
    _write_measure_voices(measure, [(1, fragments, 1, False)], 4 * _DIVISIONS)
    for item in measure:
        length = int(item.findtext("duration"))
        if item.find("chord") is None:
            before, place = place, place + length
        if item.find("pitch") is not None:
            notes.append((before, before + length, item.findtext("pitch/step")))
    return notes


def test_a_reader_finds_no_note_twice_in_a_chord() -> None:
    notes = written(CHORD)
    assert len({(start, step) for start, _end, step in notes}) == len(notes) == 7
    assert all(len({end for at, end, _step in notes if at == start}) == 1 for start, _end, _step in notes)


def _script():
    spec = importlib.util.spec_from_file_location("check_in_musescore", ROOT / "scripts" / "check_in_musescore.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_musescore_check_reads_scores_and_midi(tmp_path: Path) -> None:
    tool, score, midi = _script(), tmp_path / "a.musicxml", tmp_path / "a.mid"
    note = "<note>{chord}<pitch><step>{step}</step><octave>4</octave></pitch><duration>{length}</duration>{tie}</note>"
    bar = [("C", 2, "", ""), ("E", 2, "<chord/>", ""), ("G", 1, "", '<tie type="start"/>'), ("G", 1, "", '<tie type="stop"/>')]
    body = "".join(note.format(step=step, length=length, chord=chord, tie=tie) for step, length, chord, tie in bar)
    again = "<backup><duration>3</duration></backup>" + note.format(step="C", length=1, chord="", tie="")
    score.write_text(f'<score-partwise><part id="P1"><measure><attributes><divisions>1</divisions></attributes>{body}{again}</measure></part></score-partwise>')
    starts, held = tool.written(score)
    assert sorted((item.place, item.pitch) for item in starts) == [(0, 60), (0, 64), (24, 60), (48, 67)]
    assert [(item.place, item.pitch) for item in held.elements()] == [(24, 60)]
    track = bytes([0, 0x90, 60, 80, 0, 64, 80, 96, 60, 0, 0, 0x99, 36, 80, 0, 0xFF, 0x2F, 0])
    midi.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 96) + b"MTrk" + struct.pack(">I", len(track)) + track)
    assert sorted(tool.heard(midi)) == [(0, 60, False), (0, 64, False), (24, 36, True)]
