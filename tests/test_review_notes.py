"""Review notes speak to a musician, and what is true of every draft stands apart (Cycle 112)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.review_notes import counted, of_every_draft, to_act_on
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import make_settings
from test_score_corrections import build, client_for, saved
from test_score_percussion import create_drum_job
from test_score_tablature import create_stem_job

PIPELINE_WORDS = re.compile(
    r"\(s\)|quantiz|harmonic window|interpretation|notated measure|note model|percussion hit|evidence|candidate|confidence below", re.I
)


def test_numbers_and_nouns_agree() -> None:
    assert counted(1, "note") == "1 note" and counted(3, "note") == "3 notes" and counted(0, "bar") == "0 bars"
    assert counted(1, "note is", "notes are") == "1 note is" and counted(2, "note is", "notes are") == "2 notes are"


def test_notes_of_every_draft_are_known_in_new_and_old_words() -> None:
    song = ["In 3 places no chord was clear enough to name.", "The key is probably D Dorian (62% sure); the key signature follows it."]
    every = [
        "Tablature positions are suggestions in standard tuning; check held notes, techniques and other fingerings.",
        "465 of 467 note(s) carry an editable-interpretation part label; MIDI and MusicXML parts follow the separated source lines, not these labels.",
        "Chord symbols were placed in 22 of 24 measure(s); they are candidates to review, not confirmed harmony.",
        "There is no separated bass stem, so bass tablature fingers the full-mix lowest line; low chord notes may appear in it.",
    ]
    assert of_every_draft([song[0], every[0], song[1], *every[1:]]) == every


def test_what_changes_the_whole_draft_comes_first() -> None:
    tuning = "5 bass notes lie outside the range. In Drop D (D A D G) all of them would have one; choose it under Tablature."
    beat = "The first beat of the bar could not be confirmed. If beat 1 is in the wrong place, move the bar lines and draft again."
    tempo = "The beat was first followed at 90 per minute. Set the tempo if you count it differently."
    twice = "The beat was first counted twice as fast (124 per minute); set the tempo if you count them as beats."
    old = "This score was built before seventh chords could be heard; draft it again to name them."
    answer = "You chose 100 beats per minute, but the drums play 84."
    doubt = "440 notes are doubtful: heard, but perhaps an overtone or another instrument."
    length = "The bar length comes from where kick drum, snare and bass notes repeat; check that bars group the beats the way you count them."
    notes = [length, doubt, twice, tuning, beat, tempo, old, answer]  # `twice` says nothing about whether the tempo is right
    short = "Bar 9 has 2 beats. To move or remove it, see A shorter bar under How the song is counted."
    assert to_act_on([*notes, short]) == [answer, old, beat, tempo, short, tuning]
    assert of_every_draft(notes) == [length]  # said of every song with drums, so it does not stand in the way


def test_one_and_many_are_sorted_alike() -> None:
    one = [
        "1 note was heard in two pieces and is written as one held note.",
        "1 drum hit falls on the same written place as another hit of the same drum and is not written twice.",
        "1 sound in the accompaniment is probably an overtone or an echo of other notes, and is left out of the score.",
        "1 faint, short note in the accompaniment starts with a drum hit and is probably the drum itself; the notation leaves such notes out.",
        "1 faint, very high note in the accompaniment is probably an overtone of other notes; the notation leaves such notes out.",
    ]
    many = [
        "4 notes were heard in two pieces and are written as one held note.",
        "4 drum hits fall on the same written place as another hit of the same drum and are not written twice.",
        "4 sounds in the accompaniment are probably overtones or echoes of other notes, and are left out of the score.",
        "4 faint, short notes in the accompaniment start with drum hits and are probably the drum itself; the notation leaves such notes out.",
        "4 faint, very high notes in the accompaniment are probably overtones of other notes; the notation leaves such notes out.",
    ]
    assert of_every_draft(one) == one and of_every_draft(many) == many


def test_a_drafted_score_carries_no_pipeline_words(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    for create in (create_drum_job, create_stem_job):
        job_id = create(settings)
        with client_for(settings) as client:
            build(client, job_id)
            details = saved(client, job_id)
        assert details["warnings"]
        assert [note for note in details["warnings"] if PIPELINE_WORDS.search(note)] == []
        assert details["everyDraftNotes"] == of_every_draft(details["warnings"])
        assert details["notesToActOn"] == to_act_on(details["warnings"])
        assert 0 < len(details["everyDraftNotes"]) < len(details["warnings"])


def _panel(notes: list[str], every: list[str]) -> str:
    detail = {**DETAIL, "warnings": notes, "everyDraftNotes": every}
    html = _run_node(f"""
t.setDetail("s",{json.dumps(detail)});
console.log(JSON.stringify({{html:t.renderScore({{id:"s",score:{json.dumps(SUMMARY)}}})}}));
""")["html"]
    return html[html.index("Review notes") :]


def test_the_page_lists_this_song_first_and_every_draft_apart() -> None:
    song, every = [f"Fact {number} of this song." for number in range(16)], ["General one.", "General <two>."]
    panel = _panel([every[0], *song, every[1]], every)
    apart = panel[panel.index("True of every draft") :]
    assert "General one." in apart and "General &lt;two&gt;." in apart and "Fact" not in apart[: apart.index("</details>")]
    before = panel[: panel.index("True of every draft")]
    assert all(fact in before for fact in song) and "Show 13 more" in before  # none is cut off
    assert "General" not in before


def test_a_song_without_notes_of_its_own_says_so() -> None:
    panel = _panel(["General one."], ["General one."])
    assert "Nothing special about this song." in panel and "True of every draft" in panel


def test_a_share_reads_as_a_sentence() -> None:
    from app.review_notes import share

    assert [share(number, 7, "bar") for number in (0, 1, 3)] == ["no bar has", "1 of 7 bars has", "3 of 7 bars have"]
    assert share(0, 1, "bar") == "no bar has" and share(1, 1, "note") == "1 of 1 note has"


def test_no_sentence_leaves_the_plural_to_the_reader() -> None:
    from pathlib import Path

    app = Path(__file__).resolve().parents[1] / "app"
    for name in ("score_pipeline.py", "harmony_inference.py", "static/app.js"):
        assert not [line for line in (app / name).read_text(encoding="utf-8").splitlines() if "note(s)" in line or "event(s)" in line], name
