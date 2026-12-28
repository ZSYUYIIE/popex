"""How the song is counted: heard first, then mended by what sounds wrong (Cycle 145)."""

from __future__ import annotations

import json
import re

from test_frontend_score import DETAIL, SUMMARY, _run_node

SETTINGS = "/api/jobs/done/score/"
CHOICES = {
    "tempoChoice": {"tempo": None, "settingsUrl": SETTINGS + "tempo"},
    "meterChoice": {"meter": "auto", "settingsUrl": SETTINGS + "meter"},
    "barLineChoice": {"moves": [1, 2, 3], "set": False, "settingsUrl": SETTINGS + "bar-lines"},
    "shortBarChoice": {"beats": [1, 2, 3], "bars": [], "set": False, "settingsUrl": SETTINGS + "short-bars"},
}


def _group(files: list[dict], changes: dict | None = None) -> str:
    measures = [{**measure, "startSeconds": index * 2.0, "endSeconds": index * 2.0 + 2} for index, measure in enumerate(DETAIL["measures"])]
    score = {**SUMMARY, **CHOICES, **(changes or {})}
    html = _run_node(f"""
t.setDetail("done",{json.dumps({**DETAIL, "measures": measures})});
console.log(JSON.stringify({{html:t.renderScore({{id:"done",files:{json.dumps(files)},score:{json.dumps(score)}}})}}));
""")["html"]
    return html[html.index('class="count-choices"'):]


RECORDING = [{"kind": "analysis", "preview_url": "/api/files/x/preview"}]


def test_the_count_is_heard_where_it_is_mended() -> None:
    html = _group(RECORDING)
    button = re.search(r"<button[^>]*data-source=\"count\"[^>]*>([^<]*)</button>", html)
    assert button and button[1] == "Hear the count"
    # From the first bar shown to the end, so a count that drifts off is heard too.
    assert 'data-start="0"' in button[0] and 'data-end="4"' in button[0]
    assert html.index("Hear the count") < html.index("count-line")
    # Without the recording there is nothing to click over.
    assert "Hear the count" not in _group([])


def test_each_line_says_what_sounds_wrong() -> None:
    html = _group(RECORDING)
    lines = re.findall(r'<details class="count-line"([^>]*)><summary><span class="count-name"><strong>([^<]*)</strong> <span class="detail-note">([^<]*)</span></span>(.*?)</summary>', html)
    assert [(name, sign) for _open, name, sign, _state in lines] == [
        ("Tempo", "The clicks are too fast or too slow"),
        ("Time signature", "The bars are too long or too short"),
        ("Bar lines", "The higher click is not on beat 1"),
        ("A shorter bar", "Right in one part of the song, off in the rest"),
    ]
    assert not [state for *_rest, state in lines if state]
    # They stay as the musician left them when the page is drawn again.
    assert all("data-open-key" in attributes and " open" not in attributes for attributes, *_rest in lines)


def test_a_choice_is_seen_without_opening_its_line() -> None:
    html = _group(RECORDING, {
        "tempoChoice": {"tempo": 99, "settingsUrl": SETTINGS + "tempo"},
        "meterChoice": {"meter": "3/4", "settingsUrl": SETTINGS + "meter"},
        "barLineChoice": {"moves": [1, 2], "set": True, "settingsUrl": SETTINGS + "bar-lines"},
        "shortBarChoice": {"beats": [1, 2], "bars": [{"seconds": 2.0, "beats": 2}], "set": True, "settingsUrl": SETTINGS + "short-bars"},
    })
    assert re.findall(r'class="count-state">([^<]*)<', html) == ["You set 99", "You chose 3/4", "You moved them", "You set 1 shorter bar"]
