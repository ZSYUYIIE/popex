"""How often app/two_hands.py gives a note to the hand that printed piano parts give it to. Contributor tool.

    python scripts/check_two_hands.py --lieder ~/Lieder

The piano parts come from the OpenScore Lieder Corpus (CC0); nothing of them is kept. They are counted twice: as they
are, and as in a full mix, where the lowest notes have gone to the bass line. The weights of the app were set
in trials with the first 500 of the shuffled songs, so those are left out.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import random
import sys
import zipfile

from lxml import etree
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.two_hands import right_hand  # noqa: E402
from train_melody_line import KEPT_FOR_TESTS  # noqa: E402

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
BASS_TO = 52  # E3, as high as the bass line of a full mix goes


def piano_part(path: Path) -> list[dict]:
    """The notes of the first part on two staves: beat, pitch and whether they stand on the upper one."""
    with zipfile.ZipFile(path) as archive:
        name = next(name for name in archive.namelist() if name.endswith(".xml") and "META-INF" not in name)
        root = etree.fromstring(archive.read(name))
    part = next((part for part in root.findall("part") if part.findtext(".//staves") == "2"), None)
    notes: list[dict] = []
    divisions, begins = 1, 0.0
    for measure in part.findall("measure") if part is not None else ():
        now = last = furthest = begins
        for item in measure:
            length = int(item.findtext("duration") or 0) / divisions
            if item.tag == "attributes":
                divisions = int(item.findtext("divisions") or divisions)
            elif item.tag == "backup":
                now -= length
            elif item.tag == "forward":
                now += length
            elif item.tag == "note" and item.find("grace") is None:
                if item.find("chord") is None:
                    last, now = now, now + length
                if item.find("pitch") is not None and not any(tie.get("type") == "stop" for tie in item.findall("tie")):
                    midi = STEPS[item.findtext("pitch/step")] + 12 * (int(item.findtext("pitch/octave")) + 1)
                    midi += int(float(item.findtext("pitch/alter") or 0))
                    notes.append({"quantizedBeat": round(last, 4), "midiNote": midi, "upper": item.findtext("staff") == "1"})
            furthest = max(furthest, now)
        begins = furthest
    return notes


def without_bass(notes: list[dict]) -> list[dict]:
    lowest: dict[float, dict] = {}
    for note in notes:
        if note["midiNote"] < lowest.get(note["quantizedBeat"], {"midiNote": BASS_TO + 1})["midiNote"]:
            lowest[note["quantizedBeat"]] = note
    return [note for note in notes if lowest.get(note["quantizedBeat"]) is not note]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lieder", type=Path, required=True, help="a clone of OpenScore/Lieder")
    parser.add_argument("--songs", type=int, default=300)
    options = parser.parse_args()
    paths = [path for path in sorted(options.lieder.rglob("*.mxl")) if not any(name in str(path) for name in KEPT_FOR_TESTS)]
    random.Random(1).shuffle(paths)
    parts = [notes for path in paths[500 : 500 + options.songs] if len(notes := piano_part(path)) > 100]
    for name, songs in (("as printed", parts), ("without the bass", [without_bass(notes) for notes in parts])):
        now, middle_c = (
            np.mean([np.mean([hand == note["upper"] for hand, note in zip(which(notes), notes)]) for notes in songs if notes])
            for which in (right_hand, lambda notes: [note["midiNote"] >= 60 for note in notes])
        )
        print(f"{name}: {len(songs)} songs, {100 * now:.1f}% of the notes in the printed hand, {100 * middle_c:.1f}% with a split at middle C")


if __name__ == "__main__":
    main()
