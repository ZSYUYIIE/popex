"""A note is corrected where it is seen: on the piano roll (Cycle 149)."""

from __future__ import annotations

import json

from test_frontend_score import DETAIL, SUMMARY, _run_node
from app.score_corrections import validate_operation


def _note(note_id: str, midi: int, beat: float, length: float = 1.0, **more) -> dict:
    return {"id": note_id, "midiNote": midi, "noteName": "x", "quantizedBeat": beat, "quantizedDurationBeats": length, "sourceKind": "mix_chords", "confidence": 0.9, **more}


CORRECTIONS = {"revision": 3, "activeCount": 0, "canUndo": True, "undoCount": 1, "review": {"notes": {}, "deletedNotes": [], "chords": {}}, "urls": {"add": "/api/jobs/s/score/corrections", "undo": "/api/jobs/s/score/corrections/undo"}}
SONG = {
    **DETAIL,
    "corrections": CORRECTIONS,
    "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"},
    "measures": [
        {"measureIndex": 0, "startSeconds": 0.0, "endSeconds": 1.0, "beats": 2, "notes": [_note("low", 60, 0.0), _note("high", 64, 0.0), _note("late", 62, 1.75, 0.25)], "harmony": []},
        {"measureIndex": 1, "startSeconds": 1.0, "endSeconds": 3.0, "notes": [_note("third", 65, 4.0 + 1 / 3, 1 / 3), _note("end", 67, 7.75, 0.5, sourceKind="mix_melody", confidence=0.3)], "harmony": []},
    ],
}


def _roll(body: str) -> dict:
    # The functions of the page are in reach of the test's own eval.
    return _run_node(f"const song={json.dumps(SONG)};const job={{id:'s',score:{json.dumps(SUMMARY)}}};t.setDetail('s',song);const R=t.roll;const note=id=>R.rollOrder(song).find(item=>item.note.id===id).note;" + body)


def test_each_press_is_one_correction_the_server_accepts() -> None:
    result = _roll("""
const made=(id,change)=>R.rollOperation(song,note(id),change)?.operation??null;
console.log(JSON.stringify({up:made("low","up"),octave:made("low","octave-down"),gone:made("low","delete"),later:made("low","later"),longer:made("low","longer"),
  over:made("late","later"),first:made("low","earlier"),last:made("end","later"),back:made("third","earlier"),triplet:made("third","longer"),shortest:made("late","shorter")}));
""")
    assert result["up"]["midiNote"] == 61 and result["octave"]["midiNote"] == 48 and result["gone"]["op"] == "delete_note"
    assert (result["later"]["measureIndex"], result["later"]["beat"], result["later"]["durationBeats"]) == (0, 0.25, 1)
    assert result["longer"]["durationBeats"] == 1.25 and result["longer"]["beat"] == 0
    # Bar 1 has two beats: after its last quarter of a beat comes bar 2.
    assert (result["over"]["measureIndex"], result["over"]["beat"]) == (1, 0)
    # Nothing before the first beat, after the last bar, or shorter than a sixteenth.
    assert result["first"] is None and result["last"] is None and result["shortest"] is None
    # A note on a third of a beat goes to the quarter steps corrections are kept in.
    assert result["back"]["beat"] == 0.25 and result["triplet"]["durationBeats"] == 0.5
    for operation in result.values():
        if operation:
            assert validate_operation(operation)


def test_the_note_before_a_short_bar_ends_is_reached_backwards() -> None:
    result = _roll("""
const start={...note("third"),quantizedBeat:4,quantizedDurationBeats:1};
console.log(JSON.stringify(R.rollOperation(song,start,"earlier").operation));
""")
    assert (result["measureIndex"], result["beat"]) == (0, 1.75)


def test_the_panel_says_which_note_and_what_can_be_done() -> None:
    result = _roll("""
const nothing=R.renderRollPanel(job,song);R.rollChoices.set("s","low");const chosen=R.renderRollPanel(job,song),html=t.renderScore(job);
R.rollChoices.set("s","gone");const lost=R.renderRollPanel(job,song);
R.rollChoices.set("s","end");const doubtful=R.renderRollPanel(job,song);
const {corrections,...plain}=song;t.setDetail("s",plain);console.log(JSON.stringify({nothing,chosen,html,lost,doubtful,readOnly:t.renderScore(job)}));
""")
    assert "Press a note to correct it." in result["nothing"] and "Undo" in result["nothing"]
    assert "<strong>C4</strong> bar 1, beat 1 · 1 beat · chord notes" in result["chosen"]
    for label in ("Lower C4 by a semitone", "Raise C4 by an octave", "Start C4 a quarter of a beat later", "Make C4 a quarter of a beat longer", "Delete C4"):
        assert f'aria-label="{label}"' in result["chosen"]
    earlier = result["chosen"][result["chosen"].index('data-change="earlier"') :]
    assert " disabled" in earlier[: earlier.index(">")]
    # The roll shows the same note, and its place in the page names the panel.
    assert 'class="roll-note accomp is-chosen" data-note-id="low"' in result["html"]
    assert 'aria-describedby="roll-panel-s"' in result["html"]
    assert result["lost"] == result["nothing"]
    assert "low confidence" in result["doubtful"] and "melody of the mix" in result["doubtful"]
    # A score that cannot be corrected is only shown.
    assert "roll-panel" not in result["readOnly"] and "aria-describedby" not in result["readOnly"].split("roll-scroll")[1].split(">")[0]


def test_the_keyboard_walks_through_the_notes_in_time() -> None:
    result = _roll("console.log(JSON.stringify(R.rollOrder(song).map(item=>item.note.id)));")
    assert result == ["high", "low", "late", "third", "end"]


def test_quick_presses_are_saved_one_after_the_other() -> None:
    result = _roll("""
const sent=[];let revision=3,midi=60,open=0,most=0;
t.setFetch(async(url,options={})=>{open++;most=Math.max(most,open);await new Promise(done=>setImmediate(done));open--;
  if(options.method==="POST"){const body=JSON.parse(options.body);sent.push([body.expectedRevision,body.operation.midiNote]);revision++;midi=body.operation.midiNote}
  const next=JSON.parse(JSON.stringify(song));next.corrections.revision=revision;next.measures[0].notes[0].midiNote=midi;
  return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:next,text:async()=>""}});
R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);R.rollChoices.set("s","low");
await Promise.all([R.changeNote("s","up","k"),R.changeNote("s","up","k"),R.changeNote("s","up","k")]);
console.log(JSON.stringify({sent,most}));
""")
    assert result["sent"] == [[3, 61], [4, 62], [5, 63]] and result["most"] == 1
