"""The music is on the first screen, on a phone too (Cycle 141)."""

from __future__ import annotations

import json
from pathlib import Path
import re

from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_score_notation import notation_node

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "app" / "static" / "score-notation.css").read_text(encoding="utf-8")
PHONE = "global.matchMedia=query=>({matches:query.includes('max-width')});element('notation-paper').clientWidth=360;"
SCRIPT = (ROOT / "app" / "static" / "score-notation.js").read_text(encoding="utf-8")
PAGE = (ROOT / "app" / "templates" / "score-notation.html").read_text(encoding="utf-8")


def facts(phone: bool) -> dict:
    return notation_node('''
parts=[{id:"melody",name:"Melody"},{id:"drums",name:"Drums"}];
await t.open();
const seen=()=>({chosen:t.element("notation-chosen").textContent,caption:t.element("notation-rendered").textContent,plain:t.element("notation-rendered").dataset.plain,lines:t.element("notation-lines").textContent});
const first={...seen(),note:t.element("recording-identity").textContent,folded:t.element("notation-choices").open===false};
t.element("notation-part").value="drums";t.element("notation-through").value="1";t.element("notation-view").value="original";
await t.render({preventDefault(){}});
console.log(JSON.stringify({first,later:seen()}));
''', audio_setup=PHONE if phone else "")


def test_a_phone_folds_the_choices_into_one_line_that_names_them() -> None:
    result = facts(phone=True)
    assert result["first"]["folded"] is True
    assert result["first"]["chosen"].startswith("Full score")
    assert "drafted" not in result["first"]["note"] and "2 bars" in result["first"]["note"]
    assert result["first"]["plain"] == "true"  # the line above the music would only repeat this
    assert result["first"]["lines"] == "From the top: Melody, Drums."  # one tap away, since the staves carry no names
    assert result["later"]["chosen"] == "Drums, bars 1 to 1, original prediction"


def test_a_wide_screen_keeps_its_choices_open_and_its_words() -> None:
    result = facts(phone=False)
    assert result["first"]["folded"] is False
    assert "drafted" in result["first"]["note"]
    assert result["first"]["caption"] == "Full score, bars 1 to 2 of 2"


def test_every_choice_sits_in_the_folded_group_and_the_player_stays_short() -> None:
    group = PAGE[PAGE.index('id="notation-choices"') : PAGE.index("</details>")]
    for control in ("notation-part", "notation-instrument", "notation-zoom", "notation-view", "notation-from", "notation-through"):
        assert f'id="{control}"' in group
    assert 'aria-label="Play shown bars">Play <span class="notation-wide">shown bars</span>' in PAGE
    phone = CSS[CSS.index("@media (max-width: 1279px)") : CSS.index("@media (forced-colors")]  # with what a tablet has too
    assert ".notation-wide, .notation-full { display: none; }" in phone and '#notation-rendered[data-plain="true"] { display: none; }' in phone
    assert '#notation-rendered[data-plain="true"] { display: block;' in CSS[CSS.index("@media print") :]  # paper keeps its caption


def test_the_way_back_to_the_corrections_is_there_on_every_screen() -> None:
    assert len(re.findall(r'<a href="/#recordings" data-correct>Correct it in the review</a>', PAGE)) == 2
    # Above the music, or below it on a phone.
    assert PAGE.index("notation-draft") < PAGE.index('id="notation-paper"') < PAGE.index("notation-correct")


def test_the_review_says_only_what_the_card_does_not() -> None:
    html = _run_node(f"""
t.setDetail("s",{json.dumps(DETAIL)});
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]
    above = html[: html.index('class="score-more"')]
    assert "BPM" not in above and "<dt>" not in above and "Open notation" not in html and "Download" not in html


def test_a_newer_reason_for_an_old_score_is_not_called_a_changed_choice() -> None:
    result = _run_node(f"""
t.setDetail("s",{json.dumps(DETAIL)});
const show=reason=>t.renderScore({{id:"s",score:{{...{json.dumps(SUMMARY)},stale:true,staleReason:reason}}}});
console.log(JSON.stringify({{groove:show("groove-bars"),changed:show("evidence")}}));
""")
    assert "choices changed after it was built" not in result["groove"] and "drums that play more than a plain beat" in result["groove"]
    assert "choices changed after it was built" in result["changed"]


def test_a_laptop_leaves_the_music_the_room() -> None:
    """Controls lose words where a line is short, never their names (Cycle 147)."""
    narrow = CSS[CSS.index("@media (min-width: 761px) and (max-width: 1799px)") : CSS.index(".notation-more {")]
    assert ".notation-full, .notation-player audio { display: none; }" in narrow
    for name in ('id="notation-sound" aria-label="Hear"', 'id="notation-audio-repeat" type="checkbox" aria-label="Repeat shown bars"', 'aria-label="Play shown bars"'):
        assert name in PAGE
    # The note about the letters is read once; it stands below the music.
    assert PAGE.index('id="notation-paper"') < PAGE.index('id="notation-sections-note"')
    screen, printed = SCRIPT.split("function layOnPages(")
    assert "PageTopMargin = 1.5" in screen and "PageTopMargin = 1.5" not in printed  # paper has margins of its own
    # Paper stays white around the sheet, also with the dark page and background graphics on.
    paper = CSS[CSS.index("@media print") :]
    assert ":root, :root[data-theme], body.notation-page { background: white;" in paper and "color-scheme: light" in paper
