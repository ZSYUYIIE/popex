"""Lyrics a musician types under the melody (Cycle 435)."""

from __future__ import annotations

import json
import os
from xml.etree import ElementTree

import pytest

from app.lyrics import syllables
from app.score_artifacts import ScoreArtifactError, validate_score_artifact
from app.score_construction import score_to_musicxml_text
from app.score_corrections import CorrectionError, apply_corrections, correction_step, validate_operation
from app.score_pipeline import score_export_document
from test_frontend_score import _run_node
from test_old_drafts import _draft
from test_roll_corrections import _roll
from test_score_corrections import EDIT_DETAIL, EDIT_JOB

BEATS = (0.0, 1.0, 2.0, 3.0)


def _song(*lyrics: str | None, beats: tuple[float, ...] = BEATS, technique: dict | None = None) -> dict:
    """Bars of plain quarter notes in the melody, with the lyrics of each bar."""
    bars = range(len(lyrics))
    notes = correction_step([
        {"op": "set_bar_notes", "target": {"measureIndex": bar}, "line": "mix_melody", "notes": [
            {"beat": beat, "durationBeats": 0.5, "midiNote": 60 + index, **({"technique": technique} if technique and beat == 0.5 else {})}
            for index, beat in enumerate(beats)]} for bar in bars])
    step = correction_step([{"op": "set_bar_lyrics", "target": {"measureIndex": bar}, "lyrics": text} for bar, text in enumerate(lyrics)])
    return apply_corrections(_draft(27), [*notes, *step])[0]


def _sung(document: dict) -> list[tuple[str, str]]:
    validate_score_artifact(document)
    text = score_to_musicxml_text(score_export_document(document))
    assert "popex-note" not in text
    return [(lyric.findtext("text"), lyric.findtext("syllabic")) for lyric in ElementTree.fromstring(text).iter("lyric")]


def test_words_are_parted_at_hyphens() -> None:
    assert syllables("hel-lo my _ friend") == [("hel", True), ("lo", False), ("my", False), ("_", False), ("friend", False)]
    assert syllables("hel- lo") == [("hel", True), ("lo", False)] and syllables("- a") == [("a", False)]


def test_each_note_gets_its_syllable() -> None:
    assert _sung(_song("hel-lo my friend")) == [("hel", "begin"), ("lo", "end"), ("my", "single"), ("friend", "single")]
    assert _sung(_song("yes _ no")) == [("yes", "single"), ("no", "single")]


def test_a_word_goes_on_in_the_next_bar() -> None:
    assert _sung(_song("we are to-", "ge-ther now")) == [
        ("we", "single"), ("are", "single"), ("to", "begin"), ("ge", "middle"), ("ther", "end"), ("now", "single")]


def test_syllables_without_a_note_stand_at_the_last_one() -> None:
    assert _sung(_song("one two", beats=(0.0,))) == [("one two", "single")]
    assert _sung(_song("a b sev-en-ty", beats=(0.0, 1.0, 2.0))) == [("a", "single"), ("b", "single"), ("sev-en-ty", "single")]


def test_a_grace_note_is_not_sung_on() -> None:
    document = _song("one two", beats=(0.5, 1.0, 2.0), technique={"played": "grace", "into": None})
    root = ElementTree.fromstring(score_to_musicxml_text(score_export_document(document)))
    assert [note.find("grace") for note in root.iter("note") if note.find("lyric") is not None] == [None, None]


def test_lyrics_of_several_bars_are_one_step_and_can_go_again() -> None:
    step = correction_step([{"op": "set_bar_lyrics", "target": {"measureIndex": bar}, "lyrics": "la"} for bar in (0, 1)])
    assert len({item["step"] for item in step}) == 1
    with pytest.raises(CorrectionError):
        correction_step([{"op": "set_bar_lyrics", "target": {"measureIndex": 0}, "lyrics": "la"}] * 2)
    cleared = correction_step([{"op": "set_bar_lyrics", "target": {"measureIndex": bar}, "lyrics": None} for bar in (0, 1)])
    assert [bar.get("lyrics") for bar in apply_corrections(_draft(27), step)[0]["measures"][:3]] == ["la", "la", None]
    assert not any("lyrics" in bar for bar in apply_corrections(_draft(27), [*step, *cleared])[0]["measures"])


@pytest.mark.parametrize("text", ["", " la", "a|b", "<b>", "a\nb", "x" * 201, 4])
def test_only_one_clean_line_is_taken(text: object) -> None:
    with pytest.raises(CorrectionError):
        validate_operation({"op": "set_bar_lyrics", "target": {"measureIndex": 0}, "lyrics": text})
    document = _song("la")
    document["measures"][0]["lyrics"] = text
    with pytest.raises(ScoreArtifactError):
        validate_score_artifact(document)


def test_the_page_parts_the_bars_and_shows_the_lyrics() -> None:
    made = _roll("console.log(JSON.stringify([R.lyricsOperations('hel-lo |  my   friend | ',2,9),R.lyricsOperations('a|b',8,9)]));")
    assert [(item["target"]["measureIndex"], item["lyrics"]) for item in made[0]] == [(2, "hel-lo"), (3, "my friend"), (4, None)]
    assert made[1] is None and all(validate_operation(item) for item in made[0])


def test_the_field_opens_while_editing_and_the_table_shows_the_lyrics() -> None:
    detail = json.loads(json.dumps(EDIT_DETAIL))
    detail["measures"][0]["lyrics"] = "rock & roll"
    for measure in detail["measures"]:
        for note in measure["notes"]:
            note["sourceKind"] = "vocals"
    result = _run_node(
        f"""
t.setDetail({json.dumps(EDIT_JOB["id"])},{json.dumps(detail)});
const job={json.dumps(EDIT_JOB)},reading=t.renderScore(job);
await t.getListener("#jobs","click")({{target:{{dataset:{{action:"score-edit-toggle",jobId:job.id}},closest(selector){{return selector==="button[data-action]"?this:null}}}}}});
console.log(JSON.stringify({{reading,editing:t.renderScore(job)}}));
"""
    )
    assert result["reading"].count("rock &amp; roll") == 1 and "Write lyrics" not in result["reading"]
    assert result["editing"].count("rock &amp; roll") == 2 and "Write lyrics" in result["editing"]


@pytest.mark.skipif(not os.environ.get("POPEX_MUSICXML_XSD"), reason="set POPEX_MUSICXML_XSD to the MusicXML 3.1 XSD")
def test_lyrics_validate_against_musicxml_schema() -> None:
    from lxml import etree

    schema = etree.XMLSchema(etree.parse(os.environ["POPEX_MUSICXML_XSD"]))
    text = score_to_musicxml_text(score_export_document(_song("yes _ hel-lo & more", "la")))
    assert "<extend" in text
    assert schema.validate(etree.fromstring(text.encode("utf-8"))), schema.error_log
