"""The bars shown can be played as one passage, and the view follows the music (Cycle 121)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from test_frontend_score import APP_JS, _run_node
from test_score_corrections import EDIT_JOB, SUMMARY


def detail(bars: int) -> dict:
    return {
        **{key: value for key, value in SUMMARY.items() if key != "urls"}, "available": True, "warnings": [],
        "timing": {"tempoBpm": 120, "beatsPerMeasure": 4},
        "measures": [{"measureIndex": index, "startSeconds": index * 2.0, "endSeconds": index * 2.0 + 2, "chordSymbol": None,
                      "harmony": [], "notes": []} for index in range(bars)],
    }


def rendered(bars: int) -> str:
    return _run_node(f"""
t.setDetail("edit", {json.dumps(detail(bars))});
console.log(JSON.stringify({{html:t.renderScore({json.dumps(EDIT_JOB)})}}));
""")["html"]


def test_the_shown_bars_can_be_played_together() -> None:
    html = rendered(40)
    assert 'data-start="0" data-end="32" data-bars="Bars 1 to 16" aria-label="Play these bars, 1 to 16">Play these bars</button>' in html
    assert 'data-bars="Bars 1 to 5"' in rendered(5)
    assert "Play these bars" not in rendered(0)


def player(body: str) -> dict:
    """The review player's own functions with a small page around them."""
    script = r'''
const source=require("fs").readFileSync(__APP__,"utf8");
const take=name=>{const start=source.indexOf(`function ${name}(`);if(start<0)throw new Error(name);const end=source.indexOf("\n",start);return source.slice(start,end);};
const names=["ensureReviewPlayer","highlightPlayingBar","turnToPlayingBars","barAt","heardBar","heardBarText","showHeardBar","takeHeardBar","keepPlayheadInView","startReviewSound","loadReviewSound","followReviewSource","playBar","showBars","barWindow","barPages","barRangeText","rollBeatAt"];
class Node{constructor(){this.dataset={};this.listeners={};this.kids={};this.textContent="";this.checked=false;this.attributes={};const set=new Set();this.classList={contains:x=>set.has(x),add:x=>set.add(x),remove:x=>set.delete(x),toggle:(x,on)=>on?set.add(x):set.delete(x)};}
 addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}fire(name){for(const fn of this.listeners[name]||[])fn();}setAttribute(k,v){this.attributes[k]=v;}querySelector(key){return this.kids[key]??=key==="audio"?new Audio():new Node();}remove(){page.player=null;}}
class Audio extends Node{constructor(){super();this.currentTime=0;this.paused=true;this.error=null;this.loads=0;}
 load(){this.loads++;this.paused=true;this.currentTime=0;}play(){this.paused=false;this.fire("play");return Promise.resolve();}pause(){this.paused=true;this.fire("pause");}at(time){this.currentTime=time;this.fire("timeupdate");}}
const page={player:null},rows=[],frame=new Node();
const document={activeElement:null,body:{classList:{add(){},remove(){}},appendChild(item){item.tagName="SECTION";page.player=item;}},createElement:()=>new Node(),querySelector:key=>key==="#review-player"?page.player:null,querySelectorAll:key=>key.startsWith(".score-roll")?[frame]:rows};
const job={id:"j"},scoreCache=new Map([["j",{measures:Array.from({length:40},(_,i)=>({startSeconds:i*2,endSeconds:i*2+2}))}]]);
let lastRenderedJobs=[job],pendingFocusKey="",renders=0,said="",sounds=[["mix","Full recording","/mix"],["written","Written notes","/written?v=1"]];
const barWindows=new Map(),markedBars=new Map(),reviewSources=new Map(),safeId=x=>x,reviewAudioOptions=()=>sounds,setJobsMessage=x=>{said=x;},renderJobs=()=>{renders++;},keepChoicesInSight=()=>{};
frame.dataset={reviewJob:"j",secondsPerBeat:"0.5",beatWidth:"10"};const roll=frame.kids[".roll-scroll"]={clientWidth:100,scrollLeft:0};frame.kids[".roll-playhead-group"]=new Node();
let safeUiText=(x,d)=>x||d,reviewNext=null,reviewSpeed=1,followPlayingBars=true,heardAt=null;
__PAGES__
eval(names.map(take).join("\n")+`;Object.assign(globalThis,{${names.join(",")}})`);
const press=(from,to,extra={})=>playBar({dataset:{jobId:"j",start:String(from),end:String(to),bar:"1",...extra}});
const audio=()=>page.player.querySelector("audio"),label=()=>page.player.querySelector(".review-label").textContent,shown=()=>barWindow("j",scoreCache.get("j")).from;
const ready=()=>audio().fire("loadedmetadata");
__BODY__
'''
    constants = "\n".join(
        line for line in APP_JS.read_text(encoding="utf-8").splitlines() if "PAGE_BARS=" in line and line.startswith("const")
    )
    script = script.replace("__APP__", json.dumps(str(APP_JS))).replace("__PAGES__", constants).replace("__BODY__", body)
    result = subprocess.run(["node", "-"], input=script, check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


def test_a_passage_stops_at_its_end_or_repeats() -> None:
    result = player('''
press(0,32,{bars:"Bars 1 to 16"});ready();const name=label();
page.player.querySelector(".review-repeat input").checked=true;audio().at(32.1);const again=[audio().currentTime,audio().paused];
page.player.querySelector(".review-repeat input").checked=false;audio().at(32.1);
console.log(JSON.stringify({name,again,stopped:audio().paused,renders}));
''')
    assert result == {"name": "Bars 1 to 16 · Full recording", "again": [0, False], "stopped": True, "renders": 0}


def test_the_bars_turn_when_the_music_plays_past_them() -> None:
    result = player('''
press(30,32);ready();audio().at(32.1);const atEnd=shown();
audio().play();audio().at(33);const turned=[shown(),label(),renders];
showBars("j",0,"");audio().at(34);const chosen=shown();
audio().pause();audio().play();audio().at(35);const again=shown();
barWindows.set("j",0);document.activeElement={closest:()=>true};audio().at(36);
console.log(JSON.stringify({atEnd,turned,chosen,again,editing:shown()}));
''')
    assert result["atEnd"] == 0
    assert result["turned"] == [16, "Bars 17 to 32 · Full recording", 1]
    assert result["chosen"] == 0  # the musician looks at other bars
    assert result["again"] == 16
    assert result["editing"] == 0  # nothing moves under a correction


def test_the_player_says_which_bar_sounds() -> None:
    result = player('''
const row=new Node(),other=new Node();row.dataset={jobId:"j"};other.dataset={jobId:"k"};row.hidden=other.hidden=true;
const all=document.querySelectorAll;document.querySelectorAll=key=>key===".heard-bar"?[row,other]:all(key);
const bar=()=>page.player.querySelector(".review-bar").textContent,seen=[];
press(0,80,{bars:"From bar 1"});ready();
for(const time of [0.5,2.1,4.1,25]){audio().at(time);seen.push([bar(),row.hidden]);}
audio().pause();const stopped=[bar(),heardBar("j"),row.querySelector("span").textContent,label()];
audio().at(79.99);const last=bar();audio().at(500);
console.log(JSON.stringify({seen,stopped,last,after:bar(),other:other.hidden,elsewhere:heardBar("k")}));
''')
    # The first bar cannot be shorter, so nothing is offered before bar 3.
    assert result["seen"] == [["Bar 1", True], ["Bar 2", True], ["Bar 3", False], ["Bar 13", False]]
    assert result["stopped"] == ["Bar 13", 13, "You hear bar 13", "From bar 1 · Full recording"]
    assert result["last"] == "Bar 40"
    assert result["other"] is True and result["elsewhere"] == 0


def test_the_bar_before_the_one_that_sounds_wrong_is_the_shorter_one() -> None:
    result = player('''
const group=new Node(),mark=right=>{takeHeardBar({dataset:{jobId:"j",right},closest:()=>group});return [group.querySelector(".short-bar-number").value,group.querySelector(".short-bar-right").value,said];};
group.kids['[data-action="add-short-bar"]']={focus(){group.focused=true;}};
press(0,80);ready();audio().at(2.5);const early=mark("before")[0]??null;audio().at(25);audio().pause();
console.log(JSON.stringify({early,wrong:mark("before"),right:mark("after"),focused:group.focused}));
''')
    assert result["early"] is None
    assert result["wrong"] == ["12", "before", "Bar 12 is filled in, and the bars before it stay as they are."]
    assert result["right"] == ["12", "after", "Bar 12 is filled in, and the bars after it stay as they are."]
    assert result["focused"] is True


def test_the_roll_moves_on_with_the_playhead_unless_the_musician_scrolled_away() -> None:
    result = player('''
press(0,80);ready();audio().at(1);const early=roll.scrollLeft;audio().at(4.9);const moved=roll.scrollLeft;
roll.scrollLeft=500;audio().at(5.4);const away=roll.scrollLeft;audio().pause();audio().play();audio().at(6);
console.log(JSON.stringify({early,moved,away,back:roll.scrollLeft}));
''')
    assert result["early"] == 0 and result["moved"] == 92
    assert result["away"] == 500 and result["back"] == 114


def test_a_change_of_sound_while_loading_keeps_the_moment() -> None:
    result = player('''
press(10,12);ready();audio().at(10.5);
reviewSources.set("j","written");followReviewSource("j");reviewSources.set("j","mix");followReviewSource("j");reviewSources.set("j","written");followReviewSource("j");
const loading=audio().currentTime;ready();const now=[audio().currentTime,audio().paused,audio().dataset.src,label()];
sounds=[sounds[0],["written","Written notes","/written?v=2"]];followReviewSource("j");ready();
console.log(JSON.stringify({loading,now,corrected:[audio().currentTime,audio().paused,audio().dataset.src]}));
''')
    assert result["loading"] == 0
    assert result["now"] == [10.5, False, "/written?v=1", "Bar 1 · Written notes"]
    assert result["corrected"] == [10.5, False, "/written?v=2"]


def test_the_speed_holds_through_a_change_of_sound_and_a_new_player() -> None:
    result = player('''
press(0,2);ready();const speed=page.player.querySelector(".review-speed select");
for(const fn of speed.listeners.change)fn({target:{value:"0.5"}});const chosen=[audio().playbackRate,audio().defaultPlaybackRate];
page.player.remove();press(0,2);
console.log(JSON.stringify({chosen,again:[audio().playbackRate,audio().defaultPlaybackRate]}));
''')
    # Loading another sound sets the rate to the default one.
    assert result == {"chosen": [0.5, 0.5], "again": [0.5, 0.5]}


def test_a_sound_that_fails_can_be_tried_again() -> None:
    result = player('''
press(0,2);audio().error={code:4};audio().fire("error");const heard=said,loads=audio().loads;
press(0,2);console.log(JSON.stringify({heard,again:audio().loads-loads}));
''')
    assert "could not be played" in result["heard"] and result["again"] == 1


def test_both_players_offer_the_same_speeds() -> None:
    root = Path(__file__).resolve().parents[1] / "app"
    notation = re.search(r'<select id="notation-speed">(.*?)</select>', (root / "templates/score-notation.html").read_text(encoding="utf-8"))[1]
    offered = [(float(value), label) for value, label in re.findall(r'<option value="([\d.]+)">(\d+%)</option>', notation)]
    assert offered == [(percent / 100, f"{percent}%") for percent in range(100, 45, -5)]
    review = re.search(r'class="review-speed">Speed<select>\$\{\[(.*?)\]\.map', (root / "static/app.js").read_text(encoding="utf-8"))[1]
    assert [(float(value), label) for value, label in re.findall(r'\[([\d.]+),"(\d+%)"\]', review)] == offered
