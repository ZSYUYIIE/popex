"""A chord symbol names a bass that is not its root (Cycle 177)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.score_artifacts import ScoreArtifactValidationError, _validate_chord_changes
from app.score_pipeline import score_outdated_reason
from app.slash_chords import name_basses
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import SUMMARY, _run_node
from test_harmony_api import create_job, make_settings

LOW = {"C": 36, "D": 38, "E": 40, "F": 41, "G": 43, "A": 45, "Bb": 46, "B": 47}


def bar(symbol: str | None, *bass: tuple[str, float, float], changes: list[tuple[float, str]] | None = None, first: float = 0.0,
        kind: str = "bass", beats: int | None = None) -> dict[str, Any]:
    measure: dict[str, Any] = {
        "chordSymbol": symbol,
        "chordChanges": [{"beat": beat, "symbol": name} for beat, name in changes or []],
        "notes": [
            {"sourceKind": kind, "midiNote": LOW[name], "quantizedBeat": first + start, "quantizedEndBeat": first + end}
            for name, start, end in bass
        ],
    }
    if beats is not None:
        measure["beats"] = beats
    return measure


def named(*args: Any, **options: Any) -> str:
    measure = bar(*args, **options)
    name_basses([measure], 4)
    return measure["chordSymbol"]


@pytest.mark.parametrize(
    ("symbol", "bass", "written"),
    [
        ("C", "E", "C/E"), ("C", "G", "C/G"), ("C", "Bb", "C/Bb"), ("C", "B", "C/B"), ("Am", "C", "Am/C"),
        ("Am", "G", "Am/G"), ("Am7", "G", "Am7/G"), ("Fmaj7", "E", "Fmaj7/E"), ("Bdim", "D", "Bdim/D"),
        ("C", "C", "C"), ("C", "D", "C"), ("C", "F", "C"), ("Am", "B", "Am"), ("C/G", "E", "C/G"), ("Csus4", "E", "Csus4/E"),
    ],
)
def test_the_third_the_fifth_and_a_seventh_are_named(symbol: str, bass: str, written: str) -> None:
    assert named(symbol, (bass, 0, 4)) == written


def test_the_bass_has_to_start_there_and_stay() -> None:
    assert named("C", ("C", 0, 1), ("G", 1, 2), ("C", 2, 3), ("G", 3, 4)) == "C"  # root and fifth in turn
    assert named("C", ("C", 0, 1), ("E", 1, 4)) == "C"  # it starts on the root and moves on
    assert named("C", ("E", 0, 1), ("F", 1, 2), ("G", 2, 3), ("C", 3, 4)) == "C"  # it walks
    assert named("C", ("E", 0, 1.5), ("E", 1.5, 3), ("F", 3, 4)) == "C/E"
    assert named("C", ("E", 0, 0.5)) == "C"  # one short note says little
    assert named("C") == "C"
    assert named("C", ("E", 0, 4), kind="mix_bass") == "C/E"
    assert named("C", ("E", 0, 4), kind="other") == "C"  # only the bass line counts


def test_each_chord_of_a_bar_has_its_own_bass() -> None:
    measure = bar(None, ("C", 0, 2), ("B", 2, 4), changes=[(0.0, "C"), (2.0, "G")])
    assert name_basses([measure], 4) == 1
    assert measure["chordChanges"] == [{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "G/B"}]
    assert measure["chordSymbol"] is None


def test_a_bass_held_over_the_bar_line_counts_in_both_bars() -> None:
    measures = [bar("C", ("E", 0, 8)), bar("Am"), bar("C"), bar(None, ("E", 0, 4), first=12)]
    assert name_basses(measures, 4) == 2
    assert [measure["chordSymbol"] for measure in measures] == ["C/E", "Am/E", "C", None]


def test_a_shorter_bar_takes_the_room_of_a_whole_one() -> None:
    measures = [bar("C", ("C", 0, 4)), bar("F", ("A", 0, 2), first=4, beats=2), bar("C", ("G", 0, 4), first=8)]
    assert name_basses(measures, 4) == 2
    assert [measure["chordSymbol"] for measure in measures] == ["C", "F/A", "C/G"]


def test_a_saved_bar_keeps_its_basses_and_still_shows_what_was_heard() -> None:
    heard = [
        {"segmentId": f"c{index:06d}", "startBeat": start, "endBeat": end, "symbol": symbol, "confidence": 0.9, "unresolved": False}
        for index, (symbol, start, end) in enumerate((("C", 0.0, 2.0), ("G", 2.0, 4.0)), start=1)
    ]

    def check(*symbols: str, schema: int = 25) -> None:
        changes = [{"beat": 2.0 * index, "symbol": symbol} for index, symbol in enumerate(symbols)]
        for on_beats in (True, False):
            _validate_chord_changes(
                {"chordChanges": changes}, heard, 4, "bar", on_beats=on_beats, with_bass=schema >= 25
            )

    check("C", "G/B")
    check("C/E", "G")
    check("C", "G", schema=24)
    with pytest.raises(ScoreArtifactValidationError):
        check("C", "G/B", schema=24)
    with pytest.raises(ScoreArtifactValidationError):
        check("C", "D/B")  # nobody heard a D


def test_drafting_names_the_bass_in_the_saved_score(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Whatever the step names has to be a score that can be saved, exported and read again.
    seen = []

    def e_in_the_bass(measures: list[dict[str, Any]], meter: int) -> int:
        written = [measure["notes"] for measure in measures]
        for index, measure in enumerate(measures):
            measure["notes"] = bar(None, ("E", 0, meter), first=index * meter)["notes"]
            measure["harmony"] = [
                {"segmentId": f"c{part}", "startBeat": 2.0 * part, "endBeat": 2.0 * part + 2, "symbol": symbol,
                 "confidence": 0.9, "unresolved": False, "others": []}
                for part, symbol in enumerate(("C", "Am"))
            ]
            measure.update(chordSymbol=None, chordChanges=[{"beat": 0.0, "symbol": "C"}, {"beat": 2.0, "symbol": "Am"}])
        seen.append(name_basses(measures, meter))
        for measure, notes in zip(measures, written):
            measure["notes"] = notes
        return seen[-1]

    monkeypatch.setattr("app.score_pipeline.name_basses", e_in_the_bass)
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
        base = f"/api/jobs/{job_id}/score/saved"
        saved = client.get(f"{base}?includeMeasures=true").json()
        sheet = client.get(f"{base}/download?format=musicxml").text
    assert seen and seen[0] > 0
    assert [change["symbol"] for change in saved["measures"][0]["chordChanges"]] == ["C/E", "Am/E"]
    assert "<bass-step>E</bass-step>" in sheet


def test_older_scores_are_flagged() -> None:
    record = {
        "score_version": "score-pipeline-" + "v48", "score_note_count": 40, "score_chord_symbol_count": 12, "percussion_event_count": 0,
        "transcription_version": "stem-notes-onset-v31",
    }
    assert score_outdated_reason(record) == "slash-chords"
    assert score_outdated_reason({**record, "score_chord_symbol_count": 0}) != "slash-chords"
    assert score_outdated_reason({**record, "score_version": "score-pipeline-v58"}) is None
    page = _run_node(f"""
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)}, stale:true, staleReason:"slash-chords"}}}})}}));
""")["html"]
    assert "as in C/E" in page
