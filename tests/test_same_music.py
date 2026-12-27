"""A chord is corrected wherever the same music comes again (Cycle 312)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.same_music import MOST_OFFERED, bars_with_the_same_chords
from app.score_corrections import CorrectionError, copied_chords, new_operation, new_step, steps, validate_log
from app.transcription_events import write_raw_transcription
from test_frontend_score import DETAIL, SUMMARY, _run_node
from test_harmony_api import create_job, make_settings, raw_payload

# Eight bars that differ from each other: the lowest note of a chord, and a tune over it.
VERSE = ((48, (76, 79)), (45, (72, 76)), (53, (77, 81)), (43, (74, 71)), (50, (74, 77)), (52, (71, 79)), (46, (77, 74)), (44, (75, 72)))
CHORDS = ("C", "Am", "F", "G", "Dm", "Em", "Bb", "Ab")


def bar(index: int, root: int, tune: tuple[int, int], chord: str | None, **more) -> dict:
    note = lambda midi, line, beat, length: {"midiNote": midi, "sourceKind": line, "quantizedBeat": 4 * index + beat, "quantizedDurationBeats": length}  # noqa: E731
    notes = [note(root, "mix_bass", 0, 4), note(root + 12, "mix_chords", 0, 4), note(root + 19, "mix_chords", 0, 4)]
    return {"measureIndex": index, "notes": notes + [note(midi, "mix_melody", 2 * at, 2) for at, midi in enumerate(tune)], "chordSymbol": chord, "chordChanges": [], **more}


def song(times: int = 3) -> dict:
    verse = [(root, tune, chord) for (root, tune), chord in zip(VERSE, CHORDS)]
    return {"timing": {"beatsPerMeasure": 4}, "measures": [bar(index, *item) for index, item in enumerate(verse * times)]}


def test_the_same_bar_of_every_verse_is_found() -> None:
    assert bars_with_the_same_chords(song(), 2) == [10, 18]
    assert bars_with_the_same_chords(song(), 10) == [2, 18]
    # The first and the last bar have a passage on one side only.
    assert bars_with_the_same_chords(song(), 0) == [8, 16] and bars_with_the_same_chords(song(), 23) == [7, 15]


def test_bars_the_musician_has_seen_to_are_left_out() -> None:
    assert bars_with_the_same_chords(song(), 2, but={10}) == [18]


def test_a_bar_with_another_chord_is_not_offered() -> None:
    document = song()
    document["measures"][10]["chordSymbol"] = "Fm"
    assert bars_with_the_same_chords(document, 2) == [18]


def test_the_same_chord_over_other_music_is_not_offered() -> None:
    document = song()
    document["measures"][10] = bar(10, 42, (70, 73), "F")
    assert bars_with_the_same_chords(document, 2) == [18]


def test_a_bar_alone_among_other_music_is_not_offered() -> None:
    document = song(1)
    others = [bar(8 + at, 41 + 2 * at, (61 + 5 * at % 12, 66 + 3 * at % 12), "N") for at in range(9)]
    others[4] = bar(12, *VERSE[2], "F")
    document["measures"] += others
    assert bars_with_the_same_chords(document, 2) == []


def test_a_shorter_bar_has_other_beats() -> None:
    document = song()
    document["measures"][10]["beats"] = 2
    assert bars_with_the_same_chords(document, 2) == [18]


def test_silence_is_no_music_that_comes_again() -> None:
    document = song()
    for index in (2, 10, 18):
        document["measures"][index]["notes"] = []
    assert bars_with_the_same_chords(document, 2) == []


def test_two_chords_in_a_bar_are_compared_together() -> None:
    document = song()
    for index in (2, 10):
        document["measures"][index].update(chordSymbol=None, chordChanges=[{"beat": 0.0, "symbol": "F"}, {"beat": 2.0, "symbol": "C"}])
    assert bars_with_the_same_chords(document, 2) == [10]


def test_a_song_of_one_bar_gives_no_endless_list() -> None:
    document = song(1)
    document["measures"] = [bar(index, *VERSE[0], "C") for index in range(400)]
    found = bars_with_the_same_chords(document, 3)
    assert len(found) == MOST_OFFERED and found == sorted(found) and 3 not in found


def test_steps_are_counted_by_press() -> None:
    first, second = (new_operation({"op": "confirm_chords", "target": {"measureIndex": at}}) for at in (0, 1))
    several = new_step({"op": "confirm_chords", "target": {"measureIndex": at}} for at in (2, 3, 4))
    more = new_step({"op": "confirm_chords", "target": {"measureIndex": at}} for at in (5, 6))
    assert steps([first, second, *several, *more]) == [1, 1, 3, 2] and steps([]) == []
    log = {"schemaVersion": 3, "revision": 1, "operations": [first, *several], "redo": more}
    assert validate_log(log) == log
    assert validate_log({**log, "schemaVersion": 2, "operations": [first], "redo": []})["schemaVersion"] == 3
    with pytest.raises(CorrectionError, match="step"):
        validate_log({**log, "operations": [{**first, "step": "one"}]})


def test_the_chords_of_a_bar_are_copied_as_they_are_written() -> None:
    two = [{"beat": 0.0, "symbol": "F"}, {"beat": 2.0, "symbol": "C"}]
    assert copied_chords({"chordSymbol": None, "chordChanges": two}, 9) == {"op": "set_bar_chords", "target": {"measureIndex": 9}, "chords": two}
    assert copied_chords({"chordSymbol": "F", "chordChanges": []}, 9)["symbol"] == "F"
    assert copied_chords({"chordSymbol": None}, 9) == {"op": "set_chord", "target": {"measureIndex": 9}, "symbol": None}


# ---- Through the API ----


def recorded_song(settings) -> str:
    """The eight bars twice, one beat a second, as a transcription has them."""
    job_id, events = create_job(settings), []
    for index, (root, tune) in enumerate(VERSE * 2):
        for midi, start, end in ((root, 0, 3.9), (root + 12, 0, 3.9), (root + 19, 0, 3.9), (tune[0], 0, 1.9), (tune[1], 2, 3.9)):
            events.append({
                "id": f"n_{len(events)}", "sourceKind": "full_mix", "startSeconds": 4.0 * index + start, "endSeconds": 4.0 * index + end,
                "midiNote": midi, "midiPitch": float(midi), "frequencyHz": 440.0 * 2 ** ((midi - 69) / 12), "noteName": "X",
                "confidence": 0.9, "warnings": [],
            })  # fmt: skip
    payload = {**raw_payload(), "pitchedNoteEvents": events}
    payload["alignmentCandidates"] = [
        {"eventId": event["id"], "eventType": "pitched", "rawTimeSeconds": event["startSeconds"], "confidence": 0.0} for event in events
    ]
    write_raw_transcription(job_id, settings, payload)
    db.update_job(settings.database_path, job_id, pitched_event_count=len(events))
    return job_id


@pytest.fixture
def corrected_song(tmp_path):
    settings = make_settings(tmp_path)
    job_id = recorded_song(settings)
    with TestClient(create_app(settings)) as client:
        assert client.post(f"/api/jobs/{job_id}/score/construct").status_code == 202
        base = f"/api/jobs/{job_id}/score/corrections"

        def post(path: str = "", **body):
            revision = client.get(base).json()["revision"]
            return client.post(base + path, json={"expectedRevision": revision, **body})

        def chords(view: str = "corrected") -> list[str | None]:
            measures = client.get(f"/api/jobs/{job_id}/score/saved?includeMeasures=true&view={view}").json()["measures"]
            return [measure["chordSymbol"] or "/".join(item["symbol"] for item in measure["chordChanges"]) or None for measure in measures]

        yield post, chords


def chord(index: int, symbol: str | None) -> dict:
    return {"op": "set_chord", "target": {"measureIndex": index}, "symbol": symbol}


def test_a_corrected_chord_is_offered_and_written_where_the_music_comes_again(corrected_song) -> None:
    post, chords = corrected_song
    before = chords()
    assert len(before) >= 16
    state = post(operation=chord(2, "F6")).json()
    assert state["again"] == {"measureIndex": 2, "bars": [10]}
    assert chords()[10] == before[10]  # only offered

    state = post("/again", measureIndex=2, bars=[10, 11]).json()
    assert chords()[2:12] == ["F6", *before[3:10], "F6", "F6"] and chords("original") == before
    assert (state["activeCount"], state["undoCount"]) == (3, 2) and "again" not in state
    assert all("step" not in operation for operation in state["recent"])

    # One undo takes both bars back, and one redo writes both again.
    state = post("/undo").json()
    assert chords()[2] == "F6" and chords()[10:12] == before[10:12] and (state["undoCount"], state["redoCount"]) == (1, 1)
    state = post("/redo").json()
    assert chords()[10:12] == ["F6", "F6"] and (state["undoCount"], state["redoCount"]) == (2, 0)


def test_two_chords_are_written_there_too(corrected_song) -> None:
    post, chords = corrected_song
    two = [{"beat": 0, "symbol": "F"}, {"beat": 1, "symbol": "C"}]  # this slow song is read in 2/4
    assert post(operation={"op": "set_bar_chords", "target": {"measureIndex": 2}, "chords": two}).json()["again"]["bars"] == [10]
    assert post("/again", measureIndex=2, bars=[10]).status_code == 200
    assert chords()[10] == "F/C"


def test_nothing_is_offered_where_nothing_was_corrected(corrected_song) -> None:
    post, chords = corrected_song
    now = chords()[2]
    assert post(operation=chord(2, now)).json()["again"] is None  # the chord it had
    assert post(operation={"op": "confirm_chords", "target": {"measureIndex": 4}}).json().get("again") is None
    assert post(operation=chord(12, "D7")).json()["again"] is None  # bar 5 was checked


@pytest.mark.parametrize("bars", [[], [2], [10, 10], [-1], [500], [True], ["10"], list(range(20, 20 + MOST_OFFERED + 1))])
def test_bars_that_cannot_be_meant_are_refused(corrected_song, bars: list) -> None:
    post, chords = corrected_song
    post(operation=chord(2, "F6"))
    before = chords()
    assert post("/again", measureIndex=2, bars=bars).status_code == 422
    assert chords() == before


def test_an_older_page_cannot_write_over_newer_corrections(corrected_song) -> None:
    post, chords = corrected_song
    post(operation=chord(2, "F6"))
    assert post("/again", expectedRevision=0, measureIndex=2, bars=[10]).status_code == 409


# ---- On the page ----


def _page(body: str) -> dict:
    corrections = {"revision": 0, "canUndo": True, "review": {"notes": {}, "deletedNotes": [], "chords": {}}, "urls": {"add": "/api/jobs/s/score/corrections", "again": "/api/jobs/s/score/corrections/again", "undo": "/api/jobs/s/score/corrections/undo"}}
    measures = [
        {"measureIndex": index, "startSeconds": 2.0 * index, "endSeconds": 2.0 * index + 2, "harmony": [], "chordSymbol": symbol, "chordChanges": [],
         "notes": [{"id": f"n{index}", "midiNote": 60, "noteName": "C4", "quantizedBeat": 4.0 * index, "quantizedDurationBeats": 1.0, "sourceKind": "other"}]}
        for index, symbol in enumerate(("C", "Am", "C", "Am", "Am"))
    ]  # fmt: skip
    detail = {**DETAIL, "corrections": corrections, "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"}, "measures": measures}
    return _run_node(f"""const song={json.dumps(detail)},job={{id:'s',score:{{...{json.dumps(SUMMARY)},fullDetailsUrl:'/api/jobs/s/score/saved?includeMeasures=true'}}}};t.setDetail('s',song);t.roll.setJobs([job]);
const S=t.same,sent=[];let again={{measureIndex:1,bars:[3,4]}};
t.setFetch(async(url,options={{}})=>{{const post=options.method==="POST";if(post)sent.push([String(url).split("/corrections")[1],JSON.parse(options.body)]);return new Response(JSON.stringify(post?{{again}}:song),{{headers:{{"Content-Type":"application/json"}}}})}});
const correct=async key=>{{song.measures[1].chordSymbol="A";await S.sendCorrection("s","add",{{op:"set_chord",target:{{measureIndex:1}},symbol:"A"}},key,"Bar 2 now has A.")}};
{body}""")


def test_the_page_offers_the_other_bars_where_the_chord_was_corrected() -> None:
    result = _page("""
await correct(t.links.rollFocusKey("s")+"--chord-save");
console.log(JSON.stringify({roll:S.renderSameMusic(job,song,"roll"),table:S.renderSameMusic(job,song,"table"),panel:t.roll.renderRollPanel(job,song),said:t.getElement("#jobs-message").textContent}));
""")
    assert result["table"] == "" and result["roll"] in result["panel"]
    assert "These bars sound like bar 2 and still have Am." in result["roll"] and "Write A there too" in result["roll"]
    assert result["roll"].count(" checked") == 2 and "Bar 4" in result["roll"] and "Bar 5" in result["roll"] and "at 0:06" in result["roll"]
    assert result["said"] == "Bar 2 now has A. The same music comes again in 2 more bars."


def test_only_the_ticked_bars_are_written() -> None:
    result = _page("""
await correct("chord--s--1-save");const table=S.renderSameMusic(job,song,"table");
const box=bar=>({dataset:{jobId:"s",sameBar:String(bar)},checked:false,closest:()=>({querySelector:()=>write})}),write={disabled:false};
S.chooseSameBar(box(3));const some=S.renderSameMusic(job,song,"table"),one=write.disabled;S.chooseSameBar(box(4));const none=write.disabled;S.chooseSameBar({...box(4),checked:true});
again=null;await S.writeSameMusic("s");
console.log(JSON.stringify({table,some,one,none,sent:sent.at(-1),after:S.renderSameMusic(job,song,"table"),said:t.getElement("#jobs-message").textContent}));
""")
    assert result["table"] and result["some"].count(" checked") == 1 and (result["one"], result["none"]) == (False, True)
    assert result["sent"] == ["/again", {"expectedRevision": 0, "measureIndex": 1, "bars": [4]}]
    assert result["after"] == "" and result["said"] == "Bar 5 has A too. Undo takes it back."


def test_the_offer_goes_with_the_next_correction_or_when_it_is_left() -> None:
    result = _page("""
await correct("chord--s--1-save");S.leaveSameMusic("s");const left=S.renderSameMusic(job,song,"table");
await correct("chord--s--1-save");again=undefined;await S.sendCorrection("s","undo",null,"x","Correction undone.");
const undone=S.renderSameMusic(job,song,"table");again={measureIndex:1,bars:["3",-1,null]};await correct("chord--s--1-save");
console.log(JSON.stringify({left,undone,odd:S.renderSameMusic(job,song,"table"),said:t.getElement("#jobs-message").textContent}));
""")
    assert result == {"left": "", "undone": "", "odd": "", "said": "Bar 2 now has A."}


def test_a_removed_chord_is_offered_too() -> None:
    result = _page("""
again={measureIndex:1,bars:[3]};await correct("chord--s--1-save");song.measures[1].chordSymbol=null;
console.log(JSON.stringify(S.renderSameMusic(job,song,"table")));
""")
    assert "This bar sounds like bar 2 and still has Am." in result and "Remove the chords there too" in result and "Leave it" in result
