"""A bar in the notation leads to its correction (Cycle 244)."""

from __future__ import annotations

import json
from pathlib import Path

from test_frontend_score import ROLL_DETAIL, _run_node
from test_score_notation_audio import audio_node

ROOT = Path(__file__).resolve().parents[1]
JOB = "a" * 32


def test_the_link_follows_the_bar_that_is_meant() -> None:
    seen = audio_node("""
const places=[];review.onPlace=bar=>places.push(bar);const last=()=>places[places.length-1];
const select=get("notation-audio-bar"),out={};
review.setScore(value);out.start=last();
select.value="3";select.fire("change");out.chosen=last();
await review.playRange(2,true);audio.currentTime=2;review.updateCue();out.playing=last();
review.stop();out.stopped=last();
select.value="1";select.fire("change");out.chosenAfterwards=last();
console.log(JSON.stringify(out));
""")
    assert seen == {"start": 1, "chosen": 3, "playing": 2, "stopped": 2, "chosenAfterwards": 1}


def _opened(hash_: str, jobs: str, detail: dict | None = None) -> dict:
    return _run_node(f"""
const shown=[],job={{id:"{JOB}",title:"Song",status:"completed",score:{{available:true,status:"completed",counts:{{measures:2}}}}}};
t.setSongPage("{JOB}");
global.setTimeout=resolve=>{{setImmediate(resolve);return 1}};
t.setDetail("{JOB}",{json.dumps(detail or ROLL_DETAIL)});
t.setFetch(async url=>({{ok:true,status:200,json:async()=>String(url)==="/api/jobs"?{jobs}:{json.dumps(detail or ROLL_DETAIL)}}}));
global.location={{hash:{json.dumps(hash_)}}};
const panel=t.getElement('details[data-open-key="details-{JOB}"]');panel.querySelector=()=>null;
const roll=t.getElement('.roll-scroll[data-focus-key="'+t.links.rollFocusKey("{JOB}")+'"]');roll.closest=()=>({{scrollIntoView:()=>shown.push("roll")}});roll.querySelector=()=>({{getAttribute:()=>"300"}});
const opened=await t.links.openLinkedBar();
const html=t.links.renderScoreRoll(job,{json.dumps(detail or ROLL_DETAIL)});
console.log(JSON.stringify({{opened,shown,html,panel:panel.open===true,focused:roll.focused,left:roll.scrollLeft??0,message:t.getElement("#jobs-message").textContent}}));
""")


def test_the_review_opens_at_the_bar_and_marks_it() -> None:
    detail = json.loads(json.dumps(ROLL_DETAIL))
    seen = _opened(f"#correct-{JOB}-2", "[job]", detail)
    assert seen["opened"] and seen["panel"] and seen["focused"] and seen["shown"] == ["roll"] and seen["left"] == 252
    assert "Bar 2 is marked" in seen["message"]
    # Marked by a frame and by its name, not by colour alone.
    assert seen["html"].count("roll-bar-marked") == 1 and ">Bar 2</text>" in seen["html"] and ">Bar 1</text>" not in seen["html"]


def test_a_link_to_what_is_gone_says_so() -> None:
    gone = _opened(f"#correct-{JOB}-2", '[{...job,id:"other"}]')
    assert not gone["opened"] and "not here any more" in gone["message"] and "roll-bar-marked" not in gone["html"]
    late = _opened(f"#correct-{JOB}-90", "[job]")
    assert not late["opened"] and "no bar 90 any more" in late["message"] and "roll-bar-marked" not in late["html"]


def test_other_links_are_left_alone() -> None:
    for hash_ in ("", "#recordings", "#correct-", f"#correct-{JOB}-0", f"#correct-{JOB}-2<b>", f"#correct-../x-2"):
        seen = _opened(hash_, "[job]")
        assert not seen["opened"] and seen["message"] == "" and "roll-bar-marked" not in seen["html"], hash_


def test_every_way_to_the_review_goes_to_the_bar() -> None:
    page = (ROOT / "app" / "templates" / "score-notation.html").read_text(encoding="utf-8")
    assert page.count("data-correct") == 4 and 'id="notation-correct-bar"' in page
