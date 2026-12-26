"""Without drums, a tempo that may be twice what a musician counts is not written as if it were sure (Cycle 253)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from app import bar_path, db, pulse_level
from app.bar_path import find_bars
from app.score_artifacts import ScoreArtifactValidationError, validate_score_artifact
from app.score_pipeline import construct_score, score_outdated_reason
from app.score_sources import current_score_fingerprint
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_pulse_level import ballad

NOTE = "You may count this song half as fast"


def pulses(bpm: float, count: int) -> list[float]:
    return [pulse * 60 / bpm for pulse in range(count)]


def test_a_chord_on_every_beat_may_be_eighths() -> None:
    unsure = find_bars(ballad(1, struck=4), pulses(116, 64), beats=4)
    assert unsure.perhaps_halved and not unsure.halved
    # Chords on the eighths between the beats say that the beats are quarters.
    assert not find_bars(ballad(1, struck=8), pulses(116, 64), beats=4).perhaps_halved
    # Too slow to be eighths, clearly eighths, and a tempo the musician set.
    assert not find_bars(ballad(1, struck=4), pulses(80, 64), beats=4).perhaps_halved
    sure = find_bars(ballad(2), pulses(120, 128), beats=4)
    assert sure.halved and not sure.perhaps_halved
    assert not find_bars(ballad(1, struck=4), pulses(116, 64), beats=4, pulses_are_beats=True).perhaps_halved


@pytest.mark.parametrize(("lead", "level"), [(0.1, "quarters"), (0.5, "perhaps-eighths"), (1.2, "perhaps-eighths"), (1.5, "eighths")])
def test_the_lead_of_the_slower_way_decides(monkeypatch, lead: float, level: str) -> None:
    monkeypatch.setattr(pulse_level, "probabilities", lambda _model, rows: np.array([0.4] * 4 + [0.4 * lead] * (len(rows) - 4)))
    assert pulse_level.pulse_level(ballad(1), 64, 60 / 116, np.zeros(64)) == level


def _document(tmp_path: Path, **request) -> dict:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    analysis = settings.exports_dir / job_id / "analysis" / "audio-analysis.json"
    saved = json.loads(analysis.read_text(encoding="utf-8"))
    saved["timing"].update(beatsSeconds=[0.25 + beat * 60 / 116 for beat in range(64)], tempoBpm=116.0, meter=4)
    analysis.write_text(json.dumps(saved), encoding="utf-8")
    record = {**db.get_job(settings.database_path, job_id), **request}
    return construct_score(
        job_id, settings, record, lambda *_: None, attempt_id="a" * 32, expected_fingerprint=current_score_fingerprint(record)
    ).payload


@pytest.mark.parametrize("doubt", [True, False])
def test_the_score_names_the_slower_tempo(tmp_path: Path, monkeypatch, doubt: bool) -> None:
    import app.score_api as score_api

    bars = bar_path.BarPath(
        beats=tuple(0.25 + beat * 60 / 116 for beat in range(64)), first_bar=0, beats_per_bar=4, halved=False,
        perhaps_halved=doubt, eighths_in_threes=False, slips=0, moved_half=False, chance=0.8, place_chance=0.8,
    )  # fmt: skip
    monkeypatch.setattr(score_api, "_free_bars", lambda *_args, **_options: bars)
    document = _document(tmp_path)
    assert document["timing"]["tempoBpm"] == pytest.approx(116, abs=0.5)
    notes = [text for text in document["warnings"] if text.startswith(NOTE)]
    if not doubt:
        assert document["timing"]["slowerTempoBpm"] is None and not notes
        return
    assert document["timing"]["slowerTempoBpm"] == pytest.approx(58, abs=0.3)
    assert len(notes) == 1 and "58 beats per minute" in notes[0] and "Half as fast" in notes[0]
    validate_score_artifact(document)
    for wrong in (116.0, "58", True, -1):
        with pytest.raises(ScoreArtifactValidationError):
            validate_score_artifact({**document, "timing": {**document["timing"], "slowerTempoBpm": wrong}})
    # A score of the version before has no such field and stays readable.
    older = json.loads(json.dumps(document))
    older["schemaVersion"] = 27
    with pytest.raises(ScoreArtifactValidationError):
        validate_score_artifact(older)
    del older["timing"]["slowerTempoBpm"]
    assert validate_score_artifact(older)["schemaVersion"] == 27


def test_drafts_of_the_version_before_stay_up_to_date() -> None:
    record = {"score_version": "score-pipeline-v62", "score_note_count": 12, "percussion_event_count": 0, "tempo_bpm": 116.0}
    assert score_outdated_reason(record) is None


def _html(timing: dict, **choice) -> str:
    summary = {**SUMMARY, "tempoChoice": {"tempo": None, "settingsUrl": "/api/jobs/done/score/tempo", **choice}}
    return _run_node(f"""
t.setDetail("done",{json.dumps({**DETAIL, "timing": {**DETAIL["timing"], "tempoBpm": 116.0, **timing}})});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",score:{json.dumps(summary)}}})}}));
""")["html"]


def test_the_page_offers_the_slower_tempo_first() -> None:
    unsure, sure = _html({"slowerTempoBpm": 58.0}), _html({"slowerTempoBpm": None})
    assert "Or perhaps 58" in unsure and unsure.index("Half as fast, 58") < unsure.index("Twice as fast, 232")
    assert "Or perhaps" not in sure and sure.index("Twice as fast, 232") < sure.index("Half as fast, 58")
    assert "Or perhaps" not in _html({}) and "Or perhaps" not in _html({"slowerTempoBpm": "<b>"})
    chosen = _html({"slowerTempoBpm": 58.0}, tempo=116)
    assert "You set 116" in chosen and "Or perhaps" not in chosen
