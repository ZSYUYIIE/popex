"""The MIDI file keeps time with the recording (Cycle 130)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.score_construction import score_to_midi_bytes
from app.short_bars import bar_times
from midi_reader import read_midi
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_rhythm_grids import _saved_document


def document(lines: list[float], tempo: float, meter: int = 4, short: dict[int, int] | None = None) -> dict:
    measures = [
        {"measureIndex": index, "startSeconds": start, "endSeconds": end, "notes": [], "chordSymbol": None,
         **({"beats": short[index]} if short and index in short else {})}
        for index, (start, end) in enumerate(zip(lines, lines[1:]))
    ]
    return {"schemaVersion": 1, "tempoBpm": tempo, "beatsPerMeasure": meter, "divisions": 480,
            "measureCount": len(measures), "measures": measures, "scoreParts": []}


def tempos(score: dict) -> list[tuple[int, int]]:
    return [(tick, int.from_bytes(data, "big")) for tick, kind, data in read_midi(score_to_midi_bytes(score)).tracks[0].meta
            if kind == 0x51]


def seconds_at(tick: int, changes: list[tuple[int, int]]) -> float:
    total = 0.0
    for index, (start, microseconds) in enumerate(changes):
        end = changes[index + 1][0] if index + 1 < len(changes) else tick
        total += max(0, min(tick, end) - start) * microseconds / 480e6
    return total


def test_bars_that_move_keep_their_place() -> None:
    lines = [0.0]
    for length in (2.0, 2.1, 2.4, 3.6, 2.2, 1.9, 1.6, 1.5, 2.0):
        lines.append(lines[-1] + length)
    changes = tempos(document(lines, 115.0))
    for bar, line in enumerate(lines):
        assert seconds_at(bar * 4 * 480, changes) == pytest.approx(line, abs=0.011)
    assert all(tick % (4 * 480) == 0 for tick, _tempo in changes)


def test_one_steady_tempo_stays_one_tempo() -> None:
    assert tempos(document([index * 2.0 for index in range(80)], 120.0)) == [(0, 500_000)]
    # Bar lines a few milliseconds off are not worth a change.
    assert len(tempos(document([index * 2.0 + 0.004 * (index % 2) for index in range(80)], 120.0))) == 1


def test_shorter_bars_and_a_cut_off_first_bar_count_with_their_beats() -> None:
    lines = [0.0, 0.7, 2.7, 3.7, 5.7]  # the recording opens inside bar 1; bar 3 has two beats
    score = document(lines, 120.0, short={2: 2})
    assert tempos(score) == [(0, 500_000)]
    starts, ends, beats = bar_times(score["measures"], 4)
    assert starts[0] == pytest.approx(-1.3) and beats == [4, 4, 2, 4] and ends[-1] == 5.7


def test_bars_without_times_keep_the_tempo_of_the_score() -> None:
    score = document([0.0, 2.0, 4.0], 90.0)
    del score["measures"][1]["endSeconds"]
    assert tempos(score) == [(0, 666_667)]


def test_the_app_says_where_the_recording_starts(tmp_path) -> None:
    settings, job_id, saved = _saved_document(tmp_path)
    starts, _ends, _beats = bar_times(saved["measures"], saved["timing"]["beatsPerMeasure"])
    with TestClient(create_app(settings)) as client:
        shown = client.get(f"/api/jobs/{job_id}/score/saved").json()
    assert shown["midiRecordingStartSeconds"] == pytest.approx(-starts[0], abs=0.006)


@pytest.mark.parametrize(("start", "text"), [
    (1.37, "start the recording 1.37 seconds after the MIDI file"),
    (-0.2, "start the MIDI file 0.20 seconds after the recording"),
    (0.0, "start both at the same moment"),
])
def test_the_page_says_how_to_line_them_up(start: float, text: str) -> None:
    summary = {**SUMMARY, "available": True}
    page = _run_node(f"""
t.setDetail("done", {json.dumps({**DETAIL, "midiRecordingStartSeconds": start})});
console.log(JSON.stringify({{html:t.renderDraftDownloads({{id:"done",score:{json.dumps(summary)}}})}}));
""")["html"]
    assert text in page
