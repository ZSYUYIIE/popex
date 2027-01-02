"""Recording playback follows the timing of the displayed saved score."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from test_harmony_api import make_settings
from test_score_corrections import build, client_for, saved, score_file_digest
from test_score_percussion import create_drum_job
from test_score_notation import notation_node

ROOT = Path(__file__).resolve().parents[1]


def test_notation_can_request_compact_exact_saved_measure_timing(tmp_path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        digest = score_file_digest(settings, job_id)
        document = saved(client, job_id)
        base = f"/api/jobs/{job_id}/score/saved"
        assert "measureTiming" not in client.get(base).json()
        response = client.get(base + "?includeMeasureTiming=true")
        assert response.status_code == 200
        assert response.json()["measureTiming"] == [
            {key: measure[key] for key in ("measureIndex", "startSeconds", "endSeconds")}
            for measure in document["measures"]
        ]
        assert "measures" not in response.json()
        assert score_file_digest(settings, job_id) == digest


def test_local_notation_has_explicit_recording_review_controls(tmp_path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        page = client.get(f"/jobs/{job_id}/notation")
    assert page.status_code == 200
    assert 'id="notation-audio"' in page.text
    assert "Play shown bars" in page.text
    assert "<span>Repeat</span>" in page.text
    assert "score-notation-audio.js?v=" in page.text
    assert "autoplay" not in page.text


@pytest.mark.parametrize("flag", ["yes", "1", "", "TRUE"])
def test_compact_measure_timing_flag_is_strict(tmp_path, flag):
    with client_for(make_settings(tmp_path)) as client:
        assert client.get(f"/api/jobs/{'0' * 32}/score/saved?includeMeasureTiming={flag}").status_code == 422


def audio_node(body):
    script = r'''
const fs=require("fs");
class Element {
  constructor(){this.listeners={};this.children=[];this.value="";this.textContent="";this.disabled=false;this.hidden=false;this.checked=false;}
  addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
  fire(name){for(const fn of this.listeners[name]||[])fn();}
  replaceChildren(){this.children=[];}
  add(item){this.children.push(item);}
}
class Audio extends Element {
  constructor(){super();this.currentTime=0;this.duration=20;this.paused=true;this.ended=false;this.playbackRate=1;this.playCalls=0;this.loads=0;this.defer=false;this.pending=[];this.reject=false;}
  pause(){this.paused=true;this.fire("pause");}
  play(){this.playCalls++;this.paused=false;this.ended=false;this.fire("play");if(this.reject)return Promise.reject(new Error("simulated audio error"));return this.defer?new Promise((resolve,reject)=>this.pending.push({resolve,reject})):Promise.resolve();}
  load(){this.loads++;this.currentTime=0;}
  removeAttribute(key){delete this[key];}
}
const elements=new Map();
const get=id=>{if(!elements.has(id))elements.set(id,id==="notation-audio"?new Audio():new Element());return elements.get(id);};
global.Option=class{constructor(text,value){this.textContent=text;this.value=value;}};
eval(fs.readFileSync(__FILE__,"utf8"));
const {Review,snapshot,barAt,measureCue}=PopexNotationAudio;
const audio=get("notation-audio"),review=new Review(get),cue=[];
const value={jobId:"a".repeat(32),sourceUrl:"/api/jobs/"+"a".repeat(32)+"/files/analysis.wav",start:1,end:3,measures:[
  {measureIndex:0,startSeconds:-0.5,endSeconds:1.5},
  {measureIndex:1,startSeconds:1.5,endSeconds:4},
  {measureIndex:2,startSeconds:5,endSeconds:7}
]};
const report=()=>({position:get("notation-audio-position").textContent,message:get("notation-audio-status").textContent});
(async()=>{__BODY__ review.stop(false);})().catch(error=>{review.stop(false);console.error(error);process.exit(1);});
'''.replace("__FILE__", json.dumps(str(ROOT / "app/static/score-notation-audio.js"))).replace("__BODY__", body)
    result = subprocess.run(["node", "-"], input=script, cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


def test_audio_snapshot_is_bound_to_exact_job_and_saved_timing():
    result = audio_node('''
const original=snapshot(value);value.measures[0].endSeconds=99;
const urls=["https://evil.test/x.wav","//evil.test/x.wav","/api/jobs/"+"b".repeat(32)+"/files/analysis.wav",value.sourceUrl+"?next=http://evil.test",value.sourceUrl.replace("analysis.wav","../analysis.wav")];
console.log(JSON.stringify({start:original.measures[0].startSeconds,end:original.measures[0].endSeconds,gap:barAt(original.measures,4.5),boundary:barAt(original.measures,1.5).measureIndex,refused:urls.every(sourceUrl=>snapshot({...value,sourceUrl})===null)}));
''')
    assert result == {"start": 0, "end": 1.5, "gap": None, "boundary": 1, "refused": True}


@pytest.mark.parametrize("setup", [
    "value.end=401;",
    "value.measures[1].startSeconds=1;",
    "value.measures[1].endSeconds=NaN;",
    "value.measures[1].measureIndex=0;",
    "value.measures.pop();",
    "value.measures[0].endSeconds=0;",
])
def test_audio_snapshot_refuses_unsafe_timing(setup):
    assert audio_node(setup + "console.log(JSON.stringify({refused:snapshot(value)===null}));") == {"refused": True}


def test_audio_no_autoplay_exact_bar_seek_and_bounded_stop():
    result = audio_node('''
review.setScore(value,(index,playing)=>cue.push([index,playing]));
const noAutoplay=audio.playCalls===0;
await review.playRange(2);const start=audio.currentTime;
audio.currentTime=2;audio.fire("timeupdate");const playing=report();
audio.currentTime=4;audio.fire("timeupdate");
console.log(JSON.stringify({noAutoplay,start,playing,paused:audio.paused,range:review.range,cue,message:report().message}));
''')
    assert result["noAutoplay"] and result["start"] == 1.5
    assert result["playing"]["position"].startswith("Playing bar 2")
    assert result["paused"] and result["range"] is None
    assert [1, True] in result["cue"] and "finished" in result["message"]


def test_audio_gap_outside_seek_repeat_and_new_snapshot_pause():
    result = audio_node('''
review.setScore(value);get("notation-audio-repeat").checked=true;
await review.playRange();audio.currentTime=4.5;audio.fire("timeupdate");const gap=report().position;
audio.currentTime=7;audio.fire("timeupdate");await Promise.resolve();
const repeated={time:audio.currentTime,calls:audio.playCalls,paused:audio.paused};
review.setScore({...value,start:2,end:3});const paused=audio.paused;
const fresh=report().position;
await review.playRange();audio.pause();audio.currentTime=0;audio.fire("timeupdate");
console.log(JSON.stringify({gap,repeated,paused,fresh,outside:report().position,choices:get("notation-audio-bar").children.map(x=>x.value)}));
''')
    assert "timing gap" in result["gap"]
    assert result["repeated"] == {"time": 0, "calls": 2, "paused": False}
    assert result["paused"] and result["fresh"] == "Starts at bar 2" and "outside" in result["outside"]
    assert result["choices"] == ["2", "3"]


def test_audio_stop_wins_over_pending_play_and_old_failure_cannot_stop_new_play():
    result = audio_node('''
review.setScore(value);audio.defer=true;
const old=review.playRange();review.stop();audio.pending[0].resolve();await old;
const stopped=audio.paused;
const a=review.playRange(1),b=review.playRange(2);
audio.pending[1].reject(new Error("old request failed"));await a;
audio.pending[2].resolve();await b;
console.log(JSON.stringify({stopped,paused:audio.paused,start:audio.currentTime,message:report().message}));
''')
    assert result["stopped"] and not result["paused"]
    assert result["start"] == 1.5 and result["message"].startswith("Playing bar 2")


def test_audio_error_and_short_recording_leave_notation_context_retryable():
    result = audio_node('''
review.setScore(value);audio.reject=true;await review.playRange();const failed=report().message;
audio.reject=false;audio.duration=1;await review.playRange(3);const short=report().message;
audio.duration=20;audio.fire("error");const error=report().message;
review.setScore(value);await review.playRange(1);
console.log(JSON.stringify({failed,short,error,retry:!audio.paused,loads:audio.loads}));
''')
    assert "could not start" in result["failed"]
    assert "after the recording ends" in result["short"]
    assert "Notation and downloads are unchanged" in result["error"]
    assert result["retry"] and result["loads"] == 2


def test_the_page_is_told_where_the_bar_that_plays_stands():
    result = audio_node('''
const places=[];const iterator={CurrentMeasureIndex:0,EndReached:false};
const cursor={Iterator:iterator,cursorElement:{name:"shade"},hide(){},show(){},next(){iterator.CurrentMeasureIndex++;},reset(){iterator.CurrentMeasureIndex=0;}};
const update=measureCue({cursor},0,element=>places.push([iterator.CurrentMeasureIndex,element.name]));
update(1,true);update(1,true);update(2,true);update(null,false);
console.log(JSON.stringify({places}));
''')
    assert result == {"places": [[1, "shade"], [2, "shade"]]}  # once a bar, and not when it stops


def test_bar_cursor_uses_actual_indices_without_automatic_scroll():
    result = audio_node('''
const calls=[];const iterator={CurrentMeasureIndex:0,EndReached:false};
const cursor={Iterator:iterator,hide(){calls.push("hide");},show(){calls.push("show:"+iterator.CurrentMeasureIndex);},next(){iterator.CurrentMeasureIndex++;},reset(){calls.push("reset");iterator.CurrentMeasureIndex=0;}};
const update=measureCue({cursor});update(2,true);update(1,true);update(null,false);
measureCue({cursor:{hide(){},get Iterator(){throw new Error("bad cursor");}}})(2,true);
console.log(JSON.stringify({calls}));
''')
    assert "show:2" in result["calls"] and "show:1" in result["calls"] and "reset" in result["calls"]


def test_audio_script_syntax():
    subprocess.run(["node", "--check", str(ROOT / "app/static/score-notation-audio.js")], check=True, capture_output=True)


def test_failed_render_never_rebinds_the_previous_audio_snapshot():
    result = notation_node('''
await t.render({preventDefault(){}});
const first=t.element("notation-paper").children[0];
failRender=true;t.element("notation-view").value="original";
await t.render({preventDefault(){}});
console.log(JSON.stringify({calls:audioCalls.length,job:audioCalls[0].jobId,start:audioCalls[0].start,end:audioCalls[0].end,preserved:first===t.element("notation-paper").children[0]}));
''', audio_setup='''
const audioCalls=[];
global.PopexNotationAudio={Review:class{setScore(value){audioCalls.push(value);}},measureCue:()=>()=>{}};
''')
    assert result == {"calls": 1, "job": "a" * 32, "start": 1, "end": 2, "preserved": True}


def test_audio_initialization_failure_cannot_remove_a_successful_svg():
    result = notation_node('''
await t.render({preventDefault(){}});
console.log(JSON.stringify({svg:!!t.element("notation-paper").children[0]?.querySelector("svg"),disabled:t.element("notation-audio-controls").disabled,message:t.element("notation-audio-status").textContent}));
''', audio_setup='''
global.PopexNotationAudio={Review:class{setScore(){throw new Error("audio unavailable");}stop(){}},measureCue:()=>()=>{}};
''')
    assert result["svg"] and result["disabled"]
    assert "The notation and the downloads work" in result["message"]


def test_bar_cursor_counts_from_the_first_shown_bar():
    # The notation page loads only the shown bars, so score bar 30 (index 29)
    # is the cursor's second measure when bars 29-36 are shown.
    result = audio_node('''
const calls=[];const iterator={CurrentMeasureIndex:0,EndReached:false};
const cursor={Iterator:iterator,hide(){},show(){calls.push("show:"+iterator.CurrentMeasureIndex);},next(){iterator.CurrentMeasureIndex++;},reset(){iterator.CurrentMeasureIndex=0;}};
const update=measureCue({cursor},28);update(29,true);update(28,true);
console.log(JSON.stringify({calls}));
''')
    assert result["calls"] == ["show:1", "show:0"]


# -- the count before the music (Cycle 161) ----------------------------------------


COUNTING = '''
const tones=[],clock={currentTime:0,resume:()=>Promise.resolve(),destination:{},
  createOscillator(){const tone={frequency:{},connect:x=>x,start(at){tone.at=at;tones.push(tone)},stop(at){tone.end=at}};return tone},
  createGain:()=>({gain:{setValueAtTime(){},exponentialRampToValueAtTime(){}},connect:x=>x})};
global.AudioContext=function(){return clock};
let due=[];global.setTimeout=(fn,ms)=>{due.push([fn,ms]);return due.length};global.clearTimeout=id=>{if(id)due[id-1]=null};
const settle=async()=>{for(let i=0;i<6;i++)await Promise.resolve()};
const beat=async()=>{const job=due.pop();due=[];if(!job)return;clock.currentTime+=job[1]/1000;job[0]();await settle()};
get("notation-count-in").checked=true;get("notation-speed").value="1";
'''


def test_a_bar_is_counted_before_the_music_starts():
    result = audio_node(COUNTING + '''
review.setScore({...value,pulses:4},(index,playing)=>cue.push([index,playing]));
get("notation-speed").value="0.5";review.playRange(2);await settle();
const before={calls:audio.playCalls,time:audio.currentTime,said:report().position,cue:cue.at(-1)};
const seen=[];for(let i=0;i<4;i++){seen.push(report().position);await beat();}
console.log(JSON.stringify({before,seen,pitches:tones.map(t=>t.frequency.value),gaps:tones.slice(1).map((t,i)=>t.at-tones[i].at),calls:audio.playCalls,counting:review.counting}));
''')
    # Bar 2 lasts 2.5 s, so at half speed its four beats are 1.25 s apart.
    assert result["before"] == {"calls": 0, "time": 1.5, "said": "Counting in: 1", "cue": [1, True]}
    assert result["seen"] == [f"Counting in: {n}" for n in (1, 2, 3, 4)]
    assert result["pitches"] == [2100, 1400, 1400, 1400] and result["gaps"] == pytest.approx([1.25] * 3)
    assert result["calls"] == 1 and result["counting"] is None


def test_stopping_the_count_keeps_the_music_silent():
    result = audio_node(COUNTING + '''
review.setScore({...value,pulses:4});const run=review.playRange();await settle();await beat();
get("notation-audio-stop").fire("click");await run;
console.log(JSON.stringify({calls:audio.playCalls,cut:tones.every(t=>t.end===undefined),said:report().position,left:due.filter(Boolean).length}));
''')
    assert result == {"calls": 0, "cut": True, "said": "Starts at bar 1", "left": 0}


def test_only_the_first_time_round_is_counted():
    result = audio_node(COUNTING + '''
review.setScore({...value,pulses:4});get("notation-audio-repeat").checked=true;review.playRange();await settle();
for(let i=0;i<4;i++)await beat();const first=tones.length;
audio.currentTime=7;audio.fire("timeupdate");await settle();
console.log(JSON.stringify({first,after:tones.length,calls:audio.playCalls,time:audio.currentTime}));
''')
    assert result == {"first": 4, "after": 4, "calls": 2, "time": 0}


def test_the_length_of_the_count():
    result = audio_node('''
const {countBefore}=PopexNotationAudio,bars=(...lengths)=>lengths.map(x=>({startSeconds:10,endSeconds:10+x}));
console.log(JSON.stringify([countBefore(bars(2,2,2),4),countBefore(bars(1.8,1.8),2),countBefore(bars(0.4,3,3),3,0.75)]));
''')
    # Two beats are too few to come in on, and a cut first bar does not set the tempo.
    assert [(item["beats"], round(item["seconds"], 3)) for item in result] == [(4, 0.5), (4, 0.9), (3, 1.333)]


def test_without_the_box_or_the_browsers_sound_the_music_starts_at_once():
    result = audio_node(COUNTING + '''
review.setScore({...value,pulses:4});get("notation-count-in").checked=false;await review.playRange();const off=audio.playCalls;
delete global.AudioContext;get("notation-count-in").checked=true;await review.playRange();
console.log(JSON.stringify([off,audio.playCalls,tones.length]));
''')
    assert result == [1, 2, 0]


def test_a_player_a_hair_before_the_bar_is_in_the_bar():
    result = audio_node("console.log(JSON.stringify([barAt(value.measures,1.4999995).measureIndex,barAt(value.measures,4.9999995).measureIndex,barAt(value.measures,4.5)]));")
    assert result == [0, 2, None]


def test_a_long_rest_stays_marked_while_its_bars_play():
    result = audio_node('''
const places=[];const iterator={CurrentMeasureIndex:0,EndReached:false};
const cursor={Iterator:iterator,cursorElement:{},hide(){},show(){},next(){iterator.CurrentMeasureIndex++;},reset(){iterator.CurrentMeasureIndex=0;}};
const bars=[{},{multipleRestMeasureNumber:1},{multipleRestMeasureNumber:2},{multipleRestMeasureNumber:3},{}];
const update=measureCue({cursor,Sheet:{SourceMeasures:bars}},10,()=>places.push(iterator.CurrentMeasureIndex));
for(const index of [10,11,12,13,14])update(index,true);
console.log(JSON.stringify({places}));
''')
    assert result == {"places": [0, 1, 4]}


# -- a passage that gets faster each time (Cycle 460) ------------------------------


ROUNDS = '''
review.setScore(value);get("notation-audio-repeat").checked=true;get("notation-audio-repeat").fire("change");
get("notation-faster").checked=true;const speed=get("notation-speed"),seen=[];
const choose=value=>{speed.value=value;speed.fire("change")};
const round=async()=>{audio.currentTime=7;audio.fire("timeupdate");await Promise.resolve();seen.push([speed.value,audio.playbackRate,audio.defaultPlaybackRate])};
'''


def test_a_repeated_passage_gets_faster_up_to_full_speed():
    result = audio_node(ROUNDS + '''
choose("0.85");await review.playRange();const first=[speed.value,audio.playbackRate];
for(let i=0;i<4;i++)await round();
console.log(JSON.stringify({first,seen,playing:!audio.paused}));
''')
    assert result["first"] == ["0.85", 0.85]  # the first time as chosen
    assert result["seen"] == [["0.9", 0.9, 0.9], ["0.95", 0.95, 0.95], ["1", 1, 1], ["1", 1, 1]] and result["playing"]


def test_a_speed_chosen_meanwhile_goes_on_from_there():
    result = audio_node(ROUNDS + '''
choose("0.5");await review.playRange();await round();choose("0.7");await round();
get("notation-faster").checked=false;await round();
console.log(JSON.stringify({seen}));
''')
    assert [value for value, _rate, _default in result["seen"]] == ["0.55", "0.75", "0.75"]


def test_the_choice_is_seen_only_while_repeat_is_on():
    result = audio_node('''
const choice=get("notation-faster-choice"),repeat=get("notation-audio-repeat"),seen=[choice.hidden];
for(const on of [true,false]){repeat.checked=on;repeat.fire("change");seen.push(choice.hidden);}
console.log(JSON.stringify({seen}));
''')
    assert result["seen"] == [True, False, True]
