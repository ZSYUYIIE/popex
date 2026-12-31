"""One line of a bar is copied to other bars (Cycle 365)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.note_model import DOUBT_WARNING
from app.score_artifacts import validate_score_artifact
from app.score_corrections import CorrectionError, anchor_operations, apply_corrections, correction_step, new_operation, validate_operation
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_roll_corrections import SONG, _roll
from test_score_corrections import add, build, client_for, saved
from test_score_tablature import create_stem_job

RIFF = [{"beat": 0, "durationBeats": 1, "midiNote": 28, "string": 4, "fret": 0},
        {"beat": 1.5, "durationBeats": 0.5, "midiNote": 33, "string": 4, "fret": 5}]


def bass_of(draft: dict) -> str:
    return next(grid["sourceKind"] for grid in draft["rhythmGrids"] if grid["sourceKind"] in {"bass", "mix_bass"})


def bar(index: int, line: str, notes: list[dict] = RIFF) -> dict:
    return {"op": "set_bar_notes", "target": {"measureIndex": index}, "line": line, "notes": notes}


def notes_of(document: dict, index: int, line: str) -> list[tuple]:
    start = index * document["timing"]["beatsPerMeasure"]
    return [
        (note["quantizedBeat"] - start, note["quantizedDurationBeats"], note["midiNote"], *((note["tab"]["string"], note["tab"]["fret"]) if note.get("tab") else ()))
        for note in document["measures"][index]["notes"] if note["sourceKind"] == line
    ]


@pytest.mark.parametrize("version", (8, 12, 22, 27))
def test_the_bars_hold_the_copied_line_and_no_other_line_changes(version: int) -> None:
    draft = _draft(version)
    line = bass_of(draft)
    step = correction_step([bar(index, line) for index in (0, 1)])
    corrected, report = apply_corrections(draft, step)
    assert not report["notApplicable"]
    validate_score_artifact(corrected)
    for index in (0, 1):
        # On the strings of the copied bar, not on the lowest frets.
        assert notes_of(corrected, index, line) == [(0, 1, 28, 4, 0), (1.5, 0.5, 33, 4, 5)]
        others = lambda document: {note["id"]: note for note in document["measures"][index]["notes"] if note["sourceKind"] != line}  # noqa: E731
        assert others(corrected) == others(draft)
    assert all(notes_of(corrected, index, line) == notes_of(draft, index, line) for index in range(2, len(draft["measures"])))


def test_notes_that_were_heard_rightly_stay() -> None:
    draft = _draft(27)
    line = bass_of(draft)
    once, _report = apply_corrections(draft, [new_operation(bar(0, line))])
    kept = [note for note in once["measures"][0]["notes"] if note["sourceKind"] == line]
    kept[0].update(sourceWarnings=[DOUBT_WARNING], tab={**kept[0]["tab"]})
    kept[1]["tab"].update(string=3, fret=0)
    twice, report = apply_corrections(once, [new_operation(bar(0, line))])
    assert not report["addedNotes"] and not report["deletedNotes"]
    # Copying a note says that it is right, and on which string it is played.
    assert report["checkedNotes"] == [kept[0]["id"]] and list(report["notes"]) == [kept[1]["id"]]
    assert notes_of(twice, 0, line)[1][3:] == (4, 5)


def test_a_bar_of_rest_empties_the_line_and_a_new_line_is_opened() -> None:
    draft = _draft(27)
    line = bass_of(draft)
    corrected, _report = apply_corrections(draft, [new_operation(bar(0, line)), new_operation(bar(0, line, []))])
    assert notes_of(corrected, 0, line) == []
    draft["rhythmGrids"] = [grid for grid in draft["rhythmGrids"] if grid["sourceKind"] != line]
    for measure in draft["measures"]:
        measure["notes"] = [note for note in measure["notes"] if note["sourceKind"] != line]
    corrected, report = apply_corrections(draft, [new_operation(bar(0, line))])
    assert not report["notApplicable"] and len(notes_of(corrected, 0, line)) == 2


def test_short_bars_the_end_of_the_song_and_held_notes() -> None:
    draft = _draft(27)
    line, last = bass_of(draft), len(draft["measures"]) - 1
    held = [{"beat": 0, "durationBeats": 6, "midiNote": 28, "string": 4, "fret": 0}, {"beat": 3, "durationBeats": 1, "midiNote": 43}]
    corrected, report = apply_corrections(draft, [new_operation(bar(last, line, held))])
    assert not report["notApplicable"] and notes_of(corrected, last, line)[0][1] == 4
    validate_score_artifact(corrected)
    # What the next bar held before takes no string from a note that is held into it.
    tied = [{"beat": 3, "durationBeats": 2, "midiNote": 28, "string": 4, "fret": 0}]
    before, _report = apply_corrections(draft, [new_operation(bar(index, line)) for index in (0, 1)])
    corrected, _report = apply_corrections(before, correction_step([bar(0, line, tied), bar(1, line, tied)]))
    assert notes_of(corrected, 0, line)[0][3:] == (4, 0)
    draft["measures"][1]["beats"] = 2
    corrected, _report = apply_corrections(draft, [new_operation(bar(1, line, [*RIFF, {"beat": 2, "durationBeats": 1, "midiNote": 43}]))])
    assert [note[0] for note in notes_of(corrected, 1, line)] == [0, 1.5]


def test_what_cannot_be_copied_is_refused() -> None:
    note = RIFF[0]
    for notes in ([note, note], [{**note, "beat": 0.1}], [{"beat": 0}], [{key: note[key] for key in note if key != "fret"}], "x", [note] * 129):
        with pytest.raises(CorrectionError):
            validate_operation(bar(0, "bass", notes))
    for value in (bar(0, ["bass"]), {"op": "add_note", "measureIndex": 0, "line": ["bass"], **{key: note[key] for key in ("beat", "durationBeats", "midiNote")}},
                  {"op": "add_hit", "measureIndex": 0, "beat": 0, "broadVoice": ["low_drum"]}):
        with pytest.raises(CorrectionError):
            validate_operation(value)
    for values in ([bar(0, "bass"), bar(0, "bass")], [bar(0, "bass"), bar(1, "vocals")],
                   [bar(0, "bass"), {"op": "set_bar_drums", "target": {"measureIndex": 1}, "hits": [{"beat": 0, "broadVoice": "low_drum"}]}]):
        with pytest.raises(CorrectionError):
            correction_step(values)
    draft = _draft(27)
    _corrected, report = apply_corrections(draft, [new_operation(bar(999, bass_of(draft)))])
    assert "not in this score" in report["notApplicable"][0]["reason"]


def test_the_copy_stays_with_its_moment_when_the_bars_are_counted_anew() -> None:
    draft = _draft(27)
    line = bass_of(draft)
    step = anchor_operations(draft, correction_step([bar(2, line)]))
    later = json.loads(json.dumps(draft))
    for measure in later["measures"]:
        length = measure["endSeconds"] - measure["startSeconds"]
        measure["startSeconds"] += length
        measure["endSeconds"] += length
    corrected, report = apply_corrections(later, step)
    assert not report["notApplicable"] and notes_of(corrected, 1, line)[0][:3] == (0, 1, 28)


def test_one_undo_takes_the_whole_copy_back(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        base = f"/api/jobs/{job_id}/score/corrections"
        before = saved(client, job_id)
        bars, line = len(before["measures"]), "bass"
        done = client.post(f"{base}/together", json={"expectedRevision": 0, "operations": [bar(index, line) for index in range(bars)]})
        assert done.status_code == 200, done.text
        score = saved(client, job_id)
        assert all([note[2] for note in notes_of(score, index, line)] == [28, 33] for index in range(bars))
        # A copied note is corrected like any other.
        copied = next(note for note in score["measures"][0]["notes"] if note["sourceKind"] == line and note["midiNote"] == 33)
        assert add(client, job_id, 1, {"op": "set_pitch", "target": {"noteId": copied["id"]}, "midiNote": 35}).status_code == 200
        assert client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").status_code == 200
        for revision in (2, 3):
            assert client.post(f"{base}/undo", json={"expectedRevision": revision}).status_code == 200
        assert [notes_of(saved(client, job_id), index, line) for index in range(bars)] == [notes_of(before, index, line) for index in range(bars)]


def test_the_page_copies_the_line_of_the_chosen_note() -> None:
    song = json.loads(json.dumps(SONG))
    song["corrections"]["urls"]["together"] = "/api/jobs/s/score/corrections/together"
    song["measures"][0]["notes"][1].update(sourceKind="bass", tab={"instrument": "bass", "status": "assigned", "string": 2, "fret": 3})
    result = _roll(f"const g={json.dumps(song)};" + """
t.setDetail("s",g);R.rollChoices.set("s","high");
console.log(JSON.stringify({panel:R.renderRollPanel(job,g),made:R.copiedBars(g,0,1,1,1,"bass"),rest:R.copiedBars(g,1,1,0,0,"bass")}));
""")
    assert "Copy the bass of bar 1 to other bars" in result["panel"] and "The other lines stay." in result["panel"]
    assert result["made"] == [{"op": "set_bar_notes", "target": {"measureIndex": 1}, "line": "bass",
                               "notes": [{"beat": 0, "durationBeats": 1, "midiNote": 64, "string": 2, "fret": 3}]}]
    assert result["rest"][0]["notes"] == [] and all(validate_operation(item) for item in result["made"] + result["rest"])
