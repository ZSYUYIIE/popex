"""A musician taps every beat, and the bars follow the taps (Cycle 129, issue 311)."""

from __future__ import annotations

import copy
import json
import statistics
import subprocess
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.audio_chords import audio_chords_file_name
from app.beat_grid import BeatGrid, build_beat_grid, pair_compound_bars
from app.main import create_app
from app.score_api import (
    chord_grid_is_current,
    chord_grid_version,
    score_beat_grid,
    score_compound,
    score_meter,
    score_timing,
)
from app.score_artifacts import ScoreArtifactValidationError, load_score_artifact, validate_score_artifact
from app.score_sources import (
    current_score_fingerprint,
    encode_tapped_beats_request,
    score_source_fingerprint,
    stored_tapped_beats_request,
    tapped_beats_identity,
    validate_tapped_beats_request,
)
from app.tapped_beats import place_taps, quarters_from_dotted, with_missed_taps, without_double_taps
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import APP_JS, DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings

TAPS = [round(0.5 + index * 0.5, 3) for index in range(24)]


def free_beats(count: int = 48) -> list[float]:
    """The beats of a player who swings between 50 and 100 per minute and waits once for four beats."""
    beats = [1.0]
    for index in range(count - 1):
        beats.append(beats[-1] + 0.9 + 0.3 * np.sin(index / 3) + (2.7 if index == 21 else 0.0))
    return [float(beat) for beat in beats]


def notes(beats: list[float], beats_per_bar: int = 3) -> list[dict]:
    """A bass note on beat 1, a chord on the others and eighths between them."""
    events = []
    for index, (start, end) in enumerate(zip(beats, [*beats[1:], beats[-1] + 1.0])):
        first = index % beats_per_bar == 0
        for midi in (43, 67) if first else (59, 62, 67):
            events.append((start, end, midi, 0.8))
        events.append(((start + end) / 2, end, 74, 0.5))
    return [
        {"startSeconds": start, "endSeconds": end, "midiNote": midi, "confidence": confidence, "sourceKind": "mix"}
        for start, end, midi, confidence in events
    ]


def raw(beats: list[float], beats_per_bar: int = 3) -> dict:
    return {"pitchedNoteEvents": notes(beats, beats_per_bar), "percussionEvents": []}


def tapped(beats: list[float], late: float = 0.03, spread: float = 0.03) -> list[float]:
    jitter = np.random.default_rng(5).normal(late, spread, len(beats))
    return [round(float(beat + off), 3) for beat, off in zip(beats, jitter)]


def record(taps: list[float], **choices) -> dict:
    return {"score_tapped_beats_request": encode_tapped_beats_request(taps), **choices}


def test_taps_are_moments_one_after_the_other() -> None:
    assert validate_tapped_beats_request(None) is None and encode_tapped_beats_request(None) is None
    assert validate_tapped_beats_request(TAPS) == TAPS
    assert stored_tapped_beats_request({"score_tapped_beats_request": encode_tapped_beats_request(TAPS)}) == TAPS
    for bad in (TAPS[:7], TAPS[::-1], [*TAPS, TAPS[-1]], [-1.0, *TAPS], [*TAPS, float("nan")], [*TAPS, None], "taps", 4,
                [index * 0.1 for index in range(20)], [index * 4.0 for index in range(20)], [float(i) for i in range(6001)]):
        with pytest.raises(ValueError):
            validate_tapped_beats_request(bad)
    for unreadable in (None, 7, "", "[1", "[1,2]", '{"a":1}'):
        assert stored_tapped_beats_request({"score_tapped_beats_request": unreadable}) is None


@pytest.mark.parametrize("late", [0.0, 0.04, 0.12])
def test_taps_land_on_the_notes_they_were_meant_for(late: float) -> None:
    beats = free_beats()
    attacks = [(note["startSeconds"], note["confidence"]) for note in notes(beats)]
    placed = place_taps(tapped(beats, late), attacks)
    assert len(placed) == len(beats)
    assert max(abs(a - b) for a, b in zip(placed, beats)) < 0.02
    assert all(b > a for a, b in zip(placed, placed[1:]))


def test_taps_far_from_any_note_stay_where_they_were() -> None:
    placed = place_taps(TAPS, [(500.0, 1.0)])
    assert statistics.median(b - a for a, b in zip(placed, placed[1:])) == pytest.approx(0.5, abs=0.001)
    assert place_taps(TAPS, []) == TAPS


@pytest.mark.parametrize("meter", [3, 4])
@pytest.mark.parametrize("late", [0.0, 0.1, 0.2])
def test_the_bars_tell_how_late_the_taps_are(late: float, meter: int) -> None:
    # As much is struck between the beats as on them, and only the first beat of a bar has a chord.
    beats = [1 + 0.5 * beat for beat in range(meter * 20)]
    attacks = [(beat + half, 1.0) for beat in beats for half in (0.0, 0.25)] + [(beat, 2.0) for beat in beats[::meter]]
    placed = place_taps(tapped(beats, late, 0.02), sorted(attacks))
    assert placed == pytest.approx(beats, abs=0.01)


@pytest.mark.parametrize("late", (-0.05, 0.0, 0.1, 0.18))
def test_hi_hats_between_the_beats_do_not_hide_how_late_the_taps_are(late: float) -> None:
    beats = [1.0 + index * 0.5 for index in range(64)]
    hit = lambda seconds, *drums: {"timeSeconds": seconds, "hits": [{"kind": drum, "confidence": 0.9} for drum in drums]}  # noqa: E731
    drums = [event for index, beat in enumerate(beats) for event in (hit(beat, ("kick", "snare")[index % 2]), hit(beat + 0.25, "hi_hat"))]
    song = {"warnings": [], "pitchedNoteEvents": [], "percussionEvents": drums}
    timing = score_timing("job", None, record([beat + late for beat in beats]), {"beatsSeconds": [0.0, 1.0], "tempoBpm": 60.0}, song)
    assert timing["beatsSeconds"] == pytest.approx(beats, abs=0.02)


def test_a_tap_that_bounced_counts_once() -> None:
    bounced = sorted([*TAPS, TAPS[5] + 0.06, TAPS[11] + 0.09])
    assert without_double_taps(bounced) == TAPS


def test_a_held_note_is_one_beat_and_a_pause_in_tapping_is_not() -> None:
    held = [beat + (1.4 if index >= 10 else 0.0) for index, beat in enumerate(TAPS)]
    assert len(place_taps(held, [])) == len(TAPS)
    stopped = TAPS[:10] + TAPS[16:]  # seven beats long: nobody tapped
    assert place_taps(stopped, []) == pytest.approx(TAPS)


@pytest.mark.parametrize("missing", ((11,), (11, 12)))
def test_a_forgotten_tap_is_filled_in_where_the_music_goes_on(missing: tuple[int, ...]) -> None:
    hand = [beat + 0.03 + (-1) ** index * 0.02 for index, beat in enumerate(TAPS) if index not in missing]
    playing = [(beat, 1.0) for beat in TAPS]
    filled, missed = with_missed_taps(hand, playing)
    assert len(filled) == len(TAPS) and missed == pytest.approx([TAPS[index] for index in missing], abs=0.06)
    assert place_taps(hand, playing) == pytest.approx(TAPS, abs=0.02)
    waiting = [note for index, note in enumerate(playing) if index not in missing]  # nothing is struck there
    assert with_missed_taps(hand, waiting) == (hand, [])


def test_a_gap_that_fits_no_beats_or_lies_among_uneven_taps_stays() -> None:
    playing = [(beat, 1.0) for beat in np.arange(0, 20, 0.25)]
    longer = [beat + (0.25 if index >= 10 else 0.0) for index, beat in enumerate(TAPS)]
    assert with_missed_taps(longer, playing)[1] == []
    uneven = [beat + 0.17 * (index % 2) for index, beat in enumerate(TAPS) if index != 11]
    assert with_missed_taps(uneven, playing)[1] == []


def test_the_draft_says_where_a_tap_was_missing() -> None:
    beats = [0.5 + index * 0.5 for index in range(48)]
    transcription = raw(beats)
    timing = score_timing("job", None, record(tapped(beats[:20] + beats[21:])), {"beatsSeconds": [0.0, 1.0], "tempoBpm": 60.0}, transcription)
    assert timing["missedTaps"] == pytest.approx([beats[20]], abs=0.08) and len(timing["beatsSeconds"]) == len(beats)


def test_the_bars_follow_every_tap() -> None:
    beats = free_beats()
    transcription = raw(beats)
    timing = score_timing("job", None, record(tapped(beats)), {"beatsSeconds": [0.0, 1.0], "tempoBpm": 60.0}, transcription)
    assert timing["tappedBeats"] == len(beats) and timing["tempoSource"] == "musician"
    meter, source, _chance = score_meter({"timing": timing}, transcription)
    assert (meter, source) == (3, "notes")  # the time signature is still found
    grid = score_beat_grid({"timing": timing}, transcription, beats_per_measure=3)
    bars = grid.times[::3]
    for beat in beats[::3]:
        assert min(abs(bar - beat) for bar in bars) < 0.02
    assert grid.bar_phase_source == "musician" and grid.mode == "following"


def test_a_moved_bar_line_and_shorter_bars_count_on_the_taps() -> None:
    beats = free_beats()
    choices = {
        "score_bar_line_request": beats[1],
        "score_short_bars_request": json.dumps({"bars": [{"seconds": beats[7], "beats": 2}], "barLine": beats[1]}),
    }
    timing = score_timing("job", None, record(beats, **choices), {}, raw(beats))
    grid = score_beat_grid({"timing": timing}, raw(beats), beats_per_measure=3)
    starts = [grid.times[index] for index in range(0, 7, 3)]
    assert min(abs(start - beats[1]) for start in starts) < 0.02
    assert list(grid.short.values()) == [2]


@pytest.mark.parametrize(("request_", "meter"), [("6/8", 3), ("12/8", 6)])
def test_in_six_eight_the_taps_are_dotted_quarters(request_: str, meter: int) -> None:
    dotted = free_beats(40)
    transcription = raw(dotted, 2)
    timing = score_timing("job", None, record(dotted, score_meter_request=request_), {}, transcription)
    assert timing["beatsSeconds"][::3] == pytest.approx(dotted[::2], abs=0.02)
    compound = score_compound({"timing": timing}, transcription, beats_per_measure=meter, meter_source="musician", request=request_)
    assert compound == "quarter"
    grid = score_beat_grid({"timing": timing}, transcription, beats_per_measure=meter, compound=compound)
    bars = grid.times[::meter]
    for beat in dotted[::4]:  # bar lines of both meters
        assert min(abs(bar - beat) for bar in bars) < 0.02
    if meter == 6:
        assert min(abs(bar - dotted[2]) for bar in bars) > 0.3


def test_dotted_quarters_are_divided_evenly() -> None:
    assert quarters_from_dotted([0.0, 1.5, 3.0]) == [0.0, 1.0, 2.0, 3.0]
    assert quarters_from_dotted([0.0, 1.5]) == [0.0, 1.0]


def test_a_given_bar_line_settles_twelve_eight() -> None:
    grid = BeatGrid([index * 0.5 for index in range(25)], meter=3, mode="steady", tempo_bpm=120.0,
                    bar_phase_source="none", bar_phase_confidence=None, onset_shift_seconds=0.0, tracked_beats=25)
    paired, source = pair_compound_bars(grid, [0.0, 3.0, 6.0], bar_line_seconds=1.5)
    assert source == "musician" and any(abs(time - 1.5) < 1e-9 for time in paired.times[::6])


def test_exact_beats_are_neither_filled_nor_smoothed() -> None:
    beats = free_beats()
    exact = build_beat_grid(beats, meter=3, end_seconds=beats[-1], bar_line_seconds=beats[0], exact=True)
    assert all(any(abs(time - beat) < 1e-9 for time in exact.times) for beat in beats)
    tracked = build_beat_grid(beats, meter=3, end_seconds=beats[-1], bar_line_seconds=beats[0])
    assert len(tracked.times) > len(exact.times)  # the long wait would be taken for lost beats


def test_jitter_leaves_a_smooth_tempo_and_real_waits_stay() -> None:
    true = [index * 0.6 for index in range(1, 60)]
    uneven = [beat + jitter for beat, jitter in zip(true, np.random.default_rng(2).normal(0, 0.006, 59))]
    grid = build_beat_grid(uneven, meter=4, end_seconds=36.0, bar_line_seconds=uneven[0], exact=True)
    first = min(range(len(grid.times)), key=lambda index: abs(grid.times[index] - true[0]))
    error = [abs(a - b) for a, b in zip(grid.times[first:], true)]
    assert statistics.mean(error) < 0.6 * statistics.mean(abs(a - b) for a, b in zip(uneven, true))
    waited = [beat + (0.4 if index > 30 else 0.0) for index, beat in enumerate(true)]
    grid = build_beat_grid(waited, meter=4, end_seconds=36.0, bar_line_seconds=waited[0], exact=True)
    assert any(abs(time - waited[31]) < 1e-9 for time in grid.times)


def test_the_chord_grid_version_carries_the_taps() -> None:
    version = chord_grid_version(None, None, None, None, TAPS)
    assert version == f"beat-grid-v91+p{tapped_beats_identity(TAPS)['digest']}"
    assert chord_grid_is_current(version, None, taps=TAPS)
    assert not chord_grid_is_current(version, None) and not chord_grid_is_current(version, None, taps=TAPS[1:])


def _draft(client, job_id):
    assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    return client.get(f"/api/jobs/{job_id}").json()


def test_tapping_redrafts_bars_and_chords(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/tapped-beats"
        job = _draft(client, job_id)
        assert job["score"]["tempoChoice"]["tappedBeats"] == 0 and job["score"]["tempoChoice"]["tappedBeatsUrl"] == url
        before = current_score_fingerprint(db.get_job(settings.database_path, job_id))
        assert client.put(url, json={"beats": TAPS}).json()["tappedBeats"] == len(TAPS)
        assert current_score_fingerprint(db.get_job(settings.database_path, job_id)) != before
        job = client.get(f"/api/jobs/{job_id}").json()
        assert job["score"]["stale"] is True and "score_tapped_beats_request" not in json.dumps(job)

        job = _draft(client, job_id)
        assert {step["key"]: step["outcome"] for step in job["draft"]["progress"]["steps"]}["harmonize"] == "ran"
        saved = db.get_job(settings.database_path, job_id)
        document = load_score_artifact(job_id, settings, artifact_file_name=saved["score_artifact_file_name"])
        assert document["sources"]["tappedBeats"] == tapped_beats_identity(TAPS)
        assert f"The bars and chords follow the {len(TAPS)} beats you tapped." in document["warnings"]
        assert not any("set the bar line" in warning or "how sure the tempo" in warning for warning in document["warnings"])
        heard = json.loads(
            (settings.exports_dir / job_id / audio_chords_file_name(saved["harmonized_at"])).read_text(encoding="utf-8")
        )
        assert heard["gridVersion"].endswith("+p" + tapped_beats_identity(TAPS)["digest"])
        assert client.get(f"/api/jobs/{job_id}").json()["score"]["stale"] is False

        assert client.put(url, json={"beats": None}).json()["tappedBeats"] == 0


def test_the_last_word_about_the_beat_counts(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    path, encoded = settings.database_path, encode_tapped_beats_request(TAPS)
    db.set_score_tempo_request(path, job_id, 90)
    db.set_score_bar_line_request(path, job_id, 2.5)
    db.update_job(path, job_id, score_time_signature="6/8")
    assert db.set_score_tapped_beats_request(path, job_id, encoded) == "saved"
    saved = db.get_job(path, job_id)
    assert saved["score_tempo_request"] is None and saved["score_bar_line_request"] is None
    assert saved["score_meter_request"] == "6/8"  # the taps were counted in this time signature
    db.set_score_tempo_request(path, job_id, 90)
    assert db.get_job(path, job_id)["score_tapped_beats_request"] is None


def test_bad_taps_and_busy_scores_are_refused(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/tapped-beats"
        for bad in ({"beats": TAPS[:3]}, {"beats": TAPS[::-1]}, {"beats": "x"}, {}, {"beats": TAPS, "extra": 1}, {"beats": ["1"] * 9}):
            assert client.put(url, json=bad).status_code == 422
        assert client.put(f"/api/jobs/{'0' * 32}/score/tapped-beats", json={"beats": TAPS}).status_code == 404
        db.update_job(settings.database_path, job_id, score_status="processing")
        assert client.put(url, json={"beats": TAPS}).status_code == 409


def test_saved_scores_check_the_taps_they_record(tmp_path: Path) -> None:
    from test_rhythm_grids import _saved_document

    _settings, _job_id, document = _saved_document(tmp_path)
    chosen = copy.deepcopy(document)
    good = tapped_beats_identity(TAPS)
    chosen["sources"]["tappedBeats"] = good
    chosen["sourceFingerprint"] = score_source_fingerprint(chosen["sources"])
    validate_score_artifact(chosen)
    for bad in (None, {**good, "beats": 3}, {**good, "digest": "x"}, {"beats": 9}):
        chosen["sources"]["tappedBeats"] = bad
        chosen["sourceFingerprint"] = score_source_fingerprint(chosen["sources"])
        with pytest.raises(ScoreArtifactValidationError, match="tappedBeats"):
            validate_score_artifact(chosen)


def test_the_page_offers_tapping_and_says_what_the_bars_follow() -> None:
    choice = {"tempo": None, "tappedBeats": 0, "minimumTappedBeats": 8, "tappedBeatsUrl": "/api/jobs/done/score/tapped-beats",
              "minimum": 30, "maximum": 300, "settingsUrl": "/api/jobs/done/score/tempo"}
    result = _run_node(f"""
t.setDetail("done", {json.dumps(DETAIL)});
const show=choice=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)},tempoChoice:choice}}}});
console.log(JSON.stringify({{none:show({json.dumps(choice)}),some:show({json.dumps({**choice, "tappedBeats": 240})})}}));
""")
    assert ">Tap every beat</button>" in result["none"] and "detect-beats" not in result["none"]
    assert "The bars follow the 240 beats you tapped." in result["some"] and "Follow the recording again" in result["some"]


def test_going_back_taps_the_beats_from_there_again() -> None:
    script = """
const source=require("fs").readFileSync(%s,"utf8");
for(const name of ["usualBeat","withBeatTap"]){const start=source.indexOf(`function ${name}(`);(0,eval)(source.slice(start,source.indexOf("\\n",start)))}
let taps=[];for(let index=0;index<10;index++)taps=withBeatTap(taps,1+index);
const bounced=withBeatTap(taps,10.1),back=withBeatTap(taps,6.1),next=withBeatTap(back,7.05),between=withBeatTap(taps,5.9);
console.log(JSON.stringify({taps,bounced,back,next,between}));
""" % json.dumps(str(APP_JS))
    result = json.loads(subprocess.run(["node", "-"], input=script, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert result["taps"] == list(range(1, 11)) and result["bounced"] == result["taps"]
    assert result["back"] == [1, 2, 3, 4, 5, 6.1]  # the old beat 6 is replaced, those before stay
    assert result["next"] == [1, 2, 3, 4, 5, 6.1, 7.05]
    assert result["between"] == [1, 2, 3, 4, 5, 5.9]
