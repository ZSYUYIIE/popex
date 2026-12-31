"""The drums of a bar are copied to other bars (Cycle 362)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.score_corrections import CorrectionError, anchor_operations, apply_corrections, correction_step, validate_operation
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_roll_corrections import SONG, _roll
from test_score_corrections import add, build, client_for, saved
from test_score_tablature import create_stem_job

GROOVE = [{"beat": 0.0, "broadVoice": "low_drum"}, {"beat": 2.5, "broadVoice": "mid_drum"}]


def bar_drums(bar: int, hits=None) -> dict:
    return {"op": "set_bar_drums", "target": {"measureIndex": bar}, "hits": GROOVE if hits is None else hits}


def drums_of(document: dict, bar: int) -> list[tuple[float, str]]:
    meter = document["timing"]["beatsPerMeasure"]
    return [(hit["quantizedBeat"] - bar * meter, hit["broadVoice"]) for hit in document["measures"][bar]["percussionHits"]]


def test_the_drums_of_a_bar_are_checked() -> None:
    assert validate_operation(bar_drums(3, GROOVE[::-1]))["hits"] == GROOVE
    for hits in ([], GROOVE * 2, [{"beat": 0.1, "broadVoice": "low_drum"}], [{"beat": 0, "broadVoice": "cowbell"}],
                 [{"beat": 0, "broadVoice": ["low_drum"]}], [{"beat": 0}], "drums"):
        with pytest.raises(CorrectionError):
            validate_operation(bar_drums(0, hits))
    kick = {"op": "add_hit", "measureIndex": 0, "beat": 0, "broadVoice": "low_drum"}
    for step in ([bar_drums(1), bar_drums(1)], [bar_drums(1), kick], [bar_drums(bar) for bar in range(501)]):
        with pytest.raises(CorrectionError):
            correction_step(step)


def test_hits_that_are_right_stay_and_the_others_make_room() -> None:
    draft = _draft(27)
    bar = next(m["measureIndex"] for m in draft["measures"] if len({(h["quantizedBeat"], h["broadVoice"]) for h in m["percussionHits"]}) > 1)
    before = draft["measures"][bar]["percussionHits"]
    meter, kept = draft["timing"]["beatsPerMeasure"], before[0]
    groove = [{"beat": kept["quantizedBeat"] - bar * meter, "broadVoice": kept["broadVoice"]}, {"beat": 1.75, "broadVoice": "tom_like"}]
    corrected, report = apply_corrections(draft, correction_step([bar_drums(bar, groove)]))
    after = corrected["measures"][bar]["percussionHits"]
    assert {(item["beat"], item["broadVoice"]) for item in groove} == set(drums_of(corrected, bar))
    # What PopEx heard about the hit that stays is still there.
    assert next(hit for hit in after if hit["eventId"] == kept["eventId"])["confidence"] == kept["confidence"]
    assert [hit["rawKind"] for hit in after if hit["broadVoice"] == "tom_like"] == ["added"]
    assert len(report["addedHits"]) == 1 and len(report["deletedHits"]) == len(before) - (len(after) - 1)
    others = [index for index in range(len(draft["measures"])) if index != bar]
    assert all(drums_of(corrected, index) == drums_of(draft, index) for index in others)


def test_a_shorter_bar_takes_what_fits() -> None:
    draft = _draft(27)
    draft["measures"][1]["beats"] = 2
    corrected, _report = apply_corrections(draft, correction_step([bar_drums(1), bar_drums(2)]))
    assert drums_of(corrected, 1) == [(0.0, "low_drum")] and len(drums_of(corrected, 2)) == 2


def test_the_copy_stays_with_its_moment_when_the_bars_are_counted_anew() -> None:
    draft = _draft(27)
    step = anchor_operations(draft, correction_step([bar_drums(2)]))
    later = json.loads(json.dumps(draft))
    for measure in later["measures"]:  # the same place in the song is one bar earlier now
        length = measure["endSeconds"] - measure["startSeconds"]
        measure["startSeconds"] += length
        measure["endSeconds"] += length
    corrected, report = apply_corrections(later, step)
    assert not report["notApplicable"] and drums_of(corrected, 1) == [(0.0, "low_drum"), (2.5, "mid_drum")]


def test_one_undo_takes_the_whole_copy_back(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        base = f"/api/jobs/{job_id}/score/corrections"
        bars = len(saved(client, job_id)["measures"])
        assert bars > 1
        for hit in GROOVE:
            revision = client.get(base).json()["revision"]
            assert add(client, job_id, revision, {"op": "add_hit", "measureIndex": 0, **hit}).status_code == 200
        step = {"expectedRevision": 2, "operations": [bar_drums(bar) for bar in range(1, bars)]}
        done = client.post(f"{base}/together", json=step)
        assert done.status_code == 200, done.text
        score = saved(client, job_id)
        assert all(drums_of(score, bar) == [(0.0, "low_drum"), (2.5, "mid_drum")] for bar in range(bars))
        sheet = client.get(f"/api/jobs/{job_id}/score/saved/download?format=musicxml").text
        assert sheet.count("<unpitched>") == 2 * bars
        # A copied hit is corrected like any other.
        copied = score["measures"][1]["percussionHits"][1]
        target = {"eventId": copied["eventId"], "hitIndex": copied["hitIndex"]}
        assert add(client, job_id, 3, {"op": "set_drum_voice", "target": target, "broadVoice": "tom_like"}).status_code == 200
        for revision in (4, 5):
            assert client.post(f"{base}/undo", json={"expectedRevision": revision}).status_code == 200
        score = saved(client, job_id)
        assert len(drums_of(score, 0)) == 2 and not any(drums_of(score, bar) for bar in range(1, bars))

        outside = client.post(f"{base}/together", json={"expectedRevision": 6, "operations": [bar_drums(1), bar_drums(bars)]})
        assert outside.status_code == 422 and "not in this score" in outside.json()["detail"]
        assert not drums_of(saved(client, job_id), 1)


def _groove_song() -> dict:
    song = json.loads(json.dumps(SONG))
    song["percussion"] = {"voiceSource": "musician", "gridUnit": "eighth", "voices": []}
    song["corrections"]["urls"]["together"] = "/api/jobs/s/score/corrections/together"
    voices = ["low_drum", "mid_drum"]
    song["measures"] = [
        {"measureIndex": bar, "startSeconds": bar * 2.0, "endSeconds": bar * 2.0 + 2, "notes": [], "harmony": [],
         "percussionHits": [{"eventId": f"d{bar}", "hitIndex": 0, "rawKind": "kick", "broadVoice": voices[bar],
                             "quantizedBeat": bar * 4 + 1.5, "notation": "notated"}] if bar < 2 else []}
        for bar in range(7)
    ]
    return song


def test_the_page_copies_one_two_or_four_bars() -> None:
    result = _roll(f"const g={json.dumps(_groove_song())};" + """
t.setDetail("s",g);R.rollChoices.set("s","hit:d0#0");const brief=list=>list.map(item=>[item.target.measureIndex+1,item.hits[0].broadVoice]);
console.log(JSON.stringify({one:brief(R.copiedDrums(g,0,1,1,3)),two:R.copiedDrums(g,0,2,2,6),before:brief(R.copiedDrums(g,1,1,0,2)),around:brief(R.copiedDrums(g,0,2,0,3))}));
""")
    assert result["one"] == [[2, "low_drum"], [3, "low_drum"], [4, "low_drum"]]
    # Bars 3, 5 and 7 hold the drums of bar 1, bars 4 and 6 those of bar 2.
    assert [(item["target"]["measureIndex"] + 1, item["hits"][0]["broadVoice"]) for item in result["two"]] == [
        (3, "low_drum"), (4, "mid_drum"), (5, "low_drum"), (6, "mid_drum"), (7, "low_drum")]
    assert all(validate_operation(item) for item in result["two"])
    # Bars before the copied one can be named too, and the copied ones are left alone.
    assert result["before"] == [[1, "mid_drum"], [3, "mid_drum"]] and result["around"] == [[3, "low_drum"], [4, "mid_drum"]]


def test_the_page_asks_again_instead_of_sending_nonsense() -> None:
    result = _roll(f"const g={json.dumps(_groove_song())};" + """
document.getElementById=()=>null;document.querySelector=()=>null;t.setDetail("s",g);R.setJobs([job]);const sent=[];
t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push(JSON.parse(options.body).operations.length);return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:g,text:async()=>""}});
const panel=(R.rollChoices.set("s","hit:d0#0"),R.renderRollPanel(job,g));
const tell=t.getElement("#jobs-message"),said=[];
const press=async(size,from,to,valid=true)=>{const field=value=>({value:String(value),reportValidity:()=>valid,focus(){}}),inputs=[field(from),field(to)];
  await R.copyDrums({disabled:false,dataset:{jobId:"s"},closest:()=>({dataset:{bar:"0"},querySelectorAll:()=>inputs,querySelector:()=>({value:String(size)})})});said.push(tell.textContent)};
await press(1,5,3);await press(4,5,6);await press(1,1,1);await press(1,2,99,false);await press(1,2,7);
console.log(JSON.stringify({panel,said,sent}));
""")
    assert "Copy the drums of bar 1 to other bars" in result["panel"] and '<option value="4">bars 1 to 4</option>' in result["panel"]
    assert result["said"][0] == "The last bar comes before the first one."
    assert result["said"][1] == "One of the bars to copy has no drums."
    assert result["said"][2] == "Choose other bars than the ones you copy."
    assert result["sent"] == [6]
