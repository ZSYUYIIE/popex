"""Notes that only leak into a separated stem are left out (Cycle 94)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app import transcription_pipeline as pipeline
from app.score_pipeline import score_outdated_reason
from app.stem_levels import audible_notes, level_envelope
from test_frontend_score import SUMMARY, _run_node

SR = 22_050


def _tone(moments: list[tuple[float, float, float]], seconds: float = 12.0, pitch: float = 220.0) -> np.ndarray:
    """A tone that sounds at ``(start, end, level)`` and is silent elsewhere."""
    t = np.arange(int(SR * seconds)) / SR
    gain = np.zeros_like(t)
    for start, end, level in moments:
        gain[(t >= start) & (t < end)] = level
    return gain * np.sin(2 * np.pi * pitch * t)


def _write(path: Path, audio: np.ndarray) -> Path:
    sf.write(path, audio.astype(np.float32), SR, subtype="FLOAT")
    return path


def _event(start: float, midi: int = 60) -> dict:
    return {"startSeconds": start, "endSeconds": start + 0.4, "midiNote": midi}


def _selection(paths: dict[str, Path], mix: Path, *, separated: bool = True) -> pipeline._InputSelection:
    names = pipeline._InputSelection.__dataclass_fields__
    values = {name: None for name in names}
    values.update(analysis_audio=mix, pitched_inputs=tuple(paths.items()), percussion_input=("drums", mix))
    if "separation" in names:
        values["separation"] = object() if separated else None
    return pipeline._InputSelection(**values)


def _output(kind: str, starts: list[float]) -> pipeline._DetectorOutput:
    return pipeline._DetectorOutput(kind, "basic-pitch", tuple(_event(start) for start in starts), (), "stem")


@pytest.fixture()
def stems(tmp_path: Path) -> dict[str, Path]:
    """A singer who rests from 4 to 8 seconds while the band plays on and leaks 24 dB down."""
    band = _tone([(0, 12, 0.3)], pitch=165)
    voice = _tone([(0, 4, 0.3), (8, 11, 0.3)])
    return {
        "vocals": _write(tmp_path / "vocals.wav", voice + band * 10 ** (-24 / 20)),
        "other": _write(tmp_path / "other.wav", band + voice * 10 ** (-24 / 20)),
    }


def test_leaks_in_a_rest_are_left_out_and_counted(stems: dict[str, Path], tmp_path: Path) -> None:
    warnings: list[str] = []
    outputs = [_output("vocals", [1.0, 4.5, 6.0, 9.0]), _output("other", [1.0, 5.0, 11.5])]
    voice, band = pipeline._audible_outputs(outputs, _selection(stems, stems["other"]), warnings)
    assert [event["startSeconds"] for event in voice.events] == [1.0, 9.0]
    assert band.events == outputs[1].events
    assert len(warnings) == 1 and warnings[0].startswith("2 note(s) were left out") and "leaking" in warnings[0]


def test_a_quiet_verse_the_singer_carries_alone_is_kept(tmp_path: Path) -> None:
    voice = level_envelope(_write(tmp_path / "v.wav", _tone([(0, 4, 0.3), (4, 8, 0.02)])))
    silent_band = level_envelope(_write(tmp_path / "o.wav", _tone([(0, 4, 0.3), (4, 8, 0.004)])))
    loud_band = level_envelope(_write(tmp_path / "l.wav", _tone([(0, 8, 0.3)])))
    notes = [_event(1.0), _event(5.0)]
    assert audible_notes(notes, voice, [silent_band]) == [True, True]
    assert audible_notes(notes, voice, [loud_band]) == [True, False]
    # A little quieter than usual under a loud band is still singing.
    softer = level_envelope(_write(tmp_path / "s.wav", _tone([(0, 4, 0.3), (4, 8, 0.07)])))
    assert audible_notes(notes, softer, [loud_band]) == [True, True]


def test_noise_after_the_music_is_no_note(tmp_path: Path) -> None:
    mix = _write(tmp_path / "mix.wav", _tone([(0, 8, 0.4), (8, 12, 0.002)]))
    warnings: list[str] = []
    [kept] = pipeline._audible_outputs(
        [_output("mix_melody", [1.0, 7.0, 10.0])], _selection({"full_mix": mix}, mix, separated=False), warnings
    )
    assert [event["startSeconds"] for event in kept.events] == [1.0, 7.0]
    assert "near silence" in warnings[0]


def test_nothing_changes_without_leaks_or_without_the_audio(stems: dict[str, Path], tmp_path: Path) -> None:
    outputs = [_output("vocals", [1.0, 5.0])]
    warnings: list[str] = []
    missing = {**stems, "vocals": tmp_path / "gone.wav"}
    assert pipeline._audible_outputs(outputs, _selection(missing, stems["other"]), warnings) == outputs
    sung = [_output("vocals", [1.0, 9.0])]
    assert pipeline._audible_outputs(sung, _selection(stems, stems["other"]), warnings) == sung
    assert warnings == []
    assert audible_notes([_event(50.0)], level_envelope(stems["vocals"])) == [True]  # past the end of the file
    assert audible_notes([_event(1.0)], np.zeros(0)) == [True]


def test_older_scores_from_stems_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-v64", "score_note_count": 12, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v8", "separation_status": "completed",
    }
    assert score_outdated_reason(record) == "leaked-notes"
    assert score_outdated_reason({**record, "separation_status": "not_started"}) != "leaked-notes"
    assert score_outdated_reason({**record, "transcription_version": "stem-notes-onset-v31"}) is None
    result = _run_node(
        f"""
const stale=t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"leaked-notes"}}}});
console.log(JSON.stringify({{stale}}));
"""
    )
    assert "leak into a resting vocal" in result["stale"]
