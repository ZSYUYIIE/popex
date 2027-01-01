"""Chords of a root and a fifth alone, as in rock and metal."""

from __future__ import annotations

from pathlib import Path
import sys

from app.audio_chords import load_audio_chords_artifact
from app.chord_sevenths import HeardNote, Triad
from app.power_chords import power_chords
from app.score_construction import parse_chord_symbol
from app.slash_chords import _with_bass

from test_audio_chords_pipeline import HARMONY_CREATED_AT, publish, write_analysis_audio
from test_harmony_api import create_job, make_settings, raw_payload

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_styles  # noqa: E402

BAR = 2.0
EDGES = [(beat * BAR / 4, (beat + 1) * BAR / 4) for beat in range(48)]


def song(bars: list[tuple[int, tuple[int, ...]]], source: str = "mix_chords", echo: bool = False) -> list[HeardNote]:
    """One chord a bar: its root, and which steps above it are played."""
    return [
        HeardNote(bar * BAR, (bar + 1) * BAR - 0.05, 40 + root + step, 0.8, source, echo, False)
        for bar, (root, steps) in enumerate(bars) for step in steps
    ]


def triads(bars: list[tuple[int, tuple[int, ...]]]) -> list[Triad]:
    return [Triad(4 * bar, 4 * bar + 4, (40 + root) % 12, False) for bar, (root, _steps) in enumerate(bars)]


POWER, MAJOR = (0, 7, 12), (0, 4, 7)
RIFF = [(0, POWER), (3, POWER), (5, POWER), (0, POWER)] * 3


def test_chords_without_a_third_are_found() -> None:
    assert power_chords(triads(RIFF), song(RIFF), EDGES) == {4 * bar for bar in range(12)}
    # A full chord on another root stays one.
    mixed = [(0, POWER), (3, POWER), (5, MAJOR), (0, POWER)] * 3
    assert power_chords(triads(mixed), song(mixed), EDGES) == {4 * bar for bar in range(12) if bar % 4 != 2}


def test_a_third_anywhere_keeps_the_triad() -> None:
    # Strummed once as a full chord, or sung by the tune.
    assert power_chords(triads(RIFF), [*song(RIFF), *song([(0, (4,)), (3, (4,)), (5, (4,))] * 3)], EDGES) == set()
    assert power_chords(triads(RIFF), [*song(RIFF), *song([(0, (15,)), (3, (16,)), (5, (16,))] * 3, source="vocals")], EDGES) == set()
    # An overtone is not a third that is played.
    assert power_chords(triads(RIFF), [*song(RIFF), *song([(0, (28,)), (3, (28,)), (5, (28,))] * 3, echo=True)], EDGES)


def test_one_bare_chord_is_not_a_style() -> None:
    bare = [(0, POWER), (3, MAJOR), (5, MAJOR), (0, POWER)] * 3
    assert power_chords(triads(bare), song(bare), EDGES) == set()
    short = RIFF[:4]  # too few chords to tell
    assert power_chords(triads(short), song(short), EDGES) == set()
    roots = [(root, (0, 12)) for root, _steps in RIFF]  # no fifth either
    assert power_chords(triads(roots), song(roots), EDGES) == set()
    assert power_chords([], [], EDGES) == set()


def test_full_chords_in_the_chorus_stay_full() -> None:
    # G is a power chord in the verse. In the chorus its third is not heard, but the chords around it are full.
    verse, chorus = [(0, POWER), (3, POWER)] * 4, [(5, MAJOR), (3, POWER), (9, MAJOR), (5, MAJOR)]
    bars = verse + chorus
    assert power_chords(triads(bars), song(bars), EDGES) == {4 * bar for bar in range(8)}


def test_the_heard_chords_name_them(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    bars = ["C", "G"] * 4
    write_analysis_audio(settings, job_id, bars)
    roots = {"C": 48, "G": 43}
    events = [
        {"startSeconds": bar * BAR + half, "endSeconds": bar * BAR + half + 0.95, "midiNote": roots[name] + step, "confidence": 0.9,
         "sourceKind": "mix_chords", "warnings": []}
        for bar, name in enumerate(bars) for half in (0.0, 1.0) for step in POWER
    ]
    assert publish(settings, job_id, raw_transcription={**raw_payload(), "pitchedNoteEvents": events})
    segments = load_audio_chords_artifact(settings, job_id, HARMONY_CREATED_AT)["segments"]
    named = [segment for segment in segments if segment["symbol"]]
    assert {segment["symbol"] for segment in named} == {"C5", "G5"}
    # The musician is offered the triads on the same root.
    assert all({segment["symbol"][0], segment["symbol"][0] + "m"} & {other["symbol"] for other in segment["others"]} for segment in named)


def test_the_bass_and_the_file() -> None:
    fifth, third = [(0.0, 4.0, 43)], [(0.0, 4.0, 40)]
    assert _with_bass("C5", fifth, 0.0, 4.0) == "C5/G" and _with_bass("C5", third, 0.0, 4.0) == "C5"
    assert parse_chord_symbol("C5/G")["kind"] == "power"


def test_the_made_up_pieces_are_the_same_every_time() -> None:
    for style in measure_styles.STYLES:
        piece = measure_styles.composed(style, 1, 20)
        assert piece == measure_styles.composed(style, 1, 20)
        assert len(piece["downbeats"]) == len(piece["beats"]) // 4 + 1 and piece["melody"] and piece["bass"]
        assert all(0 <= start < end <= piece["end"] + 0.2 for start, end, _pitch, _velocity in piece["melody"] + piece["bass"])
    metal = measure_styles.composed("metal", 0, 20)
    score = {"timing": {"beatsPerMeasure": 4}, "measures": [
        {"startSeconds": start, "endSeconds": end, "chordSymbol": name.replace(":", "")} for start, end, name in metal["chords"]
    ]}
    assert measure_styles.right_symbols(score, metal) == {"roots": 100, "symbols": 100}
    for measure in score["measures"]:
        measure["chordSymbol"] = measure["chordSymbol"][:-1]
    assert measure_styles.right_symbols(score, metal)["symbols"] == 0
