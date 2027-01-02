"""The rest of the tune, found by the sound of one phrase (Cycle 458)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.score_corrections import CorrectionError, validate_log
from app.transcription_events import write_raw_transcription
from app.tune_example import TuneExampleError, rest_of_the_tune
from test_change_several_notes import _roll
from test_harmony_api import create_job, make_settings, raw_payload

RATE, BARS = 22_050, 16
REED, BELL = (1.0, 0.05, 0.7, 0.05, 0.5, 0.05, 0.35, 0.05), (1.0, 0.5, 0.02, 0.2, 0.02, 0.02, 0.02, 0.02)
#: Two instruments that cross: which one plays the tune cannot be told from the height.
TUNE = (67, 69, 71, 74, 72, 71, 69, 66)
OTHER = (74, 72, 67, 69, 76, 67, 64, 71)


def _tone(midi: int, seconds: float, colour: tuple[float, ...], fading: bool) -> np.ndarray:
    time = np.arange(int(seconds * RATE)) / RATE
    base = 440.0 * 2 ** ((midi - 69) / 12)
    sound = sum(level * np.sin(2 * np.pi * base * (number + 1) * time) for number, level in enumerate(colour))
    return 0.1 * sound * (np.exp(-4 * time) if fading else 1.0) * np.minimum(1, np.minimum(time, time[::-1]) / 0.01)


def _song() -> tuple[np.ndarray, list[tuple[float, float, int, float]], set[int]]:
    """Sixteen bars of two seconds: a reed plays one line, a bell the other, a little aside."""
    audio, notes, tune = np.zeros(int(2.0 * BARS * RATE) + RATE), [], set()
    for step in range(4 * BARS):
        for aside, line, colour, fading in ((0.0, TUNE, REED, False), (0.25, OTHER, BELL, True)):
            start, midi = 0.5 * step + aside, line[(step + step // 8) % 8]
            sound = _tone(midi, 0.45, colour, fading)
            first = int(start * RATE)
            audio[first : first + len(sound)] += sound
            if line is TUNE:
                tune.add(len(notes))
            notes.append((start, start + 0.45, midi, 0.6))
    return audio.astype(np.float32), notes, tune


@pytest.fixture(scope="module")
def song():
    return _song()


def test_either_line_is_found_from_two_bars(song) -> None:
    audio, notes, reed = song
    for line in (reed, set(range(len(notes))) - reed):
        phrase = {index for index in line if 4.0 <= notes[index][0] < 8.0}
        found = set(rest_of_the_tune(audio, notes, phrase))
        assert phrase <= found and len(found & line) >= 0.9 * len(line) and len(found - line) <= 0.1 * len(line)


def test_what_was_decided_stays_and_what_was_right_counts(song) -> None:
    audio, notes, reed = song
    phrase = {index for index in reed if 4.0 <= notes[index][0] < 8.0}
    never, always = max(reed), max(set(range(len(notes))) - reed)
    found = rest_of_the_tune(audio, notes, phrase, never={never}, always={always})
    assert always in found and never not in found and found == sorted(found, key=lambda index: notes[index][:3])
    assert set(rest_of_the_tune(audio, notes, phrase, before=reed)) == reed


def test_a_phrase_that_shows_nothing_is_refused(song) -> None:
    audio, notes, reed = song
    with pytest.raises(TuneExampleError, match="at least 4 notes"):
        rest_of_the_tune(audio, notes, sorted(reed)[:3])
    alone = [notes[index] for index in sorted(reed)]
    with pytest.raises(TuneExampleError, match="other notes sound with"):
        rest_of_the_tune(audio, alone, range(8))


# ---- In the app ----


@pytest.fixture
def draft(tmp_path, song):
    """A draft whose melody is the bell, though the reed plays the tune."""
    audio, notes, reed = song
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    events = [
        {
            "id": f"n_{index}", "sourceKind": "mix_chords" if index in reed else "mix_melody", "startSeconds": start, "endSeconds": end,
            "midiNote": midi, "midiPitch": float(midi), "frequencyHz": 440.0 * 2 ** ((midi - 69) / 12), "noteName": "X",
            "confidence": 0.9, "warnings": [],
        }  # fmt: skip
        for index, (start, end, midi, _strength) in enumerate(notes)
    ]
    payload = {**raw_payload(), "pitchedNoteEvents": events}
    payload["alignmentCandidates"] = [
        {"eventId": event["id"], "eventType": "pitched", "rawTimeSeconds": event["startSeconds"], "confidence": 0.0} for event in events
    ]
    write_raw_transcription(job_id, settings, payload)
    db.update_job(settings.database_path, job_id, pitched_event_count=len(events))
    sf.write(settings.exports_dir / job_id / "analysis.wav", audio, RATE)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/score/construct").status_code == 202
        base = f"/api/jobs/{job_id}/score"

        def written(view: str = "corrected") -> list[dict]:
            measures = client.get(f"{base}/saved?includeMeasures=true&view={view}").json()["measures"]
            return sorted((note for measure in measures for note in measure["notes"]), key=lambda note: note["startSeconds"])

        def post(path: str, **body):
            revision = client.get(base + "/corrections").json()["revision"]
            return client.post(f"{base}/corrections{path}", json={"expectedRevision": revision, **body})

        yield settings, job_id, written, post


def _is_reed(note: dict) -> bool:
    return round(note["startSeconds"] / 0.25) % 2 == 0


def _phrase(notes: list[dict]) -> list[str]:
    return [note["id"] for note in notes if _is_reed(note) and 4.0 <= note["startSeconds"] < 7.9]


def test_one_press_finds_the_tune_and_one_undo_takes_it_back(draft) -> None:
    settings, job_id, written, post = draft
    before = written()
    answer = post("/tune", noteIds=_phrase(before))
    assert answer.status_code == 200, answer.text
    state, after = answer.json(), written()
    right = [(note["sourceKind"] == "mix_melody") == _is_reed(note) for note in after]
    assert sum(right) >= 0.9 * len(right) and state["tune"]["into"] > 40 and state["tune"]["out"] > 40
    # What was drafted is kept, and the log tells the musician's phrase from what PopEx found.
    assert written("original") == before
    log = json.loads(db.get_score_corrections(settings.database_path, job_id))
    assert sum("found" not in item for item in log["operations"]) == 8 and len({item["step"] for item in log["operations"]}) == 1
    # A second press with the same phrase changes nothing more, and another phrase may change what was found.
    again = post("/tune", noteIds=_phrase(before)).json()
    assert again["undoCount"] <= 2 and again["tune"]["into"] + again["tune"]["out"] <= 6
    while post("/undo").status_code == 200:
        pass
    assert [note["sourceKind"] for note in written()] == [note["sourceKind"] for note in before]


def test_notes_the_musician_moved_stay_where_they_were_put(draft) -> None:
    _settings, _job_id, written, post = draft
    notes = written()
    bell, reed = next(note for note in reversed(notes) if not _is_reed(note)), next(note for note in reversed(notes) if _is_reed(note))
    move = lambda note, line: {"op": "set_line", "target": {"noteId": note["id"]}, "line": line}  # noqa: E731
    assert post("/together", operations=[move(reed, "mix_melody")]).status_code == 200
    assert post("/together", operations=[move(reed, "mix_chords")]).status_code == 200
    assert post("/together", operations=[move(bell, "mix_chords")]).status_code == 200
    assert post("/together", operations=[move(bell, "mix_melody")]).status_code == 200
    assert post("/tune", noteIds=_phrase(notes)).status_code == 200
    lines = {note["id"]: note["sourceKind"] for note in written()}
    assert lines[reed["id"]] == "mix_chords" and lines[bell["id"]] == "mix_melody"


def test_what_cannot_be_done_is_said_and_changes_nothing(draft) -> None:
    settings, job_id, written, post = draft
    notes = written()
    phrase = _phrase(notes)
    assert "at least 4 notes" in post("/tune", noteIds=phrase[:3]).json()["detail"]
    assert post("/tune", noteIds=["gone", *phrase]).status_code == 422 and post("/tune", noteIds=[]).status_code == 422
    assert post("/tune", noteIds=phrase, expectedRevision=5).status_code == 409
    (settings.exports_dir / job_id / "analysis.wav").unlink()
    assert "not on this computer" in post("/tune", noteIds=phrase).json()["detail"]
    assert written() == notes


def test_only_a_moved_note_can_be_found() -> None:
    def log(**more):
        item = {"op": "set_line", "target": {"noteId": "n"}, "line": "mix_melody", "id": "a" * 32, "createdAt": "now", **more}
        return {"schemaVersion": 4, "revision": 1, "operations": [item], "redo": []}

    assert validate_log(log(found=True))["operations"][0]["found"] is True
    for wrong in (log(found=False), {**log(), "operations": [{"op": "delete_note", "target": {"noteId": "n"}, "id": "a" * 32, "createdAt": "now", "found": True}]}):
        with pytest.raises(CorrectionError):
            validate_log(wrong)


# ---- On the page ----


def test_the_button_is_there_for_a_phrase_of_a_whole_mix() -> None:
    result = _roll("""
const ids=song.measures.flatMap(bar=>bar.notes.map(note=>note.id)),url=song.corrections.urls;R.rollGroups.set("s",new Set(ids));R.rollChoices.set("s",ids[0]);
const without=R.renderRollPanel(job,song);url.tune="/api/jobs/s/score/corrections/tune";const few=R.renderRollPanel(job,song);
const bar=song.measures[0];for(const name of ["m1","m2","m3"]){bar.notes.push({...bar.notes[0],id:name});ids.push(name)}R.rollGroups.set("s",new Set(ids));const many=R.renderRollPanel(job,song);
console.log(JSON.stringify({without,few,many,count:ids.length-3,said:[R.tuneFound({tune:{into:12,out:1}}),R.tuneFound({tune:{into:0,out:2}}),R.tuneFound({tune:{into:1,out:0}}),R.tuneFound({tune:{into:0,out:0}})]}));
""")
    name = ">Find the rest of the melody</button>"
    assert name in result["many"] and name not in result["without"] and (name in result["few"]) is (result["count"] >= 4)
    assert result["said"] == [
        "Put 12 notes in the melody and took 1 note out. Undo takes all of it back.",
        "Took 2 notes out of the melody. Undo takes all of it back.",
        "Put 1 note in the melody. Undo takes all of it back.",
        "The melody already fits this phrase, so nothing was changed.",
    ]
