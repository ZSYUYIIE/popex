"""The musician can choose 5/8 and 7/8, also where PopEx does not hear them."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, score_api
from app.main import create_app
from app.odd_metres import bars_around
from app.score_artifacts import load_score_artifact
from app.score_sources import METER_REQUESTS, validate_meter_request
from app.short_bars import shared_length
from test_frontend_score import DETAIL, SUMMARY, _run_node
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


@pytest.mark.parametrize("tapped", [[0, 1, 2, 3, 4, 5, 6], [0, 2, 4], [0, 3, 5], [0, 2, 4, 6], None])
def test_the_first_tap_starts_a_bar(tapped: list[int] | None) -> None:
    raw = raw_of(*band(7, beat=EIGHTH, bars=BARS)[:3], band(7, beat=EIGHTH, bars=BARS)[3])
    places = [7 * bar + tap for bar in range(BARS) for tap in tapped] if tapped else range(0, 7 * BARS, 2)
    taps = [(place + 3) * EIGHTH + 0.01 * (-1) ** number for number, place in enumerate(places)]
    record = {"score_meter_request": "7/8", "score_tapped_beats_request": json.dumps(taps)}
    timing = score_api.score_timing("job", None, record, {"beatsSeconds": [], "tempoBpm": 120.0}, raw)
    assert timing["tempoBpm"] == pytest.approx(30 / EIGHTH, rel=0.02) and timing["tappedBeats"] == len(taps)
    assert every_bar_is_real(bar_lines(raw, timing, "7/8"), 7, offset=3 * EIGHTH)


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


@pytest.mark.parametrize("others, line, expected", [
    ([], 20, [(-1, 7), (6, 7), (13, 7), (20, 7), (27, 7)]),
    ([(20.2, 8)], 20, [(-1, 7), (6, 7), (13, 7), (20, 8), (28, 7)]),
    # The bars after it are right: those before it end where it starts.
    ([(18.0, 4)], 22, [(-3, 7), (4, 7), (11, 7), (18, 4), (22, 7), (29, 7)]),
    ([(6.0, 5), (18.0, 9)], 18, [(-1, 7), (6, 5), (11, 7), (18, 9), (27, 7)]),
    ([(6.0, 5), (18.0, 9)], 11, [(-1, 7), (6, 5), (11, 7), (18, 9), (27, 7)]),
])
def test_marked_bars_move_the_bars_beyond_them(others, line, expected) -> None:
    assert bars_around(line, 7, first=0.5, end=30, others=others) == expected


@pytest.mark.parametrize("beats", [1, 1.5, 2, 2.5, 3, 4, 4.5])
@pytest.mark.parametrize("drums", [True, False])
def test_one_bar_of_seven_eight_has_another_length(monkeypatch, beats: float, drums: bool) -> None:
    """Bar 21 keeps its start, and every later bar moves by what it has more or less."""
    bar = 7 * EIGHTH
    marked = {"barLineSeconds": 20 * bar, "shortBars": [{"seconds": 20 * bar, "beats": beats}]}
    raw, timing = timed(monkeypatch, 7, "7/8", drums=drums, **marked)
    lines = [at for at in bar_lines(raw, timing, "7/8") if 0.1 < at < 40 * bar]
    moved = (beats - 3.5) * 2 * EIGHTH
    wanted = [index * bar + (moved if index > 20 else 0) for index in range(1, 42)]
    assert all(min(abs(at - want) for want in wanted) < 0.06 for at in lines) and len(lines) > 37
    assert sorted({length for _at, length in timing["sections"]}) == sorted({3.5, beats})


@pytest.mark.parametrize("lengths, named", [
    ([3.5] * 9, 3.5), ([3.5] * 5 + [None] + [3.5] * 5, 3.5), ([None, 3.5, 3.5, 3.5, None], 3.5), ([2.5, 2.5, 1.5, 2.5, 2.5], 2.5),
    ([None] * 6 + [3.5] + [None] * 6, None), ([3] * 6 + [None] * 2, None), ([None, 3, 3, None], 3), ([3.5] * 4 + [None] * 4, None), ([], None),
])
def test_most_bars_of_eighths_name_the_time_signature(lengths, named) -> None:
    assert shared_length([{} if beats is None else {"beats": beats} for beats in lengths], 4) == named


def test_a_bar_of_four_is_marked_among_bars_of_seven_eight(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        base = f"/api/jobs/{job_id}/score"
        assert client.put(f"{base}/meter", json={"meter": "7/8"}).status_code == 200
        assert client.put(f"{base}/tapped-beats", json={"beats": [index * 0.5 for index in range(33)]}).status_code == 200
        _draft(client, job_id)
        choice = client.get(f"{base}/short-bars").json()
        assert choice["usualBeats"] == 3.5 and choice["beats"] == [1, 1.5, 2, 2.5, 3, 4, 4.5]
        assert client.post(f"{base}/short-bars", json={"measureIndex": 2, "beats": 3.5, "right": "before"}).status_code == 422

        def drafted():
            record = db.get_job(settings.database_path, job_id)
            return record, load_score_artifact(job_id, settings, artifact_file_name=record["score_artifact_file_name"])

        before = drafted()[1]
        for index, beats in ((2, 4), (4, 4.5)):
            saved = client.post(f"{base}/short-bars", json={"measureIndex": index, "beats": beats, "right": "before"})
            # Only what the musician marked is listed, not every bar of 7/8.
            assert saved.status_code == 200 and [bar["beats"] for bar in saved.json()["bars"]] == [4, 4.5][: index // 2]
            _draft(client, job_id)
        record, document = drafted()
        assert record["score_time_signature"] == "7/8" and document["timing"]["beatsPerMeasure"] == 5
        assert [bar.get("beats") for bar in document["measures"][:6]] == [3.5, 3.5, 4, 3.5, 4.5, 3.5]
        assert document["measures"][2]["startSeconds"] == pytest.approx(before["measures"][2]["startSeconds"], abs=0.02)
        assert document["measures"][3]["startSeconds"] == pytest.approx(before["measures"][3]["startSeconds"] + 0.25, abs=0.02)
        assert any("bar 3 has 4 beats, bar 5 has 4.5 beats" in text for text in document["warnings"])
        assert not any("time signature changes" in text for text in document["warnings"])
        text = client.get(f"{base}/saved/download?format=musicxml").text
        assert [int(beats) for beats in re.findall(r"<beats>(\d+)</beats>", text)][:5] in ([7, 4, 7, 9, 7], [7, 8, 7, 9, 7])
        assert client.delete(f"{base}/short-bars/0").status_code == 200
        _draft(client, job_id)
        # The other one stays at its moment in the recording, and the bars before it are counted back from there.
        lengths = [bar.get("beats") for bar in drafted()[1]["measures"]]
        assert lengths.count(4.5) == 1 and 4 not in lengths and lengths[:4] == [3.5] * 4


def test_the_page_lists_only_the_other_bars() -> None:
    bars = [{"measureIndex": index, "startSeconds": index * 2, "endSeconds": index * 2 + 2, "chordSymbol": "C", "chordChanges": [], "harmony": [],
             "percussionHits": [], "notes": [], "beats": 3.5} for index in range(4)]
    detail = {**DETAIL, "timing": {**DETAIL["timing"], "beatsPerMeasure": 4}, "measures": bars}
    choice = {"set": False, "bars": [], "beats": [1, 1.5, 2, 2.5, 3, 4, 4.5], "usualBeats": 3.5, "settingsUrl": "/api/jobs/done/score/short-bars"}
    shown = _run_node(f"""
t.setDetail("done", {json.dumps(detail)});
const show=bars=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)},shortBarChoice:{{...{json.dumps(choice)},...bars}}}}}});
console.log(JSON.stringify({{found:show({{}}),marked:show({{set:true,bars:[{{seconds:4,beats:4}}]}})}}));
""")
    assert "short-bar-list" not in shown["found"] and "found</span>" not in shown["found"]
    assert '<option value="4" selected>4 beats</option>' in shown["found"] and "Change it" in shown["found"]
    assert "A longer or shorter bar" in shown["found"] and "You set 1 other bar" in shown["marked"]
    assert "Bar 3 at 0:04 has <strong>4 beats</strong>" in shown["marked"]
