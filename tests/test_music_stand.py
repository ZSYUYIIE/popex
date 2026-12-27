"""Reading while playing: the whole window for the music, and whole lines per page (Cycle 148)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from test_harmony_api import make_settings
from test_score_corrections import client_for
from test_score_percussion import create_drum_job

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app/static/score-notation.css").read_text(encoding="utf-8")


def stand_node(body: str) -> dict:
    script = r"""
const make=()=>({listeners:{},hidden:false,focused:0,addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);},fire(name,event={}){for(const fn of this.listeners[name]||[])fn(event);},focus(){this.focused++;}});
const calls=[],scrolled=[];global.scrollBy=options=>scrolled.push(Math.round(options.top));
const locks=[];Object.defineProperty(globalThis,"navigator",{configurable:true,value:{wakeLock:{request:async kind=>{const lock={kind,released:false,release(){this.released=true;return Promise.resolve();}};locks.push(lock);return lock;}}}});
const classes=new Set(),page={...make(),fullscreenElement:null,visibilityState:"visible",body:{classList:{toggle:(name,on)=>on?classes.add(name):classes.delete(name)}},
  documentElement:{requestFullscreen(){calls.push("request");page.fullscreenElement=this;page.fire("fullscreenchange");return Promise.resolve();}},
  exitFullscreen(){calls.push("exit");page.fullscreenElement=null;page.fire("fullscreenchange");return Promise.resolve();}};
eval(require("fs").readFileSync(__FILE__,"utf8"));
const {Stand,musicLines,pageTurn}=PopexNotationStand;
// Six lines of music, 200 high and 220 apart, in a window with 500 above the player.
const lines=(scroll=0)=>Array.from({length:6},(_,i)=>({top:12+220*i-scroll,bottom:212+220*i-scroll}));
const open=make(),close=make(),back=make(),next=make(),dark=[];close.hidden=true;let where=0,turns=0,laidOut=0;
const stand=new Stand({page,open,close,back,next,dark:may=>dark.push(may),lines:()=>lines(where),height:()=>500,changed:change=>{change();laidOut++;},turned:()=>turns++});
const press=(key,extra={})=>{let prevented=false;page.fire("keydown",{key,target:{tagName:"BUTTON"},preventDefault(){prevented=true;},...extra});return prevented;};
(async()=>{__BODY__})().catch(error=>{console.error(error);process.exit(1);});
""".replace("__FILE__", json.dumps(str(ROOT / "app/static/score-notation-stand.js"))).replace("__BODY__", body)
    done = subprocess.run(["node", "-"], input=script, cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(done.stdout)


def test_a_page_turn_shows_whole_lines() -> None:
    result = stand_node("""
let at=0;const pages=[at];for(let i=0;i<9;i++){const step=pageTurn(lines(at),500,true);if(step===null)break;at+=step;pages.push(at);}
const back=[];for(let i=0;i<9;i++){const step=pageTurn(lines(at),500,false);if(step===null)break;at+=step;back.push(at);}
console.log(JSON.stringify({pages,back,none:pageTurn([],500,true)}));
""")
    # Two lines fit, so the third opens the next page; nothing is skipped and the last page is the end.
    assert result["pages"] == [0, 440, 880]
    assert result["back"] == [440, 0]
    assert result["none"] is None


def test_a_line_taller_than_the_window_is_read_in_steps() -> None:
    result = stand_node("""
const tall=scroll=>[{top:12-scroll,bottom:912-scroll},{top:932-scroll,bottom:1832-scroll}];
let at=0;const pages=[];for(let i=0;i<9;i++){const step=pageTurn(tall(at),500,true);if(step===null)break;at+=step;pages.push(Math.round(at));}
const back=[];for(let i=0;i<9;i++){const step=pageTurn(tall(at),500,false);if(step===null)break;at+=step;back.push(Math.round(at));}
console.log(JSON.stringify({pages,back}));
""")
    # Never further than the window shows, and the next line begins at the top.
    assert result["pages"] == [381, 424, 920, 1301, 1344]
    assert result["back"][-1] == 0 and all(0 < a - b <= 500 for a, b in zip([1344, *result["back"]], result["back"]))


def test_bars_side_by_side_are_one_line() -> None:
    result = stand_node("""
console.log(JSON.stringify(musicLines([{top:0,bottom:90},{top:0,bottom:90},{top:110,bottom:200},{top:110,bottom:200}])));
""")
    assert result == [{"top": 0, "bottom": 90}, {"top": 110, "bottom": 200}]


def test_entering_and_leaving() -> None:
    result = stand_node("""
const before=press("ArrowRight");open.fire("click");await null;await null;
const during={on:classes.has("on-the-stand"),close:close.hidden,focus:close.focused,lock:locks[0]?.kind};
const turned=press("ArrowRight"),typed=press("ArrowRight",{target:{tagName:"SELECT"}});
page.exitFullscreen();await null;
console.log(JSON.stringify({before,during,turned,typed,scrolled,turns,after:{on:classes.has("on-the-stand"),close:close.hidden,focus:open.focused,lock:locks[0].released},laidOut,calls}));
""")
    assert result["before"] is False  # elsewhere the keys do what they always do
    assert result["during"] == {"on": True, "close": False, "focus": 1, "lock": "screen"}
    assert result["turned"] is True and result["typed"] is False and result["scrolled"] == [440] and result["turns"] == 1
    # Escape in a full screen is the browser's; the page follows it.
    assert result["after"] == {"on": False, "close": True, "focus": 1, "lock": True}
    assert result["laidOut"] == 2


def test_a_browser_without_full_screen_or_wake_lock_has_the_stand_too() -> None:
    result = stand_node("""
delete page.documentElement.requestFullscreen;Object.defineProperty(globalThis,"navigator",{configurable:true,value:{}});
open.fire("click");await null;const on=classes.has("on-the-stand");press("PageDown");press("Escape");
console.log(JSON.stringify({on,scrolled,left:!classes.has("on-the-stand")}));
""")
    assert result == {"on": True, "scrolled": [440], "left": True}


def test_two_buttons_turn_the_page_where_there_are_no_keys() -> None:
    result = stand_node("""
open.fire("click");await null;next.fire("click");where=440;back.fire("click");where=0;back.fire("click");
console.log(JSON.stringify({scrolled,turns}));
""")
    # As with the keys: whole lines, and nothing at the start of the music.
    assert result == {"scrolled": [440, -440], "turns": 2}


def test_a_screen_that_may_go_dark_is_told_of() -> None:
    kept = stand_node("""
open.fire("click");for(let i=0;i<5;i++)await null;const on=[...dark];page.fire("keydown",{key:"Escape",target:{tagName:"BUTTON"}});console.log(JSON.stringify({on,dark}));
""")
    assert kept == {"on": [False], "dark": [False, False]}
    for browser in ("{}", '{wakeLock:{request:async()=>{throw new Error("NotAllowedError")}}}'):
        result = stand_node(f"""
Object.defineProperty(globalThis,"navigator",{{configurable:true,value:{browser}}});open.fire("click");for(let i=0;i<5;i++)await null;console.log(JSON.stringify({{dark}}));
""")
        assert result == {"dark": [True]}


def test_the_page_offers_it(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        page = client.get(f"/jobs/{job_id}/notation").text
    assert "score-notation-stand.js?v=" in page
    assert page.index("score-notation-stand.js") < page.index("score-notation.js?v=")
    assert 'id="notation-stand-close" class="secondary" type="button" aria-label="Leave full screen" hidden' in page
    assert 'aria-label="Previous page"' in page and 'aria-label="Next page"' in page
    assert ".notation-turn { display: none; }" in CSS and ".on-the-stand .notation-turn { display: flex;" in CSS
    # The player stays; everything else makes room.
    hidden = CSS[CSS.index(".on-the-stand .app-header") :].split("{")[0]
    assert "#notation-controls" in hidden and ".notation-more" in hidden and ".notation-player" not in hidden
