"""The piano roll can be used without seeing it: what is chosen is spoken (Cycle 278)."""

from __future__ import annotations

import re
from pathlib import Path

from test_roll_corrections import _roll

APP = Path(__file__).resolve().parents[1] / "app"
# The panel of the page, with the line about what is chosen, as text.
PANEL = """
const voice=t.getElement("#roll-voice");
document.getElementById=()=>({querySelector:()=>({textContent:(R.renderRollPanel(job,song).match(/<p class="roll-chosen">(.*?)<\\/p>/)?.[1]||"").replace(/<[^>]+>/g,"")})});
const said=()=>{R.sayChoice("s");return voice.textContent};
"""


def test_what_is_chosen_is_said() -> None:
    result = _roll(PANEL + """
const nothing=said();R.rollChoices.set("s","high");const walked=said();R.rollChoices.set("s","end");const doubtful=said();
R.rollChoices.delete("s");R.rollPlaces.set("s",{measureIndex:1,beat:1,midi:63,line:"mix_chords",durationBeats:1});const missing=said();
console.log(JSON.stringify({nothing,walked,doubtful,missing}));
""")
    assert result["nothing"] == "Nothing chosen."
    assert result["walked"] == "E4, bar 1, beat 1, 1 beat, accompaniment"
    assert result["doubtful"].startswith("G4, bar 2, beat 4.75, 0.5 beats, melody, doubtful")
    assert re.fullmatch(r"(E flat|D sharp) 4 missing at bar 2, beat 2\?", result["missing"])


def test_flats_and_sharps_are_words() -> None:
    result = _roll("""
console.log(JSON.stringify(["B♭3 bar 1","F♯4 · bass","E♭m7 bar 2","C♯dim then B♭sus4","G/B♭ bar 3","C7♭9 bar 4","Bass drum bar 1","Beat 2","Abc","A bar 1"].map(R.spoken)));
""")
    assert result == [
        "B flat 3, bar 1", "F sharp 4, bass", "E flat m7, bar 2", "C sharp dim then B flat sus4", "G/B flat, bar 3", "C7 flat 9, bar 4",
        "Bass drum, bar 1", "Beat 2", "Abc", "A, bar 1",
    ]


def test_the_arrow_keys_speak_at_both_ends_too() -> None:
    result = _roll("""
const voice=t.getElement("#roll-voice"),target={dataset:{jobId:"s"},classList:{contains:name=>name==="roll-scroll"}};R.setJobs([job]);
const press=(chosen,key)=>{R.rollChoices.set("s",chosen);voice.textContent="";R.keyRoll({key,target,preventDefault(){}});return voice.textContent};
console.log(JSON.stringify({first:press("high","ArrowLeft"),last:press("end","ArrowRight")}));
""")
    assert result == {"first": "This is the first note.", "last": "This is the last note."}


def test_the_place_that_speaks_is_always_there() -> None:
    page = (APP / "templates/index.html").read_text(encoding="utf-8")
    assert page.count('<p id="roll-voice" class="visually-hidden" role="status" aria-live="polite"></p>') == 1
    # A place that speaks and is drawn anew with its text says nothing, or everything twice.
    assert 'class="roll-chosen" role=' not in (APP / "static/app.js").read_text(encoding="utf-8")


def test_nothing_is_called_wrong_or_plus_before_it_is_used() -> None:
    page = (APP / "templates/index.html").read_text(encoding="utf-8")
    assert "required" not in re.search(r'<input id="media-file"[^>]*>', page).group(0)
    styles = (APP / "static/styles.css").read_text(encoding="utf-8")
    signs = re.findall(r'content: "([+−])";( content: "\1" / "";)?', styles)
    assert len(signs) >= 5 and all(silent for _sign, silent in signs)


def test_a_contrast_theme_does_not_take_the_ground_from_under_the_roll() -> None:
    styles = (APP / "static/styles.css").read_text(encoding="utf-8")
    forced = styles[styles.index("@media (forced-colors: active) {"):]
    rule = forced[forced.index(".roll-canvas, .roll-legend {"):]
    rule = rule[:rule.index("}")]
    assert "forced-color-adjust: none" in rule and "background: var(--bg-raised)" in rule
