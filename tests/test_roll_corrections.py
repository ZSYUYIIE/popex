"""A note is corrected where it is seen: on the piano roll (Cycle 149)."""

from __future__ import annotations

import json

from test_frontend_score import DETAIL, SUMMARY, _run_node
from app.score_corrections import note_name, validate_operation


def _note(note_id: str, midi: int, beat: float, length: float = 1.0, **more) -> dict:
    return {"id": note_id, "midiNote": midi, "noteName": note_name(midi), "quantizedBeat": beat, "quantizedDurationBeats": length, "sourceKind": "mix_chords", "confidence": 0.9, **more}


CORRECTIONS = {"revision": 3, "activeCount": 0, "canUndo": True, "undoCount": 1, "review": {"notes": {}, "deletedNotes": [], "chords": {}}, "urls": {"add": "/api/jobs/s/score/corrections", "undo": "/api/jobs/s/score/corrections/undo"}}
SONG = {
    **DETAIL,
    "corrections": CORRECTIONS,
    "timing": {"tempoBpm": 120.0, "beatsPerMeasure": 4, "meterSource": "fallback-4/4"},
    "measures": [
        {"measureIndex": 0, "startSeconds": 0.0, "endSeconds": 1.0, "beats": 2, "notes": [_note("low", 60, 0.0), _note("high", 64, 0.0), _note("late", 62, 1.75, 0.25)], "harmony": []},
        {"measureIndex": 1, "startSeconds": 1.0, "endSeconds": 3.0, "notes": [_note("third", 65, 4.0 + 1 / 3, 1 / 3), _note("end", 67, 7.75, 0.5, sourceKind="mix_melody", confidence=0.3, doubtful=True)], "harmony": []},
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
    # With nothing chosen "Undo" stands under Corrections, right below, and not twice.
    assert "Press a note, chord or drum hit to change it" in result["nothing"] and "Undo" not in result["nothing"]
    assert "<strong>C4</strong> bar 1, beat 1 · 1 beat · accompaniment" in result["chosen"]
    for label in ("Lower C4 by a semitone", "Octave up, raise C4 by an octave", "Start C4 a quarter of a beat later", "Make C4 a quarter of a beat longer", "Delete C4"):
        assert f'aria-label="{label}"' in result["chosen"]
    earlier = result["chosen"][result["chosen"].index('data-change="earlier"') :]
    assert " disabled" in earlier[: earlier.index(">")]
    # The roll shows the same note, and its place in the page names the panel.
    assert 'class="roll-note accomp is-chosen" data-note-id="low"' in result["html"]
    assert 'role="application" aria-label="Piano roll, ' in result["html"]
    assert result["lost"] == result["nothing"]
    assert "doubtful" in result["doubtful"] and " · melody" in result["doubtful"]
    # A score that cannot be corrected is only shown.
    assert "roll-panel" not in result["readOnly"] and "aria-describedby" not in result["readOnly"].split("roll-scroll")[1].split(">")[0]


def test_one_press_moves_a_note_into_the_melody_or_out_of_it() -> None:
    result = _roll("""
const made=(id,change)=>R.rollOperation(song,note(id),change);R.rollChoices.set("s","low");const chords=R.renderRollPanel(job,song);R.rollChoices.set("s","end");const tune=R.renderRollPanel(job,song);
const stems=JSON.parse(JSON.stringify(song).replaceAll("mix_chords","other").replaceAll("mix_melody","vocals")),alone=JSON.parse(JSON.stringify(song).replaceAll("mix_melody","mix_chords"));
R.rollChoices.set("s","low");console.log(JSON.stringify({into:made("low","tune"),out:made("end","tune"),chords,tune,voice:R.rollOperation(stems,stems.measures[0].notes[0],"tune"),
  stems:R.renderRollPanel(job,stems),nowhere:R.rollOperation(alone,alone.measures[0].notes[0],"tune"),alone:R.renderRollPanel(job,alone)}));
""")
    assert result["into"]["operation"] == {"op": "set_line", "target": {"noteId": "low"}, "line": "mix_melody"}
    assert result["out"]["operation"]["line"] == "mix_chords" and validate_operation(result["out"]["operation"])
    assert result["into"]["said"] == "C4 is now in the melody. Undo moves it back."
    assert ">To the melody</button>" in result["chords"] and ">Out of the melody</button>" in result["tune"]
    # With separated stems the tune is the lead vocal, and a score of one line has nowhere to go.
    assert result["voice"]["operation"]["line"] == "vocals" and ">To the lead vocal</button>" in result["stems"]
    assert result["nowhere"] is None and 'data-change="tune"' not in result["alone"]


def test_the_key_m_does_the_same() -> None:
    result = _roll("""
const sent=[];t.setFetch(async(url,options={})=>{if(options.method==="POST")sent.push(JSON.parse(options.body).operation);return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:song,text:async()=>""}});
R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);R.rollChoices.set("s","low");
const target={dataset:{jobId:"s"},classList:{contains:name=>name==="roll-scroll"}};let kept=0;
R.keyRoll({key:"m",target,preventDefault(){kept++}});for(let turn=0;turn<20;turn++)await new Promise(done=>setImmediate(done));console.log(JSON.stringify({sent,kept}));
""")
    assert result == {"sent": [{"op": "set_line", "target": {"noteId": "low"}, "line": "mix_melody"}], "kept": 1}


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


# ---- Adding a missing note in the roll (Cycle 150) ----

# A roll drawn at 1:1 from pitch 40 to 72: rows of 7, chords above them, 48 px to a beat, bar 1 with two beats.
PLACES = """
const drawn=(width,scale=1)=>{const svg={dataset:{high:"72",low:"40",row:"7",top:"24",drums:"261"},viewBox:{baseVal:{width:width*6}},getBoundingClientRect:()=>({left:100,top:50,width:width*6*scale})},frame={dataset:{beatWidth:String(width),firstBar:"1",barStarts:"0,2,6"}};return{querySelector:()=>svg,closest:()=>frame}};
const at=(roll,x,y)=>R.rollPlaceAt(roll,{clientX:100+x,clientY:50+y});
"""


def test_an_empty_place_is_a_pitch_a_bar_and_a_beat() -> None:
    result = _roll(PLACES + """
const wide=drawn(48),narrow=drawn(24);
console.log(JSON.stringify({top:at(wide,0,24),inside:at(wide,48*2.8,24+7*12+3),second:at(wide,48*5.99,30),coarse:at(narrow,24*2.8,30),half:at(drawn(48,.5),48*.5*2.8,30),
  chords:at(wide,48*2.5,10),between:at(wide,50,24+7*33+2),below:at(wide,50,310),beyond:at(wide,48*6+1,30)}));
""")
    assert result["top"] == {"midi": 72, "measureIndex": 0, "beat": 0}
    # The second bar begins after the two beats of the first.
    assert result["inside"] == {"midi": 60, "measureIndex": 1, "beat": 0.75}
    assert result["second"] == {"midi": 72, "measureIndex": 1, "beat": 3.75}
    # Where a beat is narrow on the screen, a press can only mean half beats.
    assert result["coarse"]["beat"] == 0.5 and result["half"]["beat"] == 0.5
    assert result["between"] is None and result["below"] is None and result["beyond"] is None
    # Above the notes stand the chords.
    assert result["chords"] == {"chord": True, "measureIndex": 1, "beat": 0.5}


def test_a_missing_note_joins_the_line_it_is_near() -> None:
    result = _roll("""
console.log(JSON.stringify({low:R.likelyLine(song,{midi:59,measureIndex:0,beat:0.5}),high:R.likelyLine(song,{midi:69,measureIndex:1,beat:3.5}),
  after:R.noteEnd(song,note("low")),bar:R.noteEnd(song,note("late")),triplet:R.noteEnd(song,note("third")),end:R.noteEnd(song,note("end"))}));
""")
    assert result["low"] == "mix_chords" and result["high"] == "mix_melody"
    # "N" proposes the place after the chosen note: in its bar, in the next one, on a quarter step, or nowhere.
    assert result["after"] == {"measureIndex": 0, "beat": 1}
    assert result["bar"] == {"measureIndex": 1, "beat": 0}
    assert result["triplet"] == {"measureIndex": 1, "beat": 0.75}
    assert result["end"] is None


def test_nothing_is_added_before_it_is_confirmed_and_then_it_is_chosen() -> None:
    result = _roll("""
const sent=[];t.setFetch(async(url,options={})=>{const next=JSON.parse(JSON.stringify(song));
  if(options.method==="POST")sent.push(JSON.parse(options.body).operation);
  next.measures[0].notes.push({...next.measures[0].notes[0],id:"added1",midiNote:55,quantizedBeat:.5,added:true});
  return{ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:next,text:async()=>""}});
R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);
R.rollPlaces.set("s",{midi:55,measureIndex:0,beat:.5,durationBeats:1.5,line:"mix_chords"});
const panel=R.renderRollPanel(job,song),before=sent.length;await R.addProposed("s");
console.log(JSON.stringify({panel,before,sent,left:R.rollPlaces.size,chosen:R.rollChoices.get("s")}));
""")
    assert "<strong>G3</strong> missing at bar 1, beat 1.5?" in result["panel"]
    assert '<option value="1.5" selected>dotted quarter</option>' in result["panel"] and "Add G3" in result["panel"]
    assert result["before"] == 0 and len(result["sent"]) == 1
    operation = validate_operation(result["sent"][0])
    assert operation["op"] == "add_note" and operation["midiNote"] == 55 and operation["line"] == "mix_chords"
    # The new note is chosen, so it can be moved at once.
    assert result["left"] == 0 and result["chosen"] == "added1"


def test_the_rows_of_the_roll_have_names() -> None:
    html = _roll("console.log(JSON.stringify(t.renderScore(job)));")
    assert ">C4</text>" in html and 'data-first-bar="1"' in html and "or an empty place to add one" in html


# ---- Drum hits and chords in the roll (Cycle 151) ----

HITS = """
const hit=(eventId,hitIndex,broadVoice,quantizedBeat,more={})=>({eventId,hitIndex,broadVoice,quantizedBeat,notation:"notated",...more});
song.measures[0].percussionHits=[hit("r1",0,"low_drum",0),hit("r1",1,"closed_high_frequency",0),hit("r2",0,"mid_drum",1.75),hit("r2",1,"mid_drum",1.75,{notation:"collapsed"})];
song.measures[1].percussionHits=[hit("r3",0,"low_drum",7.75,{rawKind:"added"})];
"""


def test_a_press_in_the_drum_lane_means_the_hit_drawn_there() -> None:
    result = _roll(PLACES + """
const wide=drawn(48),lane=(beat,row)=>at(wide,48*(beat+.25),261+14*row+7);
console.log(JSON.stringify([lane(0,2),lane(1,1),lane(2.5,0),at(wide,1,261+7)]));
""")
    # Hits are drawn a quarter of a beat into their beat: right under a kick on beat 1 is beat 1.
    assert result == [
        {"measureIndex": 0, "beat": 0, "voice": "low_drum"},
        {"measureIndex": 0, "beat": 1, "voice": "mid_drum"},
        {"measureIndex": 1, "beat": 0.5, "voice": "closed_high_frequency"},
        {"measureIndex": 0, "beat": 0, "voice": "closed_high_frequency"},
    ]


def test_a_chosen_hit_can_be_moved_changed_and_deleted() -> None:
    result = _roll(HITS + """
const hits=R.rollHits(song),made=(index,change)=>R.hitOperation(song,hits[index].hit,change)?.operation??null;
R.rollChoices.set("s","hit:r2#0");const panel=R.renderRollPanel(job,song),html=t.renderScore(job);R.rollChoices.set("s","hit:r3#0");const added=R.renderRollPanel(job,song);
console.log(JSON.stringify({order:hits.map(item=>item.hit.eventId+"#"+item.hit.hitIndex),moved:made(2,"later"),first:made(0,"earlier"),last:made(3,"later"),gone:made(1,"delete"),panel,html,added}));
""")
    # In time, cymbals before snares before kicks; a hit merged into another is not drawn, so it is not walked to.
    assert result["order"] == ["r1#1", "r1#0", "r2#0", "r3#0"]
    assert (result["moved"]["measureIndex"], result["moved"]["beat"]) == (1, 0)  # over the short bar's end
    assert result["first"] is None and result["last"] is None
    assert validate_operation(result["moved"]) and validate_operation(result["gone"])["target"] == {"eventId": "r1", "hitIndex": 0}
    assert "<strong>Snare or middle drum</strong> bar 1, beat 2.75" in result["panel"] and 'data-action="correction-drum-voice"' in result["panel"]
    assert result["html"].count("is-chosen") == 1 and 'is-chosen" data-hit="hit:r2#0"' in result["html"]
    assert "added by you" in result["added"]


def test_a_missing_hit_and_a_chord_are_asked_for_in_the_same_place() -> None:
    result = _roll(HITS + """
R.rollPlaces.set("s",{voice:"low_drum",measureIndex:1,beat:2});const place=R.renderRollPanel(job,song);R.rollPlaces.delete("s");
song.measures[0].chordSymbol="C<b>";song.measures[1].chordSymbol=null;song.measures[1].chordChanges=[{beat:0,symbol:"F"},{beat:2,symbol:"G"}];
R.rollChoices.set("s","chord:0");const one=R.renderRollPanel(job,song);R.rollChoices.set("s","chord:1");const two=R.renderRollPanel(job,song);R.rollChoices.set("s","chord:9");
console.log(JSON.stringify({place,one,two,gone:R.renderRollPanel(job,song)}));
""")
    assert "missing at bar 2, beat 3?" in result["place"] and '<option value="low_drum" selected>' in result["place"]
    assert 'value="C&lt;b&gt;"' in result["one"] and "<b>" not in result["one"]
    # A bar with two chords shows each on its beat.
    assert "<strong>F</strong> then <strong>G</strong> bar 2" in result["two"] and "An empty beat keeps the chord before it." in result["two"]
    assert "Press a note" in result["gone"]


def test_every_key_of_the_roll_is_listed_once() -> None:
    result = _roll("""
const {corrections,...plain}=song,html=t.renderScore(job);t.setDetail("s",plain);console.log(JSON.stringify({html,readOnly:t.renderScore(job)}));
""")
    start = result["html"].index('<details class="roll-keys" data-open-key="roll-keys-s">')
    keys = result["html"][start : result["html"].index("</details>", start)]
    assert " open" not in keys[: keys.index(">")] and "<summary>Keys</summary>" in keys
    shown = [key for key in keys.split("<kbd>")[1:]]
    names = [key.split("</kbd>")[0] for key in shown]
    assert len(names) == len(set(names)) == 29
    assert {"←", "↑", "Shift ↑", "Shift →", "A", "C", "D", "G", "X", "M", "N", "Q", "Shift Q", "1", "Enter", "Space", "Delete", "Esc", "Ctrl Z"} <= set(names)
    assert "roll-keys" not in result["readOnly"]  # nothing to correct, no keys to do it with
