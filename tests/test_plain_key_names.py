"""Keys are named as musicians say them (Cycle 144)."""

from __future__ import annotations

import json

from app.tonal_context import COLLECTIONS, plain_key_name, score_key_name
from test_frontend_score import DETAIL, SUMMARY, _run_node


def test_major_and_minor_are_called_that() -> None:
    names = {key: label for key, (label, *_rest) in COLLECTIONS.items()}
    assert names["ionian"] == "major" and names["aeolian"] == "minor"
    # The other modes keep the names that tell them apart.
    assert {names[key] for key in ("dorian", "mixolydian", "lydian")} == {"Dorian", "Mixolydian", "Lydian"}
    assert not [label for label in names.values() if "(" in label]


def test_a_key_saved_earlier_reads_the_same() -> None:
    assert plain_key_name("G Ionian (major)") == "G major"
    assert plain_key_name("Bb Aeolian (natural minor)") == "Bb minor"
    assert plain_key_name("D Dorian") == "D Dorian"
    saved = {"tonality": {"keySignature": {"fifths": 1, "mode": "major"}, "primaryCandidate": {"displayName": "G Ionian (major)"}}}
    assert score_key_name(saved) == "G major"


def test_the_card_shows_an_older_score_in_plain_words() -> None:
    candidate = {"tonalCenter": "G", "rootPitchClass": 7, "collection": "ionian", "displayName": "G Ionian (major)", "score": 0.9, "confidence": 0.8}
    tonality = {"primaryCandidate": candidate, "alternatives": [], "keySignature": {"fifths": 1, "mode": "major"}, "explanation": "", "keyChanges": []}
    html = _run_node(f"""
t.setDetail("s",{json.dumps({**DETAIL, "tonality": tonality, "warnings": ["The key is probably G Ionian (major) (51% sure)."]})});
console.log(JSON.stringify({{html:t.renderDraft({{id:"s",score:{json.dumps(SUMMARY)},draft:{{canStart:true,running:false}}}})+t.renderScore({{id:"s",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]
    assert "<dt>Key</dt><dd>G major" in html and "Ionian" not in html
    assert "The key is probably G major (51% sure)." in html


def test_sentences_have_flats_and_sharps_too() -> None:
    warnings = [
        "The key is probably Ab major (83% sure).", "In Half step down (Eb Ab Db Gb) all of them would have one.",
        "C#m7 would fit as well as Bbmaj7.", "Abba and Ebony sing in bar 3b.",
    ]
    html = _run_node(f"""
t.setDetail("s",{json.dumps({**DETAIL, "warnings": warnings})});
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]
    for text in ("probably A♭ major", "(E♭ A♭ D♭ G♭)", "C♯m7 would fit as well as B♭maj7", "Abba and Ebony sing in bar 3b."):
        assert text in html
