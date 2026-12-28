"""The card of a finished score opens with the score; making it again is one step back (Cycle 105)."""

from __future__ import annotations

import json
import re

from test_frontend_score import DETAIL, SUMMARY, _run_node

DONE = [
    {"key": "separate", "label": "Separating instruments", "outcome": "skipped", "note": "Not set up."},
    {"key": "score", "label": "Writing the score", "outcome": "ran"},
]
TONALITY = {"primaryCandidate": {"displayName": "D Dorian", "confidence": 0.62}, "keySignature": {"fifths": 0, "mode": "none"}}
URLS = {"musicxml": "/api/jobs/s/score/saved/download?format=musicxml", "midi": "/api/jobs/s/score/saved/download?format=midi"}


def card(*, score: dict | None = None, draft: dict | None = None, detail: dict | None = None, **job: object) -> str:
    record = {
        "id": "s", "status": "completed", "preparation": {"status": "completed"}, "analysis": {"status": "completed"},
        "score": {**SUMMARY, "available": True, "stale": False, "downloadUrls": URLS, **(score or {})},
        "draft": {
            "startUrl": "/api/jobs/s/draft", "canStart": True, "running": False,
            "progress": {"state": "completed", "step": None, "message": "The draft score is ready to review.", "steps": DONE},
            **(draft or {}),
        },
        **job,
    }
    shown = {**DETAIL, "tonality": TONALITY, **(detail or {})}
    return _run_node(f'''
t.setDetail("s",{json.dumps(shown)});
console.log(JSON.stringify({{html:t.renderJob({json.dumps(record)})}}));
''')["html"]


def panel(html: str) -> str:
    start = html.index('<section class="draft-panel')
    return html[start : html.index("</section>", start)]


def buttons(html: str) -> list[tuple[str, bool]]:
    """The draft panel's actions in order, and whether each is a quiet one."""
    return [
        (text, "secondary" in classes)
        for classes, text in re.findall(r'<(?:a|button)[^>]*class="((?:button-link|draft-button)[^"]*)"[^>]*>([^<]+)<', panel(html))
    ]


def test_a_finished_score_leads_with_its_notation_and_facts() -> None:
    html = card()
    assert buttons(html) == [
        ("Open notation", False), ("Download MusicXML", True), ("Download MIDI", True), ("Draft again", True),
    ]
    facts = re.findall(r"<dt>([^<]+)</dt><dd>([^<]+?)(?: <span>([^<]+)</span>)?</dd>", panel(html))
    assert facts == [
        ("Key", "D Dorian", "62% sure"), ("Tempo", "120 BPM", ""), ("Time signature", "4/4", "assumed"), ("Length", "2 bars", ""),
    ]
    assert 'aria-label="Job status"' not in html  # two boxes that only say Ready


def test_drafting_again_and_the_finished_steps_are_one_step_away() -> None:
    shown = panel(card())
    closed = shown[shown.index('<details class="draft-again"') :]
    assert "1 step finished, 1 skipped" in closed and " open" not in closed[: closed.index(">")]
    assert closed.count('class="draft-step ') == 2 and 'data-action="draft"' in closed
    assert "draft-step" not in shown[: shown.index("<details")]


def test_an_out_of_date_score_puts_drafting_again_first() -> None:
    html = card(score={"stale": True})
    assert buttons(html)[:2] == [("Draft again", False), ("Open notation", True)]
    assert "out of date" in panel(html) and "ready to review" not in panel(html)
    assert "draft-again" not in panel(html) and 'class="draft-step ' not in panel(html)


def test_a_running_or_failed_draft_shows_its_steps() -> None:
    running = card(draft={"running": True, "progress": {"state": "running", "step": "score", "message": "Writing the score…", "steps": DONE}})
    assert buttons(running) == [] and 'class="draft-step ' in panel(running) and "score-facts" not in running
    failed = card(draft={"progress": {"state": "failed", "step": None, "message": "A step did not finish.", "steps": DONE}})
    assert buttons(failed)[:2] == [("Draft again", False), ("Open notation", True)] and 'class="draft-step ' in panel(failed)


def test_separating_the_instruments_stays_in_sight_while_it_is_possible() -> None:
    shown = panel(card(separation={"status": "not_started", "runtime": {"state": "download_required"}}))
    assert "data-draft-consent" in shown and "<details" not in shown[shown.index('class="draft-again"') :]
    assert buttons(shown + "</section>")[0] == ("Open notation", False)


def test_facts_are_told_plainly_or_left_out() -> None:
    compound = {"timing": {"tempoBpm": 120.0, "beatsPerMeasure": 3, "compound": True, "meterSource": "musician"}}
    shown = panel(card(detail={**compound, "tonality": {"primaryCandidate": None}}))
    assert "80 BPM <span>dotted quarter</span>" in shown and "6/8 <span>your choice</span>" in shown
    assert "Not named <span>No scale stands out</span>" in shown
    hostile = {"primaryCandidate": {"displayName": "<img src=x>", "confidence": 2}}
    assert "<img" not in panel(card(detail={"tonality": hostile}))


def test_work_on_the_audio_shows_as_progress_not_as_boxes() -> None:
    working = card(analysis={"status": "processing"})
    assert "job-progress" in working and 'aria-label="Job status"' not in working
    assert "job-progress" not in card(score={"available": False, "status": "not_started"})


def test_a_focused_control_is_found_again_after_a_page_update() -> None:
    found = _run_node("""
const make=(tagName,dataset,rest={})=>({tagName,dataset,id:"",getAttribute:name=>name==="href"?rest.href||null:null,closest:()=>rest.details||null,...rest});
console.log(JSON.stringify([
  t.focusSelector(make("INPUT",{},{id:"tempo-s"})),
  t.focusSelector(make("SUMMARY",{},{details:{dataset:{openKey:"again-s"}}})),
  t.focusSelector(make("A",{},{href:"/jobs/s/notation"})),
  t.focusSelector(make("BUTTON",{action:"draft",jobId:"s"})),
  t.focusSelector(make("BUTTON",{focusKey:'a"b'})),
  t.focusSelector(make("DIV",{})), t.focusSelector(null),
]));
""")
    assert found == [
        '[id="tempo-s"]', 'details[data-open-key="again-s"] > summary', 'a[href="/jobs/s/notation"]',
        '[data-action="draft"][data-job-id="s"]', '[data-focus-key="a\\"b"]', "", "",
    ]


def test_a_draft_of_an_earlier_version_says_that_another_may_be_better() -> None:
    html = card(score={"olderVersion": True})
    assert '<span class="job-details-meta">PopEx has learned since this draft</span>' in html
    assert "An earlier version of PopEx wrote this draft." in panel(html)
    # A hint and no warning: the notation still comes first, and nothing is called out of date.
    assert buttons(html)[0] == ("Open notation", False) and "out of date" not in panel(html)
    assert "PopEx has learned" not in card()
    stale = card(score={"olderVersion": True, "stale": True, "staleReason": "evidence"})
    assert "PopEx has learned" not in stale and "This score is out of date." in panel(stale)


def test_a_count_that_may_be_wrong_is_checked_first() -> None:
    doubt = {"checkCountFirst": True}
    shown = panel(card(detail=doubt))
    assert "Check the count first." in shown
    assert re.search(r'data-action="check-count" data-job-id="s"[^>]*>Hear the count<', shown)
    assert buttons(card(detail=doubt))[0] == ("Open notation", False)
    assert "Check the count first" not in card()
    # Whoever has corrected or checked something has heard the song, and an old score is drafted again first.
    corrected = {"corrections": {"activeCount": 1, "review": {"checkedBars": []}}}
    checked = {"corrections": {"activeCount": 0, "review": {"checkedBars": [3]}}}
    assert not [state for state in (corrected, checked) if "Check the count first" in card(detail={**doubt, **state})]
    assert "Check the count first" not in card(score={"stale": True, "staleReason": "evidence"}, detail=doubt)


def test_a_count_that_was_heard_and_is_right_is_not_asked_about_again() -> None:
    result = _run_node("""
const kept={};globalThis.localStorage={getItem:key=>kept[key]??null,setItem:(key,value)=>{kept[key]=value}};
t.setDetail("s",{createdAt:"one",checkCountFirst:true});const asked=renderCountDoubt({id:"s"});
sayCountIsRight("s");const heard=renderCountDoubt({id:"s"});
t.setDetail("s",{createdAt:"two",checkCountFirst:true});
console.log(JSON.stringify({asked,heard,kept,next:renderCountDoubt({id:"s"})}));
""")
    assert 'data-action="count-is-right" data-job-id="s">The count is right<' in result["asked"]
    assert result["heard"] == "" and result["kept"] == {"popex-count-right-s": "one"}
    assert "Check the count first." in result["next"]  # a new draft can count the song another way


def test_which_counts_may_be_wrong() -> None:
    from app.main import _count_may_be_wrong

    def score(mode: str = "following", source: str = "none") -> dict:
        return {"timing": {"beatGrid": {"mode": mode, "barPhaseSource": source}}}

    assert _count_may_be_wrong(score(), {}) is True
    assert not _count_may_be_wrong(score("steady"), {}) and not _count_may_be_wrong(score(source="drums-and-harmony"), {})
    assert not _count_may_be_wrong({"timing": {"beatGrid": None}}, {})
    # Who has set something about the count has heard it.
    assert _count_may_be_wrong(score(), {"score_tempo_request": 90}) is False
    assert _count_may_be_wrong(score(), {"score_meter_request": "3/4"}) is False
