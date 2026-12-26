"""Whether MuseScore reads a downloaded score as PopEx wrote it. Contributor tool; MuseScore is not part of PopEx.

    python scripts/check_in_musescore.py song.musicxml other.musicxml [--musescore mscore3]

MuseScore opens every file and saves what it understood as MIDI. Each written note and drum hit has to be there, at its
place and pitch, and nothing else. A key that is struck again while the other hand or another line of the same part
holds it sounds once in MuseScore, so such strokes are counted apart. Needs MuseScore 3 or later on this computer.
"""

from __future__ import annotations

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import NamedTuple

from lxml import etree

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PLACES = 24  # to a quarter note: enough for sixteenths and triplets
DRUM_CHANNEL = 9


class Struck(NamedTuple):
    place: int  # in 24ths of a quarter note
    pitch: int
    drum: bool


def written(path: Path) -> tuple[Counter[Struck], Counter[Struck]]:
    """The notes and hits a MusicXML file starts, and those of them whose key is held already. TAB staves repeat a line."""
    starts, held = Counter(), Counter()
    root = etree.parse(str(path), etree.XMLParser(resolve_entities=False, no_network=True)).getroot()
    drums = {item.get("id"): int(item.findtext("midi-unpitched")) - 1 for item in root.iter("midi-instrument") if item.findtext("midi-unpitched")}
    for part in root.findall("part"):
        tabs = {clef.get("number") for clef in part.iter("clef") if clef.findtext("sign") == "TAB"}
        bar = place = before = 0
        divisions, moved, spans = 1, 0, []
        for measure in part.findall("measure"):
            place, furthest = bar, bar
            for item in measure:
                length = int(item.findtext("duration") or 0)
                if item.tag == "attributes":
                    divisions = int(item.findtext("divisions") or divisions)
                    if item.find("transpose") is not None:
                        moved = int(item.findtext("transpose/chromatic")) + 12 * int(item.findtext("transpose/octave-change") or 0)
                elif item.tag == "backup":
                    place -= length
                elif item.tag == "forward":
                    place += length
                elif item.tag == "note" and item.find("grace") is None:
                    if item.find("chord") is None:
                        before, place = place, place + length
                    start, stopped = before, any(tie.get("type") == "stop" for tie in item.findall("tie"))
                    if item.find("rest") is None and item.findtext("staff") not in tabs:
                        drum = item.find("unpitched") is not None
                        pitch = drums[item.find("instrument").get("id")] if drum else (
                            12 * (int(item.findtext("pitch/octave")) + 1) + STEPS[item.findtext("pitch/step")]
                            + int(item.findtext("pitch/alter") or 0) + moved
                        )  # fmt: skip
                        spans.append((start, start + length, pitch, drum, stopped))
                furthest = max(furthest, place)
            bar = furthest
        for start, _end, pitch, drum, stopped in spans:
            if not stopped:
                struck = Struck(round(start * PLACES / divisions), pitch, drum)
                starts[struck] += 1
                held[struck] += not drum and any(a < start < b and pitch == other for a, b, other, *_rest in spans)
    return starts, held


def heard(path: Path) -> Counter[Struck]:
    """The strokes of a MIDI file."""
    data, strokes, position = path.read_bytes(), Counter(), 14
    ticks = int.from_bytes(data[12:14], "big")
    while position < len(data):
        end = position + 8 + int.from_bytes(data[position + 4 : position + 8], "big")
        at, time, status = position + 8, 0, 0

        def number() -> int:
            nonlocal at
            value = 0
            while True:
                byte = data[at]
                at += 1
                value = value << 7 | byte & 127
                if byte < 128:
                    return value

        while at < end:
            time += number()
            if data[at] & 128:
                status = data[at]
                at += 1
            if status in (0xF0, 0xF7, 0xFF):
                at += status == 0xFF
                length = number()
            else:
                length = 1 if status >> 4 in (12, 13) else 2
                if status >> 4 == 9 and data[at + 1]:
                    strokes[Struck(round(time * PLACES / ticks), data[at], status & 15 == DRUM_CHANNEL)] += 1
            at += length
        position = end
    return strokes


def compare(score: Path, musescore: str) -> tuple[int, int, int, int]:
    """How many strokes are written, held by another hand, missing in MuseScore, and only there."""
    with tempfile.TemporaryDirectory() as folder:
        midi = Path(folder) / "heard.mid"
        subprocess.run(
            [musescore, "-o", str(midi), str(score.resolve())], check=True, capture_output=True, timeout=300,
            env={"QT_QPA_PLATFORM": "offscreen", **os.environ},
        )  # fmt: skip
        found = heard(midi)
    starts, held = written(score)
    return sum(starts.values()), sum(held.values()), sum((starts - held - found).values()), sum((found - starts).values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scores", nargs="+", type=Path)
    parser.add_argument("--musescore", default="mscore3", help="the MuseScore program (default: %(default)s)")
    options = parser.parse_args()
    wrong = 0
    for score in options.scores:
        strokes, held, missing, extra = compare(score, options.musescore)
        wrong += bool(missing or extra)
        print(f"{score}: {strokes} notes and hits, {missing} missing in MuseScore, {extra} only there, {held} struck while held")
    print(f"{len(options.scores) - wrong} of {len(options.scores)} scores are read as written")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
