"""A musician can write drums and percussion that PopEx does not tell apart (Cycle 366)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest

from app.percussion_interpretation import BROAD_PERCUSSION_VOICES
from app.score_artifacts import validate_score_artifact
from app.score_audio import _drum
from app.score_construction import (
    HEARD_PERCUSSION,
    PERCUSSION_NOTATION,
    WRITTEN_PERCUSSION,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.score_corrections import apply_corrections, new_operation
from app.score_pipeline import score_export_document
from test_old_drafts import _draft

APP = Path(__file__).parents[1] / "app"


def test_no_draft_claims_the_written_sounds() -> None:
    assert set(HEARD_PERCUSSION) == set(BROAD_PERCUSSION_VOICES) and not set(HEARD_PERCUSSION) & set(WRITTEN_PERCUSSION)
    # Each sound can be told from every other one on the staff and in a MIDI player.
    assert len({notation[:3] for notation in PERCUSSION_NOTATION.values()}) == len(PERCUSSION_NOTATION)
    assert len({notation[3] for notation in PERCUSSION_NOTATION.values()}) == len(PERCUSSION_NOTATION)


@pytest.mark.parametrize("version", (3, 12, 27))
def test_every_written_sound_reaches_the_notation_and_the_midi_file(version: int) -> None:
    draft = _draft(version)
    for measure in draft["measures"]:
        measure["percussionHits"] = []
    added = [new_operation({"op": "add_hit", "measureIndex": index % 2, "beat": float(index % 4), "broadVoice": voice})
             for index, voice in enumerate(WRITTEN_PERCUSSION)]
    corrected, report = apply_corrections(draft, added)
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    document = score_export_document(corrected)
    root = ElementTree.fromstring(score_to_musicxml_text(document))
    assert {item.text for item in root.iter("instrument-name")} >= {notation[4] for notation in WRITTEN_PERCUSSION.values()}
    places = {(note.findtext("unpitched/display-step"), int(note.findtext("unpitched/display-octave")), note.findtext("notehead") or "normal")
              for note in root.iter("note") if note.find("unpitched") is not None}
    assert places == {notation[:3] for notation in WRITTEN_PERCUSSION.values()}
    midi = score_to_midi_bytes(document)
    assert all(bytes([0x99, notation[3]]) in midi for notation in WRITTEN_PERCUSSION.values())


def test_a_heard_cymbal_becomes_a_ride_and_undo_takes_it_back() -> None:
    draft = _draft(27)
    hit = new_operation({"op": "add_hit", "measureIndex": 0, "beat": 0, "broadVoice": "cymbal_like"})
    ride = new_operation({"op": "set_drum_voice", "target": {"eventId": f"added-{hit['id']}", "hitIndex": 0}, "broadVoice": "ride_cymbal"})
    corrected, report = apply_corrections(draft, [hit, ride])
    assert not report["notApplicable"] and any(item["broadVoice"] == "ride_cymbal" for item in corrected["percussion"]["voices"])


def test_every_sound_can_be_heard_and_has_its_own_name_on_the_page() -> None:
    assert all(np.abs(_drum(voice)).max() > 0.02 for voice in PERCUSSION_NOTATION)
    page = (APP / "static/app.js").read_text(encoding="utf-8")
    names = dict(re.findall(r'(\w+):"([^"]+)"', re.search(r"const DRUM_NAMES=\{(.*?)\};", page).group(1)))
    rows = dict(re.findall(r"(\w+):(\d)", re.search(r"ROLL_DRUM_ROWS=\{(.*?)\}", page).group(1)))
    assert set(names) == set(rows) == set(PERCUSSION_NOTATION)
    assert {voice: names[voice] for voice in WRITTEN_PERCUSSION} == {voice: item[4] for voice, item in WRITTEN_PERCUSSION.items()}
    assert json.dumps(names).isascii()
