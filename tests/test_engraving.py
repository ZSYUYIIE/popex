"""Rhythms are written with rests, tied values and beams, and sound the same (Cycle 83)."""

from __future__ import annotations

import copy
import random
import xml.etree.ElementTree as ET

import pytest

from app import score_construction
from app.engraving import engrave_rhythm
from app.score_construction import build_score_document, score_to_musicxml_text

DIV = 480
TYPES = {"whole": 4.0, "half": 2.0, "quarter": 1.0, "eighth": 0.5, "16th": 0.25, "32nd": 0.125}


def bar_xml(*items, meter: int = 4, compound: bool = False) -> ET.Element:
    """One engraved bar from ``(kind, quarter notes)`` items: a pitch letter, ``-`` for space, ``x`` a drum."""
    root = ET.Element("score-partwise")
    measure = ET.SubElement(ET.SubElement(root, "part", id="P1"), "measure", number="1")
    for kind, length in items:
        ticks = str(round(length * DIV))
        if kind == "-":
            ET.SubElement(ET.SubElement(measure, "forward"), "duration").text = ticks
            continue
        note = ET.SubElement(measure, "note")
        if kind == "x":
            sound = ET.SubElement(note, "unpitched")
            ET.SubElement(sound, "display-step").text = "C"
            ET.SubElement(sound, "display-octave").text = "5"
        else:
            pitch = ET.SubElement(note, "pitch")
            ET.SubElement(pitch, "step").text = kind
            ET.SubElement(pitch, "octave").text = "4"
        ET.SubElement(note, "duration").text = ticks
        ET.SubElement(note, "voice").text = "1"
    engrave_rhythm(root, divisions=DIV, meter=meter, compound=compound)
    return root


def shown(root: ET.Element) -> str:
    """Describe a voice: C quarter, r eighth, dots, ``~`` tied on, beams as b/c/e."""
    names = {"whole": "w", "half": "h", "quarter": "q", "eighth": "8", "16th": "16", "32nd": "32"}
    words = []
    for item in root.iter():
        if item.tag == "forward":
            words.append("space")
        if item.tag != "note":
            continue
        rest = item.find("rest")
        text = "r" if rest is not None else item.findtext("pitch/step") or "x"
        text += "bar" if rest is not None and rest.get("measure") else names.get(item.findtext("type") or "", "?")
        text += "." * len(item.findall("dot"))
        text += "~" if item.find("tie[@type='start']") is not None else ""
        beam = item.find("beam[@number='1']")
        words.append(text + (f"[{beam.text[0]}]" if beam is not None else ""))
    return " ".join(words)


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        ([("-", 4)], "rbar"),
        ([("C", 1), ("-", 1), ("D", 2)], "Cq rq Dh"),
        ([("-", 0.5), ("C", 0.5), ("-", 1), ("D", 1), ("-", 1)], "r8 C8 rq Dq rq"),
        ([("C", 0.5)] * 8, "C8[b] C8[c] C8[c] C8[e] C8[b] C8[c] C8[c] C8[e]"),
        ([("C", 0.5), ("C", 0.5), ("D", 1), ("C", 0.5), ("C", 0.5), ("D", 1)], "C8[b] C8[e] Dq C8[b] C8[e] Dq"),
        # Beats 2 and 3 are not beamed together: the middle of the bar stays visible.
        ([("D", 1), ("C", 0.5), ("C", 0.5), ("C", 0.5), ("C", 0.5), ("D", 1)], "Dq C8[b] C8[e] C8[b] C8[e] Dq"),
        ([("C", 0.75), ("D", 0.25), ("E", 0.25), ("F", 0.25), ("G", 0.5), ("-", 2)], "C8.[b] D16[e] E16[b] F16[c] G8[e] rh"),
        ([("C", 0.5), ("D", 1), ("E", 0.5), ("F", 2)], "C8 Dq E8 Fh"),
        ([("C", 1), ("D", 0.5), ("E", 1), ("F", 1.5)], "Cq D8[b] E8~[e] E8[b] F8~[e] Fq"),
        ([("C", 2.5), ("D", 1.5)], "Ch~ C8[b] D8~[e] Dq"),
        ([("C", 3), ("-", 1)], "Ch. rq"),
        ([("C", 0.25), ("-", 0.75), ("-", 3)], "C16 r16 r8 rq rh"),
    ],
)
def test_a_bar_of_four_reads_like_printed_music(items, expected: str) -> None:
    assert shown(bar_xml(*items)) == expected


@pytest.mark.parametrize(
    ("items", "expected"),
    [
        ([("C", 0.5)] * 6, "C8[b] C8[c] C8[e] C8[b] C8[c] C8[e]"),
        ([("C", 1), ("D", 0.5), ("-", 1.5)], "Cq D8 rq."),
        ([("C", 3)], "Ch."),
        ([("-", 1), ("C", 1), ("-", 1)], "rq C8~ C8 r8 r8"),
    ],
)
def test_six_eight_groups_threes(items, expected: str) -> None:
    assert shown(bar_xml(*items, meter=3, compound=True)) == expected


def test_a_drum_hit_lasts_until_the_next_hit_or_beat() -> None:
    hits = [("x", 0.5), ("-", 0.5), ("x", 0.5), ("x", 0.5), ("-", 0.5), ("x", 0.5), ("x", 0.5), ("-", 0.5)]
    assert shown(bar_xml(*hits)) == "xq x8[b] x8[e] r8 x8 xq"


def test_a_drum_hit_is_never_tied_into_a_second_stroke() -> None:
    assert shown(bar_xml(("-", 0.75), ("x", 0.5), ("-", 2.75))) == "r8 r16 x16 rq rh"


def test_a_length_no_note_can_show_is_left_whole() -> None:
    assert shown(bar_xml(("C", 1), ("D", 160 / DIV), ("-", 200 / DIV), ("E", 0.25), ("-", 2))) == "Cq D? space E16 rh"
    assert shown(bar_xml(("C", 160 / DIV), ("D", 320 / DIV), ("-", 3))) == "C? D? rq rh"


# ---------------------------------------------------------------------------
# Whole scores


def _sounds(text: str) -> tuple[list[tuple], list[int]]:
    """Every sounding note after joining ties, and how long every voice of every bar is."""
    root = ET.fromstring(text)
    sounds, lengths = [], []
    for part in root.iter("part"):
        open_ties: dict[tuple, list] = {}
        bar_start = 0
        for measure in part.findall("measure"):
            position = longest = start = 0
            for item in measure:
                longest = max(longest, position)
                length = int(item.findtext("duration") or 0)
                if item.tag == "backup":
                    lengths.append(position)
                    position -= length
                elif item.tag == "forward":
                    position += length
                elif item.tag == "note":
                    if item.find("chord") is None:
                        start = position
                        position += length
                    if item.find("rest") is None:
                        pitch = item.find("pitch")
                        if pitch is None:
                            name = item.find("instrument").get("id")
                            sounds.append((part.get("id"), name, bar_start + start))
                            continue
                        name = tuple(pitch.findtext(tag) for tag in ("step", "alter", "octave"))
                        key = (item.findtext("staff"), item.findtext("voice"), name)
                        stops = item.find("tie[@type='stop']") is not None
                        if stops and key in open_ties and open_ties[key][-1] == bar_start + start:
                            open_ties[key][-1] += length
                        else:
                            open_ties[key] = [part.get("id"), *key, bar_start + start, bar_start + start + length]
                            sounds.append(open_ties[key])
            lengths.append(position)
            bar_start += max(longest, position)
    return sorted(map(repr, sounds)), lengths


def _random_score(seed: int) -> tuple[dict, int]:
    pick = random.Random(seed)
    meter = pick.choice((3, 4, 4))
    step = pick.choice((0.25, 0.5, 1 / 3, 0.5))
    notes = []
    for line, low in (("mix_melody", 72), ("mix_bass", 36), ("mix_chords", 55)):
        beat = 0.0
        while beat < meter * 6:
            length = step * pick.randint(1, 9)
            if pick.random() < 0.7:
                for tone in range(pick.choice((1, 1, 3)) if line == "mix_chords" else 1):
                    notes.append(
                        {
                            "id": f"n{len(notes)}", "startSeconds": beat / 2, "endSeconds": (beat + length) / 2,
                            "midiNote": low + tone * 4 + pick.randint(0, 3), "confidence": 0.9, "sourceKind": line,
                        }
                    )
            beat += length
    hits = [
        {
            "eventId": f"d{index}", "hitIndex": 0, "timeSeconds": index / 4, "strength": 0.8, "confidence": 0.8,
            "sourceKind": "drums", "rawKind": "kick", "resolved": True, "interpretationPlacement": None,
            "broadVoice": pick.choice(("low_drum", "mid_drum", "closed_high_frequency", "cymbal_like")),
        }
        for index in range(meter * 12)
        if pick.random() < 0.6
    ]
    return build_score_document(notes, tempo_bpm=120.0, beats_per_measure=meter, percussion_hits=hits), meter


@pytest.mark.parametrize("seed", range(40))
def test_engraving_never_changes_what_sounds(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    document, meter = _random_score(seed)
    engraved = score_to_musicxml_text(copy.deepcopy(document))
    monkeypatch.setattr(score_construction, "engrave_rhythm", lambda *args, **options: None)
    plain = score_to_musicxml_text(document)
    assert _sounds(engraved)[0] == _sounds(plain)[0]
    # Every voice fills its bar exactly.
    assert set(_sounds(engraved)[1]) == {meter * DIV}
    for note in ET.fromstring(engraved).iter("note"):
        name = note.findtext("type")
        if name is None:
            assert note.find("rest[@measure]") is not None or int(note.findtext("duration")) % 60
            continue
        written = TYPES[name] * (2 - 0.5 ** len(note.findall("dot"))) * DIV
        ratio = note.find("time-modification")
        if ratio is not None:
            written *= int(ratio.findtext("normal-notes")) / int(ratio.findtext("actual-notes"))
        assert int(note.findtext("duration")) == round(written)


def test_a_silent_first_bar_of_the_right_hand_is_not_a_voice_of_its_own() -> None:
    """The first voice of a staff is its main one: were it that of the rest, every note after it would hang (Cycle 232)."""
    root = ET.Element("score-partwise")
    part = ET.SubElement(root, "part", id="P1")
    for number, notes in enumerate([[("C", "5", "2")], [("E", "1", "1"), ("C", "5", "2")], [("E", "1", "1")]], start=1):
        measure = ET.SubElement(part, "measure", number=str(number))
        if number == 1:
            ET.SubElement(ET.SubElement(measure, "attributes"), "staves").text = "2"
        for place, (step, voice, staff) in enumerate(notes):
            if place:
                ET.SubElement(ET.SubElement(measure, "backup"), "duration").text = str(4 * DIV)
            note = ET.SubElement(measure, "note")
            ET.SubElement(ET.SubElement(note, "pitch"), "step").text = step
            for tag, text in (("duration", str(4 * DIV)), ("voice", voice), ("staff", staff)):
                ET.SubElement(note, tag).text = text
    engrave_rhythm(root, divisions=DIV, meter=4, compound=False)
    voices = [{(note.findtext("staff"), note.findtext("voice")) for note in bar.findall("note")} for bar in root.iter("measure")]
    assert voices == [{("1", "1"), ("2", "5")}] * 3
