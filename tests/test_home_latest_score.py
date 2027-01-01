"""The start page is the list of recordings."""

from __future__ import annotations

from pathlib import Path

from app.library import version_summary

from test_frontend_score import _run_node

ROOT = Path(__file__).resolve().parents[1]


def test_without_recordings_the_page_leads_to_adding_one() -> None:
    html = _run_node('renderJobs([]);console.log(JSON.stringify({html:t.getElement("#jobs").innerHTML}));')["html"]
    assert 'href="#add">Add recording</a>' in html


def test_the_page_is_lists_and_the_form_waits_in_a_dialog() -> None:
    page = (ROOT / "app" / "templates" / "index.html").read_text(encoding="utf-8")
    main = page[page.index("<main") : page.index("</main>")]
    assert [main.count(f'id="{name}"') for name in ("recordings", "songs", "jobs", "library")] == [1] * 4 and "media-file" not in main
    dialog = page[page.index('<dialog id="add"') :]
    assert 'id="media-file"' in dialog and 'id="video-url"' in dialog and dialog.index('id="media-file"') < dialog.index('id="video-url"')


def test_phones_keep_the_links_of_the_page() -> None:
    css = (ROOT / "app" / "static" / "styles.css").read_text(encoding="utf-8")
    assert ".site-nav { order: 3; margin: 0; min-height: 44px; }" in css and ".site-nav { display: none" not in css


def test_versions_count_every_chord_they_show() -> None:
    measures = [
        {"chordSymbol": "C", "chordChanges": []},
        {"chordSymbol": None, "chordChanges": [{"beat": 0.0, "symbol": "Am"}, {"beat": 2.0, "symbol": "C"}]},
        {"chordSymbol": None, "chordChanges": []},
    ]
    summary = version_summary({"id": "a"}, {"measures": measures, "counts": {"measures": 3, "chordSymbols": 1}}, stale=False, corrections_active=0)
    assert summary["score"]["chordSymbols"] == 3 and summary["score"]["chordsUsed"] == ["C", "Am"]
