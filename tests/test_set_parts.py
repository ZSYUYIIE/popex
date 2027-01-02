"""Time signatures that the musician sets for a part of the song (Cycle 447)."""

from __future__ import annotations

import json
import random
from itertools import groupby
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.beat_grid import _with_short_bars, beat_position
from app.main import _with_moved_parts, _with_part, _without_part, create_app
from app.score_api import PARTS_WARNING
from app.score_artifacts import validate_score_artifact
from app.score_sources import validate_short_bars_request
from app.sections import bars_in_parts
from app.tapped_beats import even_taps, tapped_eighths
from test_audio_chords_pipeline import write_analysis_audio
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings
from test_short_bars import _document, _draft, _drafted


def screen(*parts, beat: float = 0.5) -> dict:
    measures, start, meter = [], 0.0, max(length for length, _bars in parts)
    meter = int(meter + 0.5)
    for length, bars in parts:
        for _bar in range(bars):
            measures.append({"startSeconds": start, "endSeconds": start + length * beat, **({} if length == meter else {"beats": length})})
            start += length * beat
    return {"measures": measures, "timing": {"beatsPerMeasure": meter, "tempoBpm": 60 / beat}, "warnings": []}


NONE = {"bars": [], "barLine": None}


def test_bars_are_counted_from_the_start_of_each_part() -> None:
    bars = bars_in_parts([(2, 4), (10, 3.5), (18, 4)], 24)
    assert bars == [(-2, 4), (2, 4), (6, 4), (10, 3.5), (13.5, 3.5), (17, 1), (18, 4), (22, 4)]
    assert bars_in_parts([(0, 4), (8, 3)], 14, [(8, 2)]) == [(-4, 4), (0, 4), (4, 4), (8, 2), (10, 3), (13, 3)]


def test_a_change_holds_up_to_the_next_one() -> None:
    first = _with_part(NONE, screen((4, 20)), 8, 3.5)
    assert first == {**NONE, "inParts": True, "parts": [{"seconds": 0.0, "beats": 4}, {"seconds": 16.0, "beats": 3.5}]}
    assert validate_short_bars_request(first) == first
    drafted = screen((4, 8), (3.5, 14))
    second = _with_part(first, drafted, 16, 4)
    assert [part["beats"] for part in second["parts"]] == [4, 3.5, 4] and second["parts"][2]["seconds"] == 30.0
    # Earlier by two bars, the same time signature only starts sooner.
    sooner = _with_part(second, screen((4, 8), (3.5, 8), (4, 6)), 6, 3.5)
    assert [(part["seconds"], part["beats"]) for part in sooner["parts"]] == [(0.0, 4), (12.0, 3.5), (30.0, 4)]
    assert _with_part(second, screen((4, 8), (3.5, 8), (4, 6)), 10, 3.5) is None
    assert _without_part(second, 1) is None  # all of it is in 4/4 again
    assert _without_part(second, 2)["parts"] == first["parts"]


def test_parts_that_were_found_are_kept_and_shorter_bars_inside_are_forgotten() -> None:
    document = screen((4, 8), (2, 1), (4, 6), (3, 8))
    found = {**NONE, "bars": [{"seconds": 16.0, "beats": 2}]}
    kept = _with_part(found, document, 12, 5 - 2.5)
    assert [(part["seconds"], part["beats"]) for part in kept["parts"]] == [(0.0, 4), (23.0, 2.5), (29.0, 3)] and kept["bars"] == found["bars"]
    assert _with_part(found, document, 4, 3)["bars"] == []


def test_all_parts_move_with_the_bar_lines() -> None:
    saved = {**NONE, "inParts": True, "bars": [{"seconds": 4.0, "beats": 2}], "parts": [{"seconds": 0.0, "beats": 4}, {"seconds": 8.0, "beats": 3}]}
    moved = _with_moved_parts(saved, screen((4, 8), (3, 8)), 1)
    assert [part["seconds"] for part in moved["parts"]] == [0.5, 8.5] and moved["bars"][0]["seconds"] == 4.5


@pytest.mark.parametrize("parts", [
    [], [{"seconds": 0, "beats": 4}], [{"seconds": 4.0, "beats": 4}, {"seconds": 2.0, "beats": 3}],
    [{"seconds": 0, "beats": 4}, {"seconds": 2.0, "beats": 4}], [{"seconds": 0, "beats": 4}, {"seconds": 2.0, "beats": 8}], "44", [1, 2],
])
def test_parts_that_cannot_be_are_refused(parts) -> None:
    with pytest.raises(ValueError):
        validate_short_bars_request({**NONE, "inParts": True, "parts": parts})
    with pytest.raises(ValueError):
        validate_short_bars_request({**NONE, "parts": [{"seconds": 0, "beats": 4}, {"seconds": 2.0, "beats": 3}]})


def test_setting_a_part_redrafts_the_song(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_job(settings)
    write_analysis_audio(settings, job_id)
    with TestClient(create_app(settings)) as client:
        url = f"/api/jobs/{job_id}/score/parts"
        assert client.get(url).json() == {"parts": [], "meters": [], "settingsUrl": url}
        job = _drafted(client, job_id)
        assert job["score"]["partChoice"]["meters"][0] == "2/4" and "6/8" not in job["score"]["partChoice"]["meters"]
        count = len(_document(settings, job_id)[1]["measures"])
        assert client.post(url, json={"measureIndex": count, "meter": "3/4"}).status_code == 422
        assert client.post(url, json={"measureIndex": 1, "meter": "4/4"}).status_code == 422  # it is already
        assert client.post(url, json={"measureIndex": 1, "meter": "11/8"}).status_code == 422
        start = _document(settings, job_id)[1]["measures"][1]["startSeconds"]
        saved = client.post(url, json={"measureIndex": 1, "meter": "3/4"}).json()
        assert [part["meter"] for part in saved["parts"]] == ["4/4", "3/4"]

        job = _draft(client, job_id)
        document = _document(settings, job_id)[1]
        validate_score_artifact(document)
        assert [beats for beats, _same in groupby(bar.get("beats", 4) for bar in document["measures"])] == [4, 3]
        assert document["measures"][1]["startSeconds"] == pytest.approx(start, abs=0.05)
        assert [text for text in document["warnings"] if "signature" in text and "key" not in text] == [
            f"{PARTS_WARNING} 4/4 from bar 1, 3/4 from bar 2, as you set it."]
        assert job["score"]["partChoice"]["parts"] == saved["parts"]

        assert client.delete(f"{url}/0").status_code == 404 and client.delete(f"{url}/2").status_code == 404
        # A time signature for the whole song takes the parts away.
        client.put(f"/api/jobs/{job_id}/score/meter", json={"meter": "4/4"})
        assert client.get(url).json()["parts"] == []


def test_the_page_sets_lists_and_removes_a_part() -> None:
    url = "/api/jobs/done/score/parts"
    choice = {"parts": [{"seconds": 0, "meter": "4/4"}, {"seconds": 2.0, "meter": "7/8"}], "meters": ["3/4", "4/4", "7/8"], "settingsUrl": url}
    timed = {**DETAIL, "measures": [{**item, "startSeconds": 2.0 * index} for index, item in enumerate(DETAIL["measures"] * 2)]}
    result = _run_node(f"""
t.setDetail("done", {json.dumps(timed)});
const show=choice=>t.renderScore({{id:"done",score:{{...{json.dumps(SUMMARY)}, partChoice:choice}}}});
const set=show({json.dumps(choice)}), sent=[], fields={{".short-bar-number":{{value:"3",focus(){{}}}},".part-meter":{{value:"7/8"}}}},
  group={{querySelector:selector=>fields[selector]}},
  button=(action,index)=>({{dataset:{{action,index,jobId:"done",settingsUrl:"{url}"}},
    closest(selector){{return selector==="button[data-action]"?this:selector===".part-choice"?group:null}}}});
t.setFetch(async(url,options)=>{{if(options?.method&&options.method!=="GET")sent.push([options.method,url,options.body??null]);return {{ok:true,status:200,json:async()=>[]}}}});
const click=t.getListener("#jobs","click");
await click({{target:button("add-part")}});
await click({{target:button("remove-part","1")}});
await click({{target:button("remove-part","0")}});
fields[".short-bar-number"].value="";
await click({{target:button("add-part")}});
console.log(JSON.stringify({{set,none:show({json.dumps({**choice, "parts": []})}),off:show({json.dumps({**choice, "parts": [], "meters": []})}),sent}}));
""")
    assert "From bar 2 at 0:02: <strong>7/8</strong>" in result["set"] and result["set"].count('data-action="remove-part"') == 1
    assert "You set 1" in result["set"] and "remove-part" not in result["none"] and "part-choice" in result["none"]
    assert "part-choice" not in result["off"]
    assert result["sent"] == [["POST", url, '{"measureIndex":2,"meter":"7/8"}'], ["DELETE", f"{url}/1", None]]


def _tapped(length: float, bars: int, taps_of_a_bar: list[float], quarter: float = 0.44, spread: float = 0.02) -> tuple[list[float], list, list[float]]:
    """Taps through eight bars of 4/4, a part tapped in its own way and eight bars of 4/4, with the parts and where the bars start."""
    spread_of = random.Random(7)
    taps, lines, place = [], [], 0.0
    for beats, count, of_bar in ((4, 8, [0, 1, 2, 3]), (length, bars, taps_of_a_bar), (4, 8, [0, 1, 2, 3])):
        for _bar in range(count):
            lines.append(place)
            taps += [1 + (place + tap) * quarter + spread_of.uniform(-spread, spread) for tap in of_bar]
            place += beats
    return taps, [(1 + lines[bar] * quarter, beats) for bar, beats in ((0, 4), (8, length), (8 + bars, 4))], lines


@pytest.mark.parametrize(("length", "bars", "taps"), [
    (3.5, 9, [0, 1, 2]), (3.5, 8, [0, 1, 2, 3]), (3.5, 8, [0, 1.5, 2.5]), (2.5, 9, [0, 1]), (2.5, 8, [0, 0.5, 1, 1.5, 2]),
])
def test_uneven_taps_are_counted_in_eighths_inside_a_set_part(length: float, bars: int, taps: list[float]) -> None:
    tapped, parts, lines = _tapped(length, bars, taps)
    quarters = even_taps(tapped, parts)
    assert len(quarters) == int(64 + length * bars - 1) + 1
    # Every bar starts where the quarters say, on one of them or halfway.
    assert [round(2 * beat_position(quarters, 1 + line * 0.44)) / 2 for line in lines] == lines


def test_even_taps_stay_as_they_are() -> None:
    steady = [1 + 0.44 * beat + 0.01 * (-1) ** beat for beat in range(90)]
    assert even_taps(steady, [(1.0, 4), (1 + 32 * 0.44, 3.5), (1 + 60 * 0.44, 4)]) == steady
    # In a part in 3/4 every tap is a quarter, however long the player waited.
    waited = [*steady[:40], *(tap + 0.3 for tap in steady[40:])]
    assert even_taps(waited, [(1.0, 4), (1 + 32 * 0.44, 3), (1 + 62 * 0.44, 4)]) == waited


def test_bars_of_a_part_are_counted_on_its_own_beats() -> None:
    # An uneven hand must not look like a tracker that lost half a beat.
    hand = random.Random(3)
    beats = [0.44 * beat + hand.uniform(-0.05, 0.05) for beat in range(41)]
    marks = [(float(np.interp(2.5 * bar, range(41), beats)), 2.5) for bar in range(16)]
    times, short = _with_short_bars(beats, 4, marks, steady=True)
    assert list(short.values()) == [2.5] * 16
    assert [times[4 * bar] for bar in range(16)] == pytest.approx([seconds for seconds, _beats in marks], abs=0.001)


@pytest.mark.parametrize(("count", "of_bar"), [(7, [0, 2, 4]), (7, [0, 3, 5]), (7, [0, 2, 4, 6]), (5, [0, 2]), (5, [0, 3]), (5, [0, 2, 4])])
def test_a_song_in_eighths_is_tapped_in_groups(count: int, of_bar: list[int]) -> None:
    hand = random.Random(5)
    places = [bar * count + tap for bar in range(40) for tap in of_bar]
    # The player gets a tenth faster on the way.
    moment = lambda place: 0.5 + 0.24 * place * (1 - 0.1 * place / (2 * places[-1]))  # noqa: E731
    eighths = tapped_eighths([moment(place) + hand.uniform(-0.02, 0.02) for place in places], count, 0.3)
    assert eighths is not None and len(eighths) == places[-1] + 1
    assert [eighths[place] for place in places] == pytest.approx([moment(place) for place in places], abs=0.021)


def test_even_taps_are_quarters_or_eighths() -> None:
    hand = random.Random(6)
    taps = lambda gap: [0.5 + gap * number + hand.uniform(-0.02, 0.02) for number in range(120)]  # noqa: E731
    assert tapped_eighths(taps(0.44), 7, 0.3) is None
    quick = taps(0.22)
    assert tapped_eighths(quick, 7, 0.3) == quick
    lost = [0.5]
    for _tap in range(119):
        lost.append(lost[-1] + hand.uniform(0.3, 1.5))  # no bars in these
    assert tapped_eighths(lost, 7, 0.3) is None
