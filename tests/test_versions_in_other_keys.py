"""Versions of a song in different keys are compared by the place of their chords in the key (Cycle 231)."""

from __future__ import annotations

import json

import pytest

from app.library import compare_versions, version_summary
from app.version_keys import semitones_between, sounding, written_chords
from test_frontend_score import _run_node

STUDIO = {"C": 8, "G": 8, "Am7": 6, "F": 8, "Dm": 2}
LIVE = {"Bb": 7, "F": 8, "Gm": 7, "Eb": 6, "Cm": 1, "Ab": 2}  # two semitones lower, with one chord more


def _version(title: str, counts: dict[str, int], fifths: int | None) -> dict:
    measures = [{"chordSymbol": chord} for chord, count in counts.items() for _ in range(count)]
    signature = None if fifths is None else {"fifths": fifths, "mode": "none"}
    document = {"measures": measures, "tonality": {"primaryCandidate": None, "keySignature": signature}}
    return version_summary({"id": title, "title": title}, document, stale=False, corrections_active=0)


@pytest.mark.parametrize("higher", range(-5, 7))
def test_every_distance_is_found(higher: int) -> None:
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    moved = {
        names[(names.index(chord.rstrip("m7")) + higher) % 12] + chord[len(chord.rstrip("m7")) :]: count
        for chord, count in STUDIO.items()
    }
    fifths = (7 * higher + 5) % 12 - 5
    assert semitones_between(STUDIO, moved) == higher
    assert semitones_between(STUDIO, moved, 0, fifths) == higher
    assert semitones_between(STUDIO, moved, 0, fifths + 1) is None  # the signatures say something else


def test_no_distance_is_claimed_without_enough_to_go_by() -> None:
    assert semitones_between({"C": 4, "G": 4}, {"D": 4, "A": 4}) is None  # two chords fit in several ways
    assert semitones_between(STUDIO, {"E7": 4, "Bdim": 4, "Abm": 4, "F#": 4}) is None
    assert semitones_between(STUDIO, {}) is None


def test_the_same_chord_by_another_name() -> None:
    assert sounding("F#m7") == sounding("Gb-7") == sounding("Em7", 2)
    assert sounding("C/E", 1) == sounding("C#/F") != sounding("C#")
    assert sounding("not a chord", 3) == "not a chord"
    bars = [{"chordSymbol": None, "chordChanges": [{"symbol": "C"}, {"symbol": "G"}]}, {"chordSymbol": "C"}, {}]
    assert written_chords({"measures": bars}) == {"C": 2, "G": 1}


def test_chords_are_compared_by_their_place_in_the_key() -> None:
    studio, live = compare_versions([_version("Studio", STUDIO, 0), _version("Live", LIVE, -2)])
    assert "keyDistance" not in studio["score"]
    assert live["score"]["keyDistance"] == {"semitones": -2, "from": "Studio"}
    assert live["score"]["chordsOnlyHere"] == ["Gm", "Ab"]  # Am7 in the studio, Gm on stage
    assert studio["score"]["chordsOnlyHere"] == ["Am7"]
    assert studio["score"]["chordsMoved"] is live["score"]["chordsMoved"] is True


def test_unsure_distances_leave_the_chords_as_they_are_written() -> None:
    studio, live = compare_versions([_version("Studio", STUDIO, 0), _version("Live", LIVE, 3)])
    assert "keyDistance" not in live["score"] and live["score"]["chordsMoved"] is False
    assert "F" not in live["score"]["chordsOnlyHere"] and "Bb" in live["score"]["chordsOnlyHere"]


def test_the_page_says_how_far_apart_they_are() -> None:
    data = {"versions": compare_versions([_version("Studio <b>", STUDIO, 0), _version("Live", LIVE, -2), _version("Higher", {"C#": 8, "Ab": 8, "Bbm": 6, "F#": 8}, None)])}
    html = _run_node(f"""
t.setFetch(async url=>({{ok:true,status:200,json:async()=>url.includes("comparison")?{json.dumps(data)}:{{versionKinds:[],unassigned:[],compositions:[{{id:"s",title:"Song",url:"/api/compositions/s",comparisonUrl:"/api/compositions/s/comparison",arrangements:[]}}]}}}}));
await loadLibrary();
const button={{dataset:{{action:"compare-versions",songId:"s",url:"/api/compositions/s/comparison",focusKey:"k"}}}};button.closest=()=>button;
await t.getListener("#library","click")({{target:button}});
console.log(JSON.stringify({{html:t.getElement("#library").innerHTML}}));
""")["html"]
    assert "2 semitones lower than “Studio &lt;b&gt;”" in html and "1 semitone higher than “Studio &lt;b&gt;”" in html
    assert html.count("(compared by their place in the key)") == 3
