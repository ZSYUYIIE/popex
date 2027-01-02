"""A bar in the notation plays from there on (Cycle 146)."""

from __future__ import annotations

from pathlib import Path

from test_score_notation_audio import audio_node

ROOT = Path(__file__).resolve().parents[1]
# Two lines of music at a zoom of 2: bars 5 and 6 above, bar 7 below. The renderer counts in tens of pixels.
DRAWING = """
const line=(y,top,bottom)=>({PositionAndShape:{AbsolutePosition:{x:0,y},BorderTop:top,BorderBottom:bottom}}),upper=line(5,-1,14),lower=line(25,-2,14);
const bar=(system,x,width)=>({ParentMusicSystem:system,PositionAndShape:{AbsolutePosition:{x,y:0},Size:{width}}});
const drawing={zoom:2,GraphicSheet:{MeasureList:[[bar(upper,2,10),bar(upper,2,10)],[bar(upper,12,8),bar(upper,12,8)],[bar(lower,2,18)]]}};
const {barBoxes,boxAt}=PopexNotationAudio;
"""


def test_a_point_in_the_music_belongs_to_its_bar() -> None:
    result = audio_node(DRAWING + """
const boxes=barBoxes(drawing,5),at=(x,y)=>boxAt(boxes,x,y)?.bar??null;
console.log(JSON.stringify({first:boxes[0],hit:[at(50,100),at(239,370),at(240,370),at(100,500)],beside:[at(10,100),at(100,420),at(420,100)],broken:[barBoxes(null).length,barBoxes({zoom:1}).length,barBoxes({zoom:1,GraphicSheet:{MeasureList:[[null],[{}]]}}).length]}));
""")
    assert result["first"] == {"bar": 5, "left": 40, "right": 240, "top": 80, "bottom": 380}
    assert result["hit"] == [5, 5, 6, 7]
    # The names before the first bar, the space between two lines and the margin belong to none.
    assert result["beside"] == [None, None, None]
    # A drawing that cannot be read leaves the music as it was, without a click.
    assert result["broken"] == [0, 0, 0]


def test_the_song_goes_on_from_the_bar_that_was_clicked() -> None:
    result = audio_node("""
review.setScore(value);
await review.playRange();audio.currentTime=.5;audio.fire("timeupdate");
review.playFrom(2);await null;const jumped={time:audio.currentTime,bar:get("notation-audio-bar").value,message:report().message};
audio.currentTime=5.5;audio.fire("timeupdate");const third=!audio.paused&&report().position;
audio.currentTime=7;audio.fire("timeupdate");const ended=audio.paused;
review.playFrom(9);const elsewhere=audio.paused;
console.log(JSON.stringify({jumped,third,ended,elsewhere}));
""")
    assert result["jumped"] == {"time": 1.5, "bar": "2", "message": "Playing from bar 2."}
    assert result["third"].startswith("Playing bar 3")
    assert result["ended"] and result["elsewhere"]


def test_repeating_goes_back_to_the_first_shown_bar() -> None:
    result = audio_node("""
review.setScore(value);get("notation-audio-repeat").checked=true;
await review.playRange(3,true);const start=audio.currentTime;
audio.currentTime=7;audio.fire("timeupdate");await null;const again=[audio.currentTime,audio.paused];
console.log(JSON.stringify({start,again}));
""")
    assert result == {"start": 5, "again": [0, False]}


def test_one_bar_goes_round_until_repeat_is_switched_off() -> None:
    result = audio_node("""
review.setScore(value);const repeat=get("notation-audio-repeat");repeat.checked=true;
const round=async()=>{audio.currentTime=7;audio.fire("timeupdate");await null;return [audio.currentTime,audio.paused];};
await review.playRange(3);const first=await round(),second=await round();
repeat.checked=false;repeat.fire("change");await round();const off=audio.paused;
await review.playRange(3);repeat.checked=true;repeat.fire("change");const meanwhile=await round();
console.log(JSON.stringify({first,second,off,meanwhile}));
""")
    assert result == {"first": [5, False], "second": [5, False], "off": True, "meanwhile": [5, False]}


def test_the_keyboard_has_the_same() -> None:
    page = (ROOT / "app/templates/score-notation.html").read_text(encoding="utf-8")
    assert 'id="notation-play-from" class="secondary" type="button" aria-label="From here, play from this bar on"' in page
    assert 'id="notation-play-bar" class="secondary" type="button" aria-label="Play only this bar"' in page
    result = audio_node("""
review.setScore(value);get("notation-audio-bar").value="2";get("notation-play-from").fire("click");await null;
console.log(JSON.stringify({time:audio.currentTime,whole:review.range.whole}));
""")
    assert result == {"time": 1.5, "whole": True}


def test_a_phone_plays_from_the_music_alone() -> None:
    css = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")
    phone = css[css.index("@media (max-width: 760px)") : css.index("@media (forced-colors")]
    # The menu of bars has no room there, so its buttons are left out with it.
    assert ".notation-one-bar, #notation-play-from, #notation-play-bar," in phone


def test_stopping_leaves_the_bar_ready_to_go_on() -> None:
    result = audio_node("""
review.setScore(value);const chosen=get("notation-audio-bar");
get("notation-audio-stop").fire("click");const before=chosen.value;
await review.playRange();audio.currentTime=2.5;audio.fire("timeupdate");get("notation-audio-stop").fire("click");const stopped=chosen.value;
get("notation-play-from").fire("click");await null;const on=audio.currentTime;
await review.playRange(1);audio.currentTime=1.5;audio.fire("timeupdate");
console.log(JSON.stringify({before,stopped,on,alone:chosen.value}));
""")
    # Nothing was heard yet: the first bar stays. A bar that ends by itself stays chosen, so it can be heard again.
    assert result == {"before": "1", "stopped": "2", "on": 1.5, "alone": "2"}
