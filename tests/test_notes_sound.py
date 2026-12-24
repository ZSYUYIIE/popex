"""A chosen note can be compared by ear (Cycle 154)."""

from __future__ import annotations

import json

from test_roll_corrections import SONG, SUMMARY
from test_frontend_score import _run_node

# A stand-in for the browser's sound: it writes down every tone.
SOUND = f"""
const song={json.dumps(SONG)},job={{id:"s",score:{json.dumps(SUMMARY)}}};t.setDetail("s",song);const R=t.roll,tones=[],stopped=[];
const param=()=>({{value:0,setValueAtTime(){{}},linearRampToValueAtTime(){{}},exponentialRampToValueAtTime(){{}},cancelScheduledValues(){{}},setTargetAtTime(){{}}}});
global.AudioContext=class{{constructor(){{this.currentTime=0;this.state="running";this.destination={{}}}}
  createOscillator(){{const own={{frequency:param(),connect:to=>to,start(){{tones.push(Math.round(own.frequency.value))}},stop(at){{stopped.push(at)}}}};return own}}
  createGain(){{return{{gain:param(),connect:to=>to}}}}}};
const player=document.querySelector("#review-player audio");player.paused=true;
const box=on=>({{target:{{checked:on,dataset:{{notesSound:""}}}}}});document.querySelector("#jobs").querySelectorAll=()=>[];
"""


def _sound(body: str) -> dict:
    return _run_node(SOUND + body)


def test_a_note_sounds_at_its_pitch_and_ends_the_one_before() -> None:
    result = _sound("R.soundNote(69);R.soundNote(57);console.log(JSON.stringify({tones,stopped}));")
    assert result["tones"] == [440, 220]
    assert min(result["stopped"]) == 0.1  # the first is cut short by the second


def test_nothing_sounds_over_music_or_when_switched_off() -> None:
    result = _sound("""
player.paused=false;R.soundNote(69);const over=tones.length;player.paused=true;
const change=t.getListener("#jobs","change");await change(box(false));R.soundNote(69);const off=tones.length;await change(box(true));R.soundNote(69);
await change({target:{checked:false,dataset:{action:"other"}}});R.soundNote(69);
console.log(JSON.stringify({over,off,on:tones.length}));
""")
    assert result == {"over": 0, "off": 0, "on": 2}


def test_a_browser_without_sound_corrects_all_the_same() -> None:
    result = _sound("""
global.AudioContext=undefined;R.soundNote(60);global.AudioContext=class{constructor(){throw new Error("no device")}};R.soundNote(60);
console.log(JSON.stringify({tones}));
""")
    assert result["tones"] == []


def test_the_switch_stands_in_the_roll_of_a_score_that_can_be_corrected() -> None:
    result = _sound("""
const html=t.renderScore(job);const {corrections,...plain}=song;t.setDetail("s",plain);console.log(JSON.stringify({html,plain:t.renderScore(job)}));
""")
    assert 'data-notes-sound data-focus-key="roll--s--sound" checked>Notes sound</label>' in result["html"]
    assert "Notes sound" not in result["plain"]
