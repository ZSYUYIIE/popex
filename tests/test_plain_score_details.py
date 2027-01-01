"""What a draft holds is said in a musician's words, one closed section below the review (Cycle 135)."""

from __future__ import annotations

import copy
import json
import re

from test_frontend_score import DETAIL, DRUM_DETAIL, SUMMARY, _run_node

JARGON = (
    "raw pitched", "quantiz", "interpretation", "broad voice", "high-frequency", "unplaced", "unresolved perc",
    "tonal context", "collection", "candidate", "grid",
)
GUESS = {"displayName": "D# Phrygian", "confidence": 0.49}


def rendered(detail: dict) -> str:
    return _run_node(f"""
t.setDetail("d", {json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"d",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]


def more(html: str) -> str:
    return html.split('<details class="score-more" data-open-key="more-')[1].split("</details>")[0]


def full(**changes) -> dict:
    detail = copy.deepcopy(DRUM_DETAIL)
    detail["layers"] = {
        "pitchedNotes": {"status": "included", "note": "Quantized from raw pitched events to an eighth-note grid."},
        "chordSymbols": {"status": "included", "note": "x"},
        "partLabels": {"status": "included", "note": "Part labels come from the editable interpretation."},
        "percussion": {"status": "included", "note": "Drum voices come from the editable interpretation's broad voices."},
        "tablature": {"status": "omitted", "note": "No line was chosen."},
    }
    detail["rhythmGrids"] = [
        {"sourceKind": "mix_melody", "unit": "sixteenth", "tripletBeats": 3}, {"sourceKind": "mix_bass", "unit": "eighth", "tripletBeats": 0},
        {"sourceKind": "mix_chords", "unit": "sixteenth", "tripletBeats": 0},
    ]
    detail["tonality"] = {
        "primaryCandidate": GUESS, "keySignature": {"fifths": 5, "mode": "none"}, "chromaticismScore": 0.04, "notes": ["tonic evidence is weak"],
        "candidates": [GUESS, {"displayName": "E Lydian", "confidence": 0.001}, {"displayName": "B Ionian", "confidence": 0.4}],
        "localRegions": [
            {"startMeasure": 0, "endMeasure": 19, "displayName": "C# Dorian", "confidence": 0.05, "differsFromWhole": True},
            {"startMeasure": 20, "endMeasure": 27, "displayName": "D# Phrygian", "confidence": 0.9, "differsFromWhole": False},
            {"startMeasure": 68, "endMeasure": 75, "displayName": "E Phrygian", "confidence": 0.8, "differsFromWhole": True},
        ],
    }
    return {**detail, **changes}


def test_the_details_are_one_closed_section_in_plain_words() -> None:
    html = rendered(full())
    assert '<details class="score-more" data-open-key="more-d"><summary>' in html  # closed, and stays as the musician left it
    section = re.sub(r"<[^>]+>", " ", more(html)).lower()
    assert not [word for word in JARGON if word in section]
    assert "sixteenths are written for the melody and the accompaniment, eighths for the rest." in section
    assert "there are triplets in the melody." in section


def test_unlikely_guesses_about_the_key_are_not_shown_as_findings() -> None:
    section = more(rendered(full()))
    assert "The home note is not clear. <strong>D♯ Phrygian</strong>" in section
    assert "Also possible: B Ionian (40%)" in section and "Lydian" not in section
    assert "C# Dorian" not in section and "Bars 69 to 76: <strong>E Phrygian</strong>" in section


def test_a_key_the_musician_set_is_called_theirs() -> None:
    tonality = {**full()["tonality"], "chosenKey": True}
    assert "You set the key signature: 5 sharps." in more(rendered(full(tonality=tonality)))


def test_notes_outside_the_range_are_not_folded_away() -> None:
    line = {"instrument": "bass", "noteCount": 40, "aboveCount": 0, "belowCount": 0, "suggestedCount": 0, "lowestName": "B0", "highestName": "G4"}
    fine = rendered(full(rangeChecks={"lines": [line]}))
    assert "Instrument ranges" in more(fine)
    trouble = rendered(full(rangeChecks={"lines": [{**line, "belowCount": 3}]}))
    assert "Instrument ranges" not in more(trouble) and "3 of 40 notes outside" in trouble.split('data-open-key="more-')[0]


def test_every_line_in_eighths_and_older_scores_are_said_simply() -> None:
    eighths = [{"sourceKind": "vocals", "unit": "eighth", "tripletBeats": 0}]
    assert "All lines are written in eighths or longer notes." in more(rendered(full(rhythmGrids=eighths)))
    assert "Notes stand on eighths, or on sixteenths" in more(rendered(full(rhythmGrids=[])))
    assert "score-more" in rendered(DETAIL)
