"""What a button says on the page is part of the name it is called by (Cycle 226, WCAG 2.5.3 Label in Name)."""

from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import re

import pytest

from test_check_doubtful import DOUBTS
from test_frontend_score import SECTIONS, _run_node
from test_hear_the_count import CHOICES, RECORDING, SETTINGS, _group
from test_roll_corrections import _roll
from test_score_corrections import EDIT_DETAIL, EDIT_JOB

TEMPLATES = Path(__file__).resolve().parents[1] / "app" / "templates"
VOID = {"input", "br", "img", "meta", "link", "hr", "source", "wbr"}


class Named(HTMLParser):
    """Collect what is seen and what is said of everything that can be pressed or chosen from."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[dict] = []
        self.labels: dict[str, str] = {}
        self.found: list[tuple[str, str, str | None]] = []

    def handle_starttag(self, tag, attrs):
        own = dict(attrs)
        hidden = own.get("aria-hidden") == "true" or "visually-hidden" in (own.get("class") or "") or tag == "option"
        item = {"tag": tag, "attrs": own, "text": "", "hidden": hidden}
        if tag == "input":
            self.found.append((tag, "", own.get("aria-label")))
        if tag not in VOID:
            self.open.append(item)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_data(self, data):
        if not any(item["hidden"] for item in self.open):
            for item in self.open:
                item["text"] += data

    def handle_endtag(self, tag):
        while self.open:
            item = self.open.pop()
            if item["tag"] in {"button", "a", "summary"}:
                self.found.append((item["tag"], item["text"], item["attrs"].get("aria-label")))
            elif item["tag"] == "label" and item["attrs"].get("for"):
                self.labels[item["attrs"]["for"]] = item["text"]
            elif item["tag"] == "select":
                self.found.append((item["tag"], self.labels.get(item["attrs"].get("id") or "", ""), item["attrs"].get("aria-label")))
            if item["tag"] == tag:
                return


def words(text: str) -> str:
    return " ".join(re.sub(r"[^\w#♯♭+−]+", " ", text.lower()).split())


def misnamed(html: str) -> list[tuple[str, str, str | None]]:
    page = Named()
    page.feed(html)
    assert page.found
    return [
        item for item in page.found
        if item[2] is not None and words(item[1]) and f" {words(item[1])} " not in f" {words(item[2])} "
    ]


def test_the_check_finds_a_name_that_leaves_out_the_label() -> None:
    assert misnamed('<button aria-label="Play from this bar on">From here</button>')
    assert misnamed('<label for="a">Notes from</label><select id="a" aria-label="Bass tablature"><option>Bass</option></select>')
    assert not misnamed('<button aria-label="Play bar 3">Play</button><button>Undo</button><button aria-label="Close"><span aria-hidden="true">x</span></button>')


@pytest.mark.parametrize("name", ["index.html", "score-notation.html"])
def test_the_pages_themselves(name: str) -> None:
    assert misnamed((TEMPLATES / name).read_text(encoding="utf-8")) == []


def test_a_recording_with_its_table_open() -> None:
    page = _run_node(f"""
t.setDetail("edit", {json.dumps(EDIT_DETAIL)});
const toggle={{dataset:{{action:"score-edit-toggle",jobId:"edit",focusKey:"x"}},closest:()=>toggle}};
t.renderScore({json.dumps(EDIT_JOB)});await t.getListener("#jobs","click")({{target:{{closest:()=>toggle}}}});
console.log(JSON.stringify({{html:t.renderScore({json.dumps(EDIT_JOB)})}}));
""")["html"]
    assert "lower B1 by a semitone" in page and misnamed(page) == []


def test_shorter_bars_and_tablature_choices() -> None:
    page = _group(RECORDING, {
        "shortBarChoice": {**CHOICES["shortBarChoice"], "bars": [{"seconds": 2.0, "beats": 2}], "set": True},
        "tablature": {"settingsUrl": SETTINGS + "tablature", "request": {}},
    })
    assert "all its beats back" in page and "for the bass tablature" in page and misnamed(page) == []


def test_the_panel_under_the_piano_roll() -> None:
    panels = _roll(DOUBTS + """
at(null);const none=R.renderRollPanel(job,song);at("low");const sure=R.renderRollPanel(job,song);at("high");const asked=R.renderRollPanel(job,song);
console.log(JSON.stringify([none,sure,asked]));
""")
    assert "It is right, " in panels[2]
    assert [misnamed(panel) for panel in panels] == [[], [], []]


def test_the_sections_of_a_song() -> None:
    named = json.loads(json.dumps(SECTIONS))
    named["sections"][1]["name"] = "Verse"
    page = _run_node(f"""
t.setDetail("done",{{sections:{json.dumps(named)}}});
console.log(JSON.stringify({{html:t.renderSectionStrip({{id:"done"}})}}));
""")["html"]
    assert ">Verse</span>" in page and misnamed(page) == []
