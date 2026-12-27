"""Every bar of a song can be reviewed, a part at a time (Cycle 115)."""

from __future__ import annotations

import json

import pytest

from test_frontend_score import DETAIL, SUMMARY, _run_node


def bars(count: int, **extra):
    """A saved score with one note in every bar, C4 upward."""
    measures = [
        {
            "measureIndex": index, "startSeconds": 2.0 * index, "endSeconds": 2.0 * index + 2, "chordSymbol": "C", "chordChanges": [],
            "harmony": [], "percussionHits": [],
            "notes": [{"id": f"n{index}", "midiNote": 60 + index % 12, "noteName": f"N{index + 1}", "quantizedBeat": 4.0 * index,
                       "quantizedEndBeat": 4.0 * index + 1, "quantizedDurationBeats": 1.0, "confidence": 0.9, "sourceKind": "vocals",
                       "partId": None, "tab": None}],
        }
        for index in range(count)
    ]
    return {**DETAIL, "timing": {**DETAIL["timing"], "beatsPerMeasure": 4}, "measures": measures, **extra}


def sections(*lengths):
    items, start = [], 0
    for index, length in enumerate(lengths):
        items.append({"label": "ABC"[index % 3], "startMeasure": start, "endMeasure": start + length, "startSeconds": 2.0 * start})
        start += length
    return {"sections": items}


def run(detail, body: str):
    return _run_node(
        f"""
t.setDetail("done", {json.dumps(detail)});
const job={{id:"done",score:{json.dumps(SUMMARY)}}}, show=()=>t.renderScore(job);
const button=(action,bar)=>({{dataset:{{action,bar,jobId:"done",focusKey:"k"}},getAttribute:()=>null,closest(selector){{return selector==="button[data-action]"?this:null}}}});
const later=bar=>t.getListener("#jobs","click")({{target:button("show-bars",String(bar))}});
const choose=bar=>t.getListener("#jobs","change")({{target:{{value:String(bar),dataset:{{action:"show-bars",jobId:"done",focusKey:"k"}},closest(selector){{return selector==="select[data-action]"?this:null}}}}}});
{body}
"""
    )


def rows(html: str) -> list[int]:
    return [int(part.split("<")[0].split('"')[0]) for part in html.split('<th scope="row" role="rowheader">')[1:]]


def test_a_song_without_sections_is_shown_in_pages_of_sixteen_bars() -> None:
    result = run(bars(100), "const first=show();await later(96);console.log(JSON.stringify({first,last:show()}));")
    assert rows(result["first"]) == list(range(1, 17))
    assert '<option value="0" selected>Bars 1 to 16</option>' in result["first"] and '<option value="96">Bars 97 to 100</option>' in result["first"]
    assert rows(result["last"]) == [97, 98, 99, 100]
    assert "N97" in result["last"] and "Bar by bar · bars 97 to 100 of 100" in result["last"]
    assert 'data-bar="80" aria-label="Earlier bars: Bars 81 to 96"' in result["last"]
    assert 'aria-disabled="true" aria-label="Later bars: none"' in result["last"]
    assert 'href="/jobs/done/notation?bars=97-100"' in result["last"]


def test_the_piano_roll_shows_the_same_bars() -> None:
    html = run(bars(100), "await later(80);console.log(JSON.stringify({html:show()}));")["html"]
    assert 'aria-label="Piano roll of bars 81 to 96: 16 notes (Lead vocal)."' in html
    assert "Bars <strong>81-96</strong>" in html
    assert 'data-bar-starts="0,4,8,' in html and 'data-bar-lines="160.000,162.000,' in html
    assert ">81</text>" in html and ">80</text>" not in html
    assert html.index("bar-window") < html.index("score-roll") < html.index("score-measures")


def test_sections_are_the_pages_when_they_cover_the_song() -> None:
    detail = bars(70, sections=sections(10, 20, 40))
    detail["sections"]["sections"][1]["name"] = "Chorus"
    html = run(detail, "await choose(30);console.log(JSON.stringify({html:show()}));")["html"]
    options = [part.split("</option>")[0].split(">")[1] for part in html.split('data-action="show-bars"')[1].split("</select>")[0].split("<option ")[1:]]
    # A long section is split between phrases of four bars.
    assert options == ["Bars 1 to 10 · A", "Bars 11 to 30 · Chorus", "Bars 31 to 50 · C", "Bars 51 to 70 · C"]
    assert rows(html) == list(range(31, 51))


@pytest.mark.parametrize("lengths", [(10, 20), (80,), ()])
def test_sections_that_do_not_fit_the_bars_are_not_used(lengths) -> None:
    html = run(bars(70, sections=sections(*lengths)), "console.log(JSON.stringify({html:show()}));")["html"]
    assert rows(html) == list(range(1, 17))


@pytest.mark.parametrize("count", [1, 24])
def test_a_short_song_is_shown_whole(count: int) -> None:
    html = run(bars(count), "console.log(JSON.stringify({html:show()}));")["html"]
    assert rows(html) == list(range(1, count + 1)) and "bar-window" not in html


@pytest.mark.parametrize("count", [25, 57, 71, 97, 130, 300])
def test_every_bar_is_on_exactly_one_page(count: int) -> None:
    result = run(
        bars(count, sections=sections(count)),
        "const pages=[];let bar=0;for(;;){pages.push([...show().matchAll(/<th scope=\"row\" role=\"rowheader\">(\\d+)/g)].map(x=>Number(x[1])));"
        "const next=pages.at(-1).at(-1);if(next>=" + str(count) + ")break;await choose(next)}console.log(JSON.stringify({pages}));",
    )["pages"]
    assert [bar for page in result for bar in page] == list(range(1, count + 1))
    assert max(len(page) for page in result) <= 24


def test_the_place_is_kept_after_a_correction_and_when_the_score_gets_shorter() -> None:
    result = run(
        bars(100),
        f"await later(48);const kept=show();t.setDetail('done',{json.dumps(bars(40))});console.log(JSON.stringify({{kept,shorter:show()}}));",
    )
    assert rows(result["kept"]) == list(range(49, 65)) == rows(result["kept"])
    assert rows(result["shorter"])[0] == 1
