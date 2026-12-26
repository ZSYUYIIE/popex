"""A link to a section of the start page opens at its heading (Cycle 257)."""

from __future__ import annotations

from pathlib import Path
import re

from test_frontend_score import _run_node

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app/static/app.js").read_text(encoding="utf-8")
HOLD = SOURCE[SOURCE.index("function holdLinkedSection(){") : SOURCE.index("holdLinkedSection();\n")]


def held(hash_: str, arrived: str = "navigate") -> dict:
    return _run_node(f"""
const jumps=[],ears=new Map();let resize=null,watching=null;
globalThis.location={{hash:{hash_!r}}};
Object.defineProperty(globalThis,"performance",{{configurable:true,value:{{getEntriesByType:()=>[{{type:{arrived!r}}}]}}}});
globalThis.ResizeObserver=class{{constructor(react){{resize=react}}observe(what){{watching=what}}disconnect(){{watching=null}}}};
globalThis.addEventListener=(kind,react)=>ears.set(kind,react);
document.body={{}};document.getElementById=id=>id==="library-title"?{{scrollIntoView:how=>jumps.push(how)}}:null;
{HOLD}
holdLinkedSection();
const started=watching===document.body;
if(resize){{resize();resize()}}
ears.get("wheel")?.();
console.log(JSON.stringify({{started,jumps,after:watching!==null,ears:[...ears.keys()].sort()}}));
""")


def test_a_linked_section_stays_in_place_until_somebody_scrolls() -> None:
    result = held("#library-title")
    assert result["started"] is True and result["after"] is False
    assert result["jumps"] == [{"behavior": "instant", "block": "start"}] * 2
    assert result["ears"] == ["keydown", "pointerdown", "touchstart", "wheel"]


def test_other_addresses_and_reloads_are_left_to_the_browser() -> None:
    for hash_, arrived in (("", "navigate"), ("#correct-0a1b-3", "navigate"), ("#nowhere", "navigate"), ("#library-title", "reload"), ("#library-title", "back_forward")):
        assert held(hash_, arrived)["started"] is False, (hash_, arrived)


def test_the_target_of_a_link_does_not_slide() -> None:
    css = (ROOT / "app/static/styles.css").read_text(encoding="utf-8")
    rule = re.search(r"\.js \.reveal:is\(:target, :has\(:target\)\) \{([^}]*)\}", css)
    assert rule and "transform: none" in rule[1] and "transition-property: opacity" in rule[1]
