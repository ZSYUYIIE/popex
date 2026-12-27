"""On a phone, what corrects a note stays in reach, and never lies over the note (Cycle 322)."""

from __future__ import annotations

import re
from pathlib import Path

from test_roll_corrections import _roll

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")

SCREEN = """
const moves=[];globalThis.scrollBy=move=>moves.push(move);const find=document.querySelector;document.querySelector=key=>key===".app-header"?{getBoundingClientRect:()=>({top:0,bottom:80})}:find(key);
const at=(top,bottom)=>({getBoundingClientRect:()=>({top,bottom})}),roll=(marks)=>({querySelector:key=>marks[key]??null}),panel=at(400,660);
const after=(marks,narrow=true)=>{moves.length=0;globalThis.matchMedia=()=>({matches:narrow});R.clearOfPanel(roll(marks),panel);return moves.map(move=>move.top)};
"""


def test_what_is_chosen_is_moved_out_from_under_the_buttons() -> None:
    result = _roll(SCREEN + """
console.log(JSON.stringify({under:after({".is-chosen":at(500,506)}),behind:after({".is-chosen":at(60,66)}),seen:after({".is-chosen":at(200,206)}),
  cursor:after({".is-cursor":at(200,206),".is-chosen":at(500,506)}),place:after({".roll-place-mark":at(395,402)}),nothing:after({}),wide:after({".is-chosen":at(500,506)},false)}));
R.clearOfPanel(null,panel);R.clearOfPanel(roll({".is-chosen":at(500,506)}),null);
""")
    assert result["under"] == [506 - 388] and result["behind"] == [60 - 92]
    assert result["seen"] == result["cursor"] == result["nothing"] == result["wide"] == []
    assert result["place"] == [402 - 388]


def test_the_page_and_the_style_sheet_mean_the_same_screens() -> None:
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    query = re.search(r'PANEL_OVER_ROLL="([^"]+)"', script).group(1)
    block = CSS[CSS.index(f"@media {query} {{") :]
    assert "position: sticky; bottom: 0;" in block[: block.index("\n}\n")]
    # "hidden" alone would keep the panel at its place in the card.
    card = CSS[CSS.index("\n.job-card {") :]
    assert card[: card.index("}")].rstrip().split(";")[-2].strip() == "overflow: clip"


def test_play_and_delete_come_first_and_each_choice_can_be_ended() -> None:
    result = _roll("""
R.setJobs([job]);const panel=id=>{R.rollChoices.set("s",id);return R.renderRollPanel(job,song)};
console.log(JSON.stringify({sure:panel("low"),doubtful:panel("end")}));
""")
    for html in result.values():
        assert html.count('data-change="delete"') == 1 and html.count('data-action="roll-leave"') == 1
        assert html.index('data-change="delete"') < html.index('data-change="down"') < html.index("Choose more notes") < html.index(">Done<")
    assert "It is right" in result["doubtful"] and "It is right" not in result["sure"]
