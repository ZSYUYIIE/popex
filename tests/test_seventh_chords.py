"""Seventh chords heard in the accompaniment (cycle 49)."""

from __future__ import annotations

import numpy as np
import pytest

from app.audio_chords import (
    AUDIO_CHORDS_VERSION,
    AudioChordsError,
    _seventh_suffix,
    build_audio_chords_artifact,
    recognize_chords,
)
from test_audio_chords import BEAT, JOB_ID, NOTE, SR, bar_symbols, drums, tone

QUALITIES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10)}


def split(symbol: str) -> tuple[int, str]:
    name = symbol[:2] if len(symbol) > 1 and symbol[1] in "#b" else symbol[:1]
    return NOTE[name], symbol[len(name):]


def stems(bars: list[str], *, meter: int = 4, seventh_level: float = 0.2):
    """Accompaniment and bass for one chord per bar, the seventh at ``seventh_level``."""
    parts, basses = [], []
    for symbol in bars:
        root, quality = split(symbol)
        for _ in range(meter):
            steps = QUALITIES[quality]
            chord = sum(
                tone(60 + (root + step) % 12, BEAT, level=seventh_level if step >= 10 else 0.2)
                for step in steps
            )
            parts.append(chord.astype("float32"))
            basses.append(tone(36 + root, BEAT, level=0.3))
    beats = [index * BEAT for index in range(len(bars) * meter + 1)]
    return np.concatenate(parts), np.concatenate(basses), beats


def test_sevenths_in_the_accompaniment_are_named():
    bars = ["C", "C", "Am7", "Am7", "Dm7", "Dm7", "G7", "G7", "Cmaj7", "Cmaj7", "F", "F"]
    accompaniment, bass, beats = stems(bars)
    result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    assert bar_symbols(result) == bars


def test_plain_triads_never_gain_a_seventh():
    bars = ["C", "C", "Am", "Am", "F", "F", "G", "G", "Em", "Em", "Dm", "Dm", "E", "E", "A", "A"]
    accompaniment, bass, beats = stems(bars)
    result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    assert bar_symbols(result) == bars


def test_a_faint_seventh_is_left_as_the_triad():
    accompaniment, bass, beats = stems(["G7", "G7", "C", "C"], seventh_level=0.05)
    result = recognize_chords(beats, meter=4, accompaniment=accompaniment, bass=bass)
    assert bar_symbols(result) == ["G", "G", "C", "C"]


def test_the_full_mix_alone_never_claims_a_seventh():
    bars = ["G7", "G7", "Cmaj7", "Cmaj7", "Am7", "Am7"]
    accompaniment, bass, beats = stems(bars)
    mix = accompaniment + bass + drums(len(accompaniment) / SR)
    result = recognize_chords(beats, meter=4, mix=mix)
    assert result["source"] == "mix"
    assert bar_symbols(result) == ["G", "G", "C", "C", "Am", "Am"]


def test_the_seventh_rule_on_profiles():
    def profile(**levels):
        values = np.zeros(12)
        for name, level in levels.items():
            values[NOTE[name.replace("s", "#")]] = level
        return values

    triad = {"C": 0.7, "E": 0.4, "G": 0.45}
    assert _seventh_suffix(profile(**triad), 0, "maj") == ""
    assert _seventh_suffix(profile(**triad, As=0.38), 0, "maj") == "7"
    assert _seventh_suffix(profile(**triad, B=0.38), 0, "maj") == "maj7"
    # Overtones of the third put some energy on the major seventh: not enough.
    assert _seventh_suffix(profile(**triad, B=0.2), 0, "maj") == ""
    # Both sevenths loud: neither is named.
    assert _seventh_suffix(profile(**triad, As=0.38, B=0.38), 0, "maj") == ""
    # A loud passing note outside the chord makes the seventh unclear.
    assert _seventh_suffix(profile(**triad, As=0.38, D=0.35), 0, "maj") == ""
    # A minor triad takes only the minor seventh.
    minor = {"A": 0.7, "C": 0.4, "E": 0.45}
    assert _seventh_suffix(profile(**minor, G=0.4), 9, "min") == "7"
    assert _seventh_suffix(profile(**minor, Gs=0.4), 9, "min") == ""


def _artifact(symbol: str) -> dict:
    result = {
        "source": "stems",
        "scaleTonic": "C",
        "beats": 4,
        "segments": [
            {
                "id": "c000001", "startSeconds": 0.0, "endSeconds": 2.0, "beats": 4,
                "symbol": symbol, "confidence": 0.8, "noChord": False, "stemShare": 1.0,
            }
        ],
    }
    return build_audio_chords_artifact(
        result, job_id=JOB_ID, created_at="2026-11-26T00:00:00Z",
        harmony_created_at="2026-11-26T00:00:00Z", analysis_version="a1", grid_version=None,
    )


@pytest.mark.parametrize("symbol", ["C7", "Cmaj7", "C#m7", "Bbm7", "Ebmaj7", "F#7"])
def test_saved_results_accept_the_seventh_symbols(symbol):
    artifact = _artifact(symbol)
    assert artifact["segments"][0]["symbol"] == symbol
    assert artifact["chordsVersion"] == AUDIO_CHORDS_VERSION == "audio-chords-v10"


@pytest.mark.parametrize("symbol", ["Cm7b5", "C9", "Csus4", "Cmmaj7", "C/E", "Cdim7"])
def test_saved_results_refuse_other_qualities(symbol):
    with pytest.raises(AudioChordsError):
        _artifact(symbol)


def test_older_scores_with_chords_are_offered_a_redraft_for_sevenths():
    from app.score_pipeline import score_outdated_reason

    old = {"score_version": "score-pipeline-v11", "score_chord_symbol_count": 8}
    assert score_outdated_reason(old) == "seventh-chords"
    assert score_outdated_reason({**old, "score_chord_symbol_count": 0}) is None
    assert score_outdated_reason({**old, "score_version": "score-pipeline-v12"}) != "seventh-chords"


def test_drafting_again_rehears_chords_saved_before_sevenths(tmp_path):
    import json

    from fastapi.testclient import TestClient

    from app import db
    from app.audio_chords import audio_chords_file_name
    from app.main import create_app
    from test_audio_chords_pipeline import write_analysis_audio
    from test_harmony_api import create_job, make_settings

    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        record = db.get_job(settings.database_path, job_id)
        path = settings.exports_dir / job_id / audio_chords_file_name(record["harmonized_at"])
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["chordsVersion"] == AUDIO_CHORDS_VERSION
        saved["chordsVersion"] = "audio-chords-v1"  # heard before sevenths could be named
        path.write_text(json.dumps(saved), encoding="utf-8")
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        progress = client.get(f"/api/jobs/{job_id}").json()["draft"]["progress"]
        outcomes = {step["key"]: step["outcome"] for step in progress["steps"]}
        assert outcomes["harmonize"] == "ran"
        # A third draft with current chords reuses them.
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        progress = client.get(f"/api/jobs/{job_id}").json()["draft"]["progress"]
    outcomes = {step["key"]: step["outcome"] for step in progress["steps"]}
    assert outcomes["harmonize"] == "reused"


def test_sevenths_heard_in_the_stems_reach_the_score_and_musicxml(tmp_path, monkeypatch):
    """Harmony stage with separated stems, then the saved score and its MusicXML."""
    import sqlite3
    from types import SimpleNamespace

    import soundfile as sf

    from app import audio_chords_pipeline
    from app.separation import STEM_MANIFEST_RELATIVE_PATH
    from test_audio_chords_pipeline import build_score, publish
    from test_harmony_api import create_job, make_settings, publish_harmony

    bars = ["G7", "G7", "C", "C", "Am7", "Am7", "Fmaj7", "Fmaj7"]
    settings = make_settings(tmp_path)
    # The few notes this job has saved are not of this music.
    monkeypatch.setattr(audio_chords_pipeline, "_chord_notes", lambda raw: [])
    job_id = create_job(settings)
    publish_harmony(settings, job_id)
    accompaniment, bass, _ = stems(bars)
    job_dir = settings.exports_dir / job_id
    mix = accompaniment + bass + drums(len(accompaniment) / SR)
    sf.write(job_dir / "analysis.wav", mix, SR, subtype="PCM_16")
    sf.write(job_dir / "other.wav", accompaniment, SR, subtype="PCM_16")
    sf.write(job_dir / "bass.wav", bass, SR, subtype="PCM_16")
    with sqlite3.connect(settings.database_path) as connection:
        connection.execute(
            "UPDATE jobs SET separation_status = 'completed', stem_manifest_file_name = ? WHERE id = ?",
            (STEM_MANIFEST_RELATIVE_PATH, job_id),
        )
    monkeypatch.setattr(audio_chords_pipeline, "load_stem_manifest", lambda *_: {"stems": []})
    monkeypatch.setattr(
        audio_chords_pipeline,
        "resolve_stem_artifact",
        lambda _job, stem, *_: SimpleNamespace(path=job_dir / f"{stem}.wav"),
    )
    assert publish(settings, job_id) is not None
    from app.audio_chords import load_audio_chords_artifact
    from test_harmony_api import HARMONY_CREATED_AT

    heard = load_audio_chords_artifact(settings, job_id, HARMONY_CREATED_AT)
    assert heard["source"] == "stems+mix"
    assert bar_symbols(heard)[: len(bars)] == bars

    # The fixture transcription covers the first bar only, so the score has one bar.
    details = build_score(settings, job_id)
    assert details["measures"][0]["chordSymbol"] == "G7"
    assert "7, maj7 or m7 only where the separated accompaniment" in details["layers"]["chordSymbols"]["note"]

    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings)) as client:
        response = client.get(details["downloadUrls"]["musicxml"])
    assert response.status_code == 200
    assert '<kind text="7">dominant</kind>' in response.text
