"""Corrections follow what they corrected when a redraft renumbers it (Cycle 80)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app import db
from app.score_corrections import (
    CorrectionError,
    anchor_operations,
    apply_corrections,
    new_operation,
    validate_log,
)
from app.transcription_events import write_raw_transcription
from test_harmony_api import make_settings
from test_score_corrections import add, build, client_for, hits_of, notes_of, saved, stored_document
from test_score_percussion import create_drum_job, drum_raw_payload


@pytest.fixture()
def document(tmp_path: Path) -> dict:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
    return stored_document(settings, job_id)


def renumbered(document: dict) -> dict:
    """The same events under each other's numbers, as another transcription would give them."""
    moved = copy.deepcopy(document)
    for items, key in ((notes_of(moved), "id"), (hits_of(moved), "eventId")):
        numbers = list(dict.fromkeys(item[key] for item in items))
        renamed = dict(zip(numbers, numbers[1:] + numbers[:1]))
        for item in items:
            item[key] = renamed[item[key]]
    return moved


def described(items: list[dict]) -> list[tuple]:
    return sorted(
        (item.get("startSeconds", item.get("rawTimeSeconds")), item.get("midiNote", item.get("broadVoice")))
        for item in items
    )


def test_corrections_follow_renumbered_notes_and_hits(document: dict) -> None:
    note, hit = notes_of(document)[0], hits_of(document)[0]
    operations = [
        new_operation({"op": "delete_note", "target": {"noteId": note["id"]}}),
        new_operation({"op": "delete_hit", "target": {"eventId": hit["eventId"], "hitIndex": hit["hitIndex"]}}),
    ]
    stored = anchor_operations(document, operations)
    before, _ = apply_corrections(document, stored)
    after, report = apply_corrections(renumbered(document), stored)
    assert report["notApplicable"] == []
    assert described(notes_of(after)) == described(notes_of(before))
    assert described(hits_of(after)) == described(hits_of(before))
    # Without the anchor, the number alone deletes another note.
    wrong, _ = apply_corrections(renumbered(document), operations)
    assert described(notes_of(wrong)) != described(notes_of(before))


def test_a_later_correction_of_the_same_note_follows_it_too(document: dict) -> None:
    note = notes_of(document)[0]
    stored = anchor_operations(
        document,
        [
            new_operation({"op": "set_pitch", "target": {"noteId": note["id"]}, "midiNote": 62}),
            new_operation({"op": "set_pitch", "target": {"noteId": note["id"]}, "midiNote": 64}),
        ],
    )
    # The anchor is the prediction, not the pitch the first correction gave.
    assert {item["anchor"]["note"]["midiNote"] for item in stored} == {note["midiNote"]}
    after, report = apply_corrections(renumbered(document), stored)
    changed = [item for item in notes_of(after) if item["startSeconds"] == note["startSeconds"]]
    assert 64 in {item["midiNote"] for item in changed}
    assert len(report["applied"]) == 2 and len(report["notes"]) == 1


def test_a_number_that_now_means_another_sound_is_reported(document: dict) -> None:
    note, hit = notes_of(document)[0], hits_of(document)[0]
    stored = anchor_operations(
        document,
        [
            new_operation({"op": "delete_note", "target": {"noteId": note["id"]}}),
            new_operation({"op": "delete_hit", "target": {"eventId": hit["eventId"], "hitIndex": hit["hitIndex"]}}),
        ],
    )
    changed = copy.deepcopy(document)
    next(item for item in notes_of(changed) if item["id"] == note["id"])["midiNote"] += 1
    for item in hits_of(changed):
        if item["eventId"] == hit["eventId"]:
            item["rawKind"] = "tom"
    after, report = apply_corrections(changed, stored)
    assert [item["reason"] for item in report["notApplicable"]] == [
        "The note is not in this score.",
        "The drum hit is not in this score.",
    ]
    assert described(notes_of(after)) == described(notes_of(changed))
    assert described(hits_of(after)) == described(hits_of(changed))


def test_bar_corrections_follow_the_bar_or_are_reported(document: dict) -> None:
    assert len(document["measures"]) >= 2
    chord = new_operation({"op": "set_chord", "target": {"measureIndex": 1}, "symbol": "Dm7"})
    stored = anchor_operations(document, [chord])
    first = document["measures"][0]
    length = first["endSeconds"] - first["startSeconds"]

    def shifted(share: float) -> dict:
        moved = copy.deepcopy(document)
        for measure in moved["measures"]:
            measure["startSeconds"] += share * length
            measure["endSeconds"] += share * length
        return moved

    after, _ = apply_corrections(shifted(0.05), stored)
    assert after["measures"][1]["chordSymbol"] == "Dm7"
    # The song's second bar is now called the first.
    after, report = apply_corrections(shifted(1.0), stored)
    assert after["measures"][0]["chordSymbol"] == "Dm7" and after["measures"][1]["chordSymbol"] != "Dm7"
    assert list(report["chords"]) == ["0"]
    # Half a bar later, the chord is heard in the second half of one bar and the first half of the next.
    after, report = apply_corrections(shifted(0.5), stored)
    assert report["notApplicable"] == [] and report["chords"]
    # Without the beats of its bar, as in an older log, the chord is not guessed.
    stored[0]["anchor"] = {"barSeconds": stored[0]["anchor"]["barSeconds"]}
    after, report = apply_corrections(shifted(0.5), stored)
    assert "bar lines moved" in report["notApplicable"][0]["reason"]
    assert all(measure["chordSymbol"] != "Dm7" for measure in after["measures"])


def test_added_notes_and_hits_keep_their_bar(document: dict) -> None:
    stored = anchor_operations(
        document, [new_operation({"op": "add_hit", "measureIndex": 1, "beat": 1, "broadVoice": "mid_drum"})]
    )
    bar = document["measures"][1]
    assert stored[0]["anchor"] == {
        "barSeconds": pytest.approx(bar["startSeconds"], abs=1e-3),
        "barEndSeconds": pytest.approx(bar["endSeconds"], abs=1e-3),
        "beatSeconds": pytest.approx((bar["endSeconds"] - bar["startSeconds"]) / 4, abs=1e-3),
        "barBeats": 4,
    }
    after, report = apply_corrections(document, stored)
    assert report["applied"] == [stored[0]["id"]]
    assert any(hit["rawKind"] == "added" for hit in after["measures"][1]["percussionHits"])


def test_a_new_transcription_keeps_the_correction_on_its_hit(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        hits = hits_of(saved(client, job_id))
        hit = hits[-1]
        response = add(client, job_id, 0, {"op": "delete_hit", "target": {"eventId": hit["eventId"], "hitIndex": hit["hitIndex"]}})
        assert response.status_code == 200, response.text
        # The anchor is bookkeeping, not part of the reply.
        assert "anchor" not in response.text
        payload = drum_raw_payload()
        numbers = [event["id"] for event in payload["percussionEvents"]]
        renamed = dict(zip(numbers, numbers[1:] + numbers[:1]))
        for event in payload["percussionEvents"]:
            event["id"] = renamed[event["id"]]
        for candidate in payload["alignmentCandidates"]:
            candidate["eventId"] = renamed.get(candidate["eventId"], candidate["eventId"])
        payload["createdAt"] = "2026-08-14T05:00:00+00:00"
        write_raw_transcription(job_id, settings, payload)
        db.update_job(settings.database_path, job_id, transcribed_at=payload["createdAt"])
        build(client, job_id, force=True)
        state = client.get(f"/api/jobs/{job_id}/score/corrections").json()
        after = hits_of(saved(client, job_id))
    assert state["appliedCount"] == 1 and state["notApplicable"] == []
    kept = [(item["rawTimeSeconds"], item["rawKind"]) for item in hits]
    kept.remove((hit["rawTimeSeconds"], hit["rawKind"]))
    assert sorted((item["rawTimeSeconds"], item["rawKind"]) for item in after) == sorted(kept)


def test_older_logs_are_anchored_once_when_popex_starts(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    operation = new_operation({"op": "set_pitch", "target": {"noteId": "p_c"}, "midiNote": 62})
    undone = new_operation({"op": "delete_note", "target": {"noteId": "p_e"}})
    log = {"schemaVersion": 1, "revision": 1, "operations": [operation], "redo": [undone]}
    with client_for(settings) as client:
        build(client, job_id)
        assert db.save_score_corrections(
            settings.database_path, job_id, expected_revision=0, revision=1, payload=json.dumps(log)
        ) == "saved"
    with client_for(settings) as client:
        state = client.get(f"/api/jobs/{job_id}/score/corrections").json()
    upgraded = json.loads(db.get_score_corrections(settings.database_path, job_id))
    assert state["revision"] == 1 and state["appliedCount"] == 1
    assert upgraded["schemaVersion"] == 4
    assert upgraded["operations"][0]["anchor"]["note"]["midiNote"] == 60
    assert upgraded["redo"][0]["anchor"]["note"]
    assert validate_log(upgraded) == upgraded
    # A log edited meanwhile is never overwritten.
    assert not db.annotate_score_corrections(settings.database_path, job_id, revision=0, payload="{}")


@pytest.mark.parametrize(
    "anchor",
    [
        {},
        {"place": 1},
        {"note": {"line": "bass", "midiNote": 40}},
        {"note": {"line": "", "midiNote": 40, "seconds": 1.0}},
        {"note": {"line": "bass", "midiNote": 400, "seconds": 1.0}},
        {"hit": {"kind": "kick", "seconds": -1}},
        {"hit": {"kind": "kick", "seconds": True}},
        {"barSeconds": float("nan")},
        {"barSeconds": 2.0, "barBeats": 4},
        {"barEndSeconds": 4.0, "beatSeconds": 0.5, "barBeats": 4},
        {"barSeconds": 2.0, "barEndSeconds": 4.0, "beatSeconds": 0, "barBeats": 4},
        {"barSeconds": 2.0, "barEndSeconds": 4.0, "beatSeconds": 0.5, "barBeats": 3.25},
    ],
)
def test_malformed_anchors_are_rejected(anchor: dict) -> None:
    operation = {**new_operation({"op": "delete_note", "target": {"noteId": "p_c"}}), "anchor": anchor}
    with pytest.raises(CorrectionError):
        validate_log({"schemaVersion": 2, "revision": 1, "operations": [operation], "redo": []})
