"""The musician can choose 5/8 and 7/8, also where PopEx does not hear them."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, score_api
from app.main import create_app
from app.score_artifacts import load_score_artifact
from app.score_sources import METER_REQUESTS, validate_meter_request
from test_meter_choice import _draft, create_job, make_settings, write_analysis_audio
from test_odd_metres import band, followed, raw_of

EIGHTH = 0.23
BARS = 48


def timed(monkeypatch, metre: int, request: str, *, drums: bool = True, beats: list[float] | None = None, **more):
    kicks, snares, others, notes = band(metre, beat=EIGHTH, bars=BARS)
    raw = raw_of(*((kicks, snares, others) if drums else ([], [], [])), notes)
    beats = followed(metre, step=2 * EIGHTH, until=BARS * metre * EIGHTH) if beats is None else beats
    timing = {"beatsSeconds": beats, "tempoBpm": 60 / (beats[1] - beats[0]), "tempoConfidence": 0.9, **more}
    monkeypatch.setattr(score_api, "_timing_of_the_beats", lambda *_given: timing)
    monkeypatch.setattr(score_api, "stored_meter_request", lambda _record: request)
    return raw, score_api.score_timing("job", None, {}, timing, raw)


def bar_lines(raw: dict, timing: dict, request: str) -> list[float]:
    meter, source, _ = score_api.score_meter({"timing": timing}, raw, request)
    assert source == "musician"
    grid = score_api.score_beat_grid({"timing": timing}, raw, beats_per_measure=meter)
    return [grid.seconds_at(bar * meter) for bar in range(len(grid.times) // meter)]


def every_bar_is_real(lines: list[float], metre: int, offset: float = 0.0) -> bool:
    inside = [at for at in lines if 0.1 < at < (BARS - 1) * metre * EIGHTH]
    places = [(at - offset) / (metre * EIGHTH) for at in inside]
    return len(inside) > BARS - 4 and all(abs(place - round(place)) * metre * EIGHTH < 0.06 for place in places)


@pytest.mark.parametrize("metre", [5, 7])
@pytest.mark.parametrize("drums", [True, False])
def test_the_chosen_bars_have_five_or_seven_eighths(monkeypatch, metre: int, drums: bool) -> None:
    raw, timing = timed(monkeypatch, metre, f"{metre}/8", drums=drums)
    assert timing["eighthsPerBar"] == metre and {beats for _at, beats in timing["sections"]} == {metre / 2}
    assert timing["tempoBpm"] == pytest.approx(30 / EIGHTH, rel=0.01)
    assert every_bar_is_real(bar_lines(raw, timing, f"{metre}/8"), metre)


def test_a_marked_bar_line_and_a_set_tempo_are_kept(monkeypatch) -> None:
    raw, timing = timed(monkeypatch, 7, "7/8", drums=False, barLineSeconds=30 * EIGHTH, tempoSource="musician")
    assert every_bar_is_real(bar_lines(raw, timing, "7/8"), 7, offset=30 * EIGHTH)


@pytest.mark.parametrize("step", [1, 2])
def test_the_first_tap_starts_a_bar(monkeypatch, step: int) -> None:
    beats = followed(7, step=step * EIGHTH, until=BARS * 7 * EIGHTH)[3 * step :]
    raw, timing = timed(monkeypatch, 7, "7/8", beats=beats, tappedBeats=True)
    assert timing["tempoBpm"] == pytest.approx(30 / EIGHTH, rel=0.01)
    assert every_bar_is_real(bar_lines(raw, timing, "7/8"), 7, offset=beats[0])


def test_too_few_beats_change_nothing(monkeypatch) -> None:
    _raw, timing = timed(monkeypatch, 7, "7/8", drums=False, beats=[0.0, 0.5])
    assert "sections" not in timing


def test_the_note_does_not_explain_the_choice_back() -> None:
    evidence = {
        "meterSource": "musician", "beatsPerMeasure": 4, "tempoBpm": 130.0, "tempoConfidence": 0.9, "meterConfidence": None,
        "tempoStable": True, "percussionEventCount": 80, "sections": True, "eighthsPerBar": 7,
    }
    notes = score_api.score_evidence_warnings({"warnings": [], "measures": [{"beats": 3.5}] * 9}, evidence)
    assert any("the one you chose" in note for note in notes)
    assert not any("repeats every" in note or "time signature changes" in note for note in notes)


@pytest.mark.parametrize("signature", ["5/8", "7/8"])
def test_the_choice_reaches_the_score_and_its_exports(tmp_path: Path, signature: str) -> None:
    assert signature in METER_REQUESTS and validate_meter_request(signature) == signature
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert signature in client.get(f"/api/jobs/{job_id}/score/meter").json()["options"]
        assert client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": signature}).status_code == 200
        # This recording has too few beats, so the draft says what to do about it.
        _draft(client, job_id)
        drafted = client.get(f"/api/jobs/{job_id}/score").json()
        assert db.get_job(settings.database_path, job_id)["score_time_signature"] in ("3/4", "4/4")
        assert any(f"You chose {signature}, but too few beats" in text for text in drafted["warnings"])
        taps = [index * 0.5 for index in range(33)]
        assert client.put(f"/api/jobs/{job_id}/score/tapped-beats", json={"beats": taps}).status_code == 200
        job = _draft(client, job_id)
        assert job["score"]["status"] == "completed" and job["score"]["stale"] is False
        record = db.get_job(settings.database_path, job_id)
        assert record["score_time_signature"] == signature
        document = load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])
        assert document["sources"]["meter"] == signature
        text = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        assert f"<beats>{signature[0]}</beats>" in text and "<beat-type>8</beat-type>" in text


def test_a_tempo_for_a_song_heard_in_seven_eighths_keeps_its_bars(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    db.update_job(settings.database_path, job_id, score_time_signature="7/8")
    assert db.set_score_tempo_request(settings.database_path, job_id, 131) == "saved"
    assert db.get_job(settings.database_path, job_id)["score_meter_request"] == "7/8"
