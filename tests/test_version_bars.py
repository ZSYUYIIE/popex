"""Which bars of two versions of a song belong together (Cycle 307)."""

from __future__ import annotations

import copy
import json
import random

from app import db
from app.library import compare_bars_of_versions, most_alike
from app.version_bars import Beside, MIN_RUN, bar_signs, compare_bars, heard, same_song
from test_frontend_score import _run_node
from test_harmony_api import create_job, make_settings
from test_library import client_for

CHORDS = {"C": (0, 4, 7), "G": (7, 11, 2), "Am": (9, 0, 4), "F": (5, 9, 0), "Em": (4, 7, 11), "Dm": (2, 5, 9)}
MOVED = {"C": "D", "G": "A", "Am": "Bm", "F": "G", "Em": "F#m", "Dm": "Em"}
FORM = ["C", "G", "Am", "F", "C", "Em", "F", "G", "Am", "Em", "F", "C", "Dm", "G", "C", "C", "F", "G", "Em", "Am", "Dm", "G", "C", "F"]


def note(kind: str, midi: int, beats: float) -> dict:
    return {"midiNote": midi, "sourceKind": kind, "quantizedDurationBeats": beats}


def song(chords: list[str] = FORM, seed: int = 1, semitones: int = 0) -> dict:
    """A score with a tune of its own over these chords."""
    pick, measures = random.Random(seed), []
    for name in chords:
        tones = CHORDS[name]
        tune = [60 + pick.choice((*tones, 2, 4, 7, 9)) + semitones for _ in range(4)]
        notes = [note("mix_melody", midi, 1.0) for midi in tune]
        notes += [note("mix_bass", 36 + tones[0] + semitones, 4.0), *(note("mix_chords", 48 + tone + semitones, 4.0) for tone in tones)]
        measures.append({"notes": notes, "chordSymbol": MOVED[name] if semitones == 2 else name, "chordChanges": [], "percussionHits": [], "startSeconds": 2.0 * len(measures), "endSeconds": 2.0 * len(measures) + 2.0})
    return {"measures": measures}


def placed(beside: Beside | None) -> list[tuple]:
    return told(beside.parts if beside else [])


def told(parts: list[dict]) -> list[tuple]:
    return [(part["together"], part["bars"], part["otherBars"]) for part in parts]


def test_a_version_like_the_first_is_the_same_all_through() -> None:
    assert placed(compare_bars(song(), song())) == [(True, [1, 24], [1, 24])]
    assert compare_bars(song(), song()).parts[0]["otherChords"] == []


def test_what_a_version_leaves_out_or_adds_is_named() -> None:
    whole = song()
    shorter = {"measures": whole["measures"][:8] + whole["measures"][14:]}
    assert placed(compare_bars(whole, shorter)) == [(True, [1, 8], [1, 8]), (False, [9, 14], None), (True, [15, 24], [9, 18])]
    assert placed(compare_bars(shorter, whole)) == [(True, [1, 8], [1, 8]), (False, None, [9, 14]), (True, [9, 18], [15, 24])]
    intro = {"measures": song(["Dm", "Dm", "Em", "Em", "Dm"], seed=9)["measures"] + whole["measures"]}
    assert placed(compare_bars(whole, intro)) == [(False, None, [1, 5]), (True, [1, 24], [6, 29])]


def counted_twice_as_fast(whole: dict, early: bool = False) -> dict:
    """The same song in bars half as long; ``early``, its first bar is the end of one that began before the song."""
    halves = []
    for measure in whole["measures"]:
        long = [{**item, "quantizedDurationBeats": item["quantizedDurationBeats"]} for item in measure["notes"]]
        tune = [item for item in long if item["sourceKind"] == "mix_melody"]
        rest = [item for item in long if item["sourceKind"] != "mix_melody"]
        halves += [{**measure, "notes": tune[:2] + rest}, {**measure, "notes": tune[2:] + rest}]
    if early:
        halves.insert(0, {"notes": [note("mix_melody", 67, 1.0)], "chordSymbol": None, "chordChanges": [], "percussionHits": []})
    return {"measures": [{**half, "startSeconds": float(at), "endSeconds": at + 1.0} for at, half in enumerate(halves)]}


def test_a_draft_that_counts_twice_as_fast_is_matched_two_bars_to_one() -> None:
    slow = song()
    fast = counted_twice_as_fast(slow)
    beside = compare_bars(slow, fast)
    assert placed(beside) == [(True, [1, 24], [1, 48])] and beside.twice_as_fast == "second"
    beside = compare_bars(fast, slow)
    assert placed(beside) == [(True, [1, 48], [1, 24])] and beside.twice_as_fast == "first"
    late = compare_bars(slow, counted_twice_as_fast(slow, early=True))
    assert placed(late)[-1] == (True, [1, 24], [2, 49]) and late.parts[-1]["otherChords"] == []
    fast["measures"][8]["chordSymbol"] = fast["measures"][9]["chordSymbol"] = "Dm"
    assert compare_bars(slow, fast).parts[0]["otherChords"] == [{"bar": 5, "otherBar": 9, "chords": ["C"], "otherChords": ["Dm"]}]


def test_only_bars_half_as_long_are_joined() -> None:
    fast = counted_twice_as_fast(song())
    for half in fast["measures"]:
        half["endSeconds"] = half["startSeconds"] + 2.0
    assert compare_bars(song(), song()).twice_as_fast is None
    beside = compare_bars(song(), fast)
    assert beside is None or beside.twice_as_fast is None


def test_silent_bars_at_the_end_are_no_difference() -> None:
    silent = {"notes": [], "chordSymbol": None, "chordChanges": [], "percussionHits": [], "startSeconds": 48.0, "endSeconds": 50.0}
    longer = {"measures": [*song()["measures"], silent, silent]}
    assert placed(compare_bars(song(), longer)) == [(True, [1, 24], [1, 24])]


def test_a_version_in_another_key_is_moved_first() -> None:
    parts = compare_bars(song(), song(semitones=2), 2)
    assert placed(parts) == [(True, [1, 24], [1, 24])] and parts.parts[0]["otherChords"] == []


def test_other_chords_are_named_as_each_score_writes_them() -> None:
    other = copy.deepcopy(song(semitones=2))
    other["measures"][4]["chordSymbol"] = "Bm7"  # D in the other bars like it
    other["measures"][6].update(chordSymbol=None, chordChanges=[{"beat": 0, "symbol": "E"}, {"beat": 2, "symbol": "G"}])
    other["measures"][8]["chordSymbol"] = None
    assert compare_bars(song(), other, 2).parts[0]["otherChords"] == [
        {"bar": 5, "otherBar": 5, "chords": ["C"], "otherChords": ["Bm7"]}  # one chord in common, or none written, is no difference
    ]


def test_another_song_is_not_matched() -> None:
    other = song(["Em", "Em", "Dm", "Dm"] * 6, seed=5)
    assert compare_bars(song(), other) is None
    assert compare_bars(song(), {"measures": []}) is None
    assert compare_bars(song(FORM[: MIN_RUN - 1]), song(FORM[: MIN_RUN - 1])) is None


def test_bars_without_a_note_have_no_signs() -> None:
    assert not bar_signs({"measures": [{"notes": []}]}).any()


def test_later_versions_are_set_beside_the_first_draft() -> None:
    names = ("none", "first", "second", "pending", "stranger")
    documents = [None, song(), song(semitones=2), None, song(["Em", "Em", "Dm", "Dm"] * 6, seed=5)]
    summaries = [{"jobId": name, "score": None if document is None else {}} for name, document in zip(names, documents)]
    summaries[2]["score"]["keyDistance"] = {"semitones": 2, "from": "First"}
    scores = [item["score"] for item in compare_bars_of_versions(summaries, documents)]
    assert scores[0] is None and scores[3] is None and "barsBeside" not in scores[1]
    assert scores[2]["barsBeside"]["jobId"] == "first" and told(scores[2]["barsBeside"]["parts"]) == [(True, [1, 24], [1, 24])]
    assert scores[4]["barsBeside"] == {"jobId": "first", "parts": None, "truncated": False, "twiceAsFast": None}


def test_a_song_is_known_again_in_any_key_and_at_twice_the_count() -> None:
    first = heard(song())
    for semitones in (-5, -1, 0, 2, 6):
        sure, found = same_song(first, heard(song(semitones=semitones)))
        assert sure > 0.1 and found == semitones
    assert same_song(first, heard(counted_twice_as_fast(song(semitones=2))))[1] == 2
    assert same_song(first, heard(song(["Em", "Em", "Dm", "Dm"] * 6, seed=5))) is None
    assert same_song(first, heard({"measures": song()["measures"][:7]})) is None  # too few bars to say
    assert same_song(first, heard({"measures": []})) is None


def test_bars_are_compared_in_the_keys_that_fit_when_nothing_else_tells_them() -> None:
    parts = compare_bars(song(), song(semitones=2)).parts
    assert told(parts) == [(True, [1, 24], [1, 24])] and parts[0]["otherChords"] == []


def test_the_surest_of_several_recordings_is_named() -> None:
    changed = song(semitones=2)
    changed["measures"][5:11] = song(["Dm"] * 6, seed=7)["measures"]
    others = [({"id": "changed"}, heard(changed)), ({"id": "same"}, heard(song(semitones=2))), ({"id": "again"}, heard(song(semitones=2)))]
    assert most_alike(heard(song()), others) == ({"id": "same"}, -2)
    assert most_alike(heard(song(["Em", "Em", "Dm", "Dm"] * 6, seed=5)), others) is None


def test_a_new_recording_is_told_which_song_it_sounds_like(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    old, new, other, undrafted = (create_job(settings) for _ in range(4))
    scores = {old: song(), new: song(semitones=2), other: song(["Em", "Em", "Dm", "Dm"] * 6, seed=5)}
    names = {job: f"score/score-document.{number:032x}.json" for number, job in enumerate(scores, 1)}
    asked = []
    monkeypatch.setattr("app.main.load_score_artifact", lambda job, _settings, artifact_file_name: asked.append(job) or scores[job])
    db.update_job(settings.database_path, old, title="Track 03")
    with client_for(settings) as client:
        for job, name in names.items():
            db.update_job(settings.database_path, job, score_status="completed", score_artifact_file_name=name)
        alike = lambda job: client.get(f"/api/jobs/{job}/library/alike").json()["alike"]  # noqa: E731
        links = {item["jobId"]: item["alikeUrl"] for item in client.get("/api/library").json()["unassigned"]}
        assert links == {old: f"/api/jobs/{old}/library/alike", new: f"/api/jobs/{new}/library/alike",
                         other: f"/api/jobs/{other}/library/alike", undrafted: None}
        assert alike(new) == {"jobId": old, "title": "Track 03", "songId": None, "songTitle": None, "semitones": 2}
        filed = client.post(f"/api/jobs/{old}/library", json={"title": "Evening Song", "label": "Album"}).json()
        assert alike(new) == {"jobId": old, "title": "Album", "songId": filed["songId"], "songTitle": "Evening Song", "semitones": 2}
        assert alike(other) is None and alike(undrafted) is None
        assert sorted(asked) == sorted(scores)  # every score is read once
        assert client.get(f"/api/jobs/{'0' * 32}/library/alike").status_code == 404
        assert [item["jobId"] for item in client.get("/api/library").json()["unassigned"]] == [new, other, undrafted]  # nothing is filed


def suggested(alike: dict | None, title: str = "Track 07") -> dict:
    library = {"versionKinds": [], "compositions": [{"id": "a" * 32, "title": "Evening Song", "arrangements": []}],
               "unassigned": [{"jobId": "job2", "title": title, "fileUrl": "/api/jobs/job2/library", "alikeUrl": "/api/jobs/job2/library/alike",
                               "suggestion": {"title": title, "matchingSongId": "a" * 32 if title == "Evening Song" else None}}]}
    return _run_node(
        f"""
const calls=[];
t.setFetch(async url=>{{calls.push(url);return {{ok:true,status:200,json:async()=>url.endsWith("alike")?{{alike:{json.dumps(alike)}}}:{json.dumps(library)}}}}});
const rest=async()=>{{for(let turn=0;turn<50;turn++)await null}};
await loadLibrary();await rest();await loadLibrary();await rest();
const form=t.renderJob({{id:"job2",status:"completed",files:[],version:{{arrangementId:null,label:null,kind:null,url:"/api/jobs/job2/version"}}}});
console.log(JSON.stringify({{form,list:t.getElement("#library").innerHTML,asked:calls.filter(url=>url.endsWith("alike")).length}}));
"""
    )


def test_the_form_names_the_song_and_offers_its_title() -> None:
    found = {"jobId": "job1", "title": "Album", "songId": "a" * 32, "songTitle": "Evening Song", "semitones": -2}
    page = suggested(found)
    text = "Sounds like “Evening Song” (Album), but 2 semitones lower"
    assert f'<span class="detail-note">{text}</span></summary>' in page["form"] and f"<br><span class=\"detail-note\">{text}</span>" in page["list"]
    assert 'data-action="use-song-title" data-job-id="job2"' in page["form"] and ">Use “Evening Song”</button>" in page["form"]
    assert 'name="file-title" maxlength="160" required value="Track 07"' in page["form"]  # nothing is filled in by itself
    assert page["asked"] == 1  # the same library is not asked again
    named = suggested(found, "Evening Song")["form"]
    assert "Matches the song “Evening Song” in your library" in named and "Use “" not in named


def test_a_recording_in_no_song_is_named_too() -> None:
    page = suggested({"jobId": "job1", "title": "demo <3", "songId": None, "songTitle": None, "semitones": 1})
    assert "Sounds like “demo &lt;3”, but 1 semitone higher" in page["form"]
    assert "Add both under the same title to keep them together." in page["form"] and "Use “" not in page["form"]
    assert "Sounds like" not in suggested(None)["form"]


def test_one_press_adds_both_recordings_to_one_song() -> None:
    def pressed(refused: bool) -> dict:
        both = [{"jobId": job, "title": title, "fileUrl": f"/api/jobs/{job}/library", "alikeUrl": f"/api/jobs/{job}/library/alike",
                 "suggestion": {"title": "Evening Song", "kind": kind, "label": kind}}
                for job, title, kind in (("job1", "Evening Song (studio)", "studio"), ("job2", "Evening Song (live)", "live"))]
        library = {"versionKinds": [], "compositions": [], "unassigned": both}
        alike = {"jobId": "job1", "title": "Evening Song (studio)", "songId": None, "songTitle": None, "semitones": 0}
        return _run_node(
            f"""
const sent=[];
t.setFetch(async(url,options)=>{{
  if(options?.method==="POST"){{sent.push([url,JSON.parse(options.body)]);if({json.dumps(refused)}&&url.includes("job1"))return {{ok:false,status:409,json:async()=>({{detail:"It is being deleted."}})}};
    return {{ok:true,status:200,json:async()=>({{createdSong:sent.length===1,library:{json.dumps(library)}}})}}}}
  return {{ok:true,status:200,json:async()=>url.endsWith("alike")?{{alike:url.includes("job2")?{json.dumps(alike)}:null}}:url==="/api/jobs"?[]:{json.dumps(library)}}}}});
await loadLibrary();for(let turn=0;turn<80;turn++)await null;
const form=t.renderJob({{id:"job2",status:"completed",files:[],version:{{arrangementId:null,label:null,kind:null,url:"/api/jobs/job2/version"}}}});
const fields={{"file-title":"Evening Song ","file-credits":"Someone","file-kind":"live","file-label":"Osaka"}};
const button={{dataset:{{jobId:"job2",url:"/api/jobs/job2/library"}},closest:()=>({{querySelector:name=>({{value:fields[name.slice(7,-2)]}})}})}};
await fileInLibrary(button,true);
console.log(JSON.stringify({{form,sent,said:t.getElement("#jobs-message").textContent}}));
"""
        )

    page = pressed(False)
    assert 'data-action="file-both" data-job-id="job2"' in page["form"] and "“Evening Song (studio)” is in no song yet either." in page["form"]
    assert page["sent"] == [
        ["/api/jobs/job2/library", {"title": "Evening Song", "credits": "Someone", "kind": "live", "label": "Osaka"}],
        ["/api/jobs/job1/library", {"title": "Evening Song", "credits": None, "kind": "studio", "label": "studio"}],
    ]
    assert page["said"] == "Added both recordings to the new song “Evening Song”. Compare them in the song library."
    refused = pressed(True)["said"]
    assert refused == "Only this recording was added to “Evening Song”. “Evening Song (studio)” was not: It is being deleted."


def shown(*besides: dict | None, labels: tuple = ("Album", "Live", "Demo")) -> str:
    versions = [{"jobId": f"job{index}", "title": "Song", "versionLabel": labels[index], "score": {} if beside is None else {"barsBeside": beside}}
                for index, beside in enumerate(besides)]
    data = json.dumps({"versions": versions})
    return _run_node(
        f"""
const song="{"a" * 32}",library={{versionKinds:[],unassigned:[],compositions:[{{id:song,title:"Song",comparisonUrl:"/api/compositions/"+song+"/comparison",arrangements:[]}}]}};
t.setFetch(async url=>({{ok:true,status:200,json:async()=>url.includes("comparison")?{data}:library}}));
await loadLibrary();
const button={{dataset:{{action:"compare-versions",songId:song,url:"/api/compositions/"+song+"/comparison",focusKey:"k"}}}};button.closest=()=>button;
await t.getListener("#library","click")({{target:button}});
console.log(JSON.stringify({{html:t.getElement("#library").innerHTML}}));
"""
    )["html"]


def part(bars, other, together: bool = False, chords: list | None = None) -> dict:
    return {"together": together, "bars": bars, "otherBars": other, "otherChords": chords or []}


def test_the_page_says_it_in_words_with_links_to_both_scores() -> None:
    chords = [{"bar": 9, "otherBar": 5, "chords": ["F"], "otherChords": ["Am", "<b>"]}]
    html = shown(None, {"jobId": "job0", "truncated": False, "parts": [
        part([1, 4], [1, 4], True), part([5, 8], None), part([9, 12], [5, 8], True, chords), part(None, [9, 9]), part([13, 14], [10, 12]),
    ]})
    assert '<h4 id="beside-' + "a" * 32 + '-1">Bars of “Live”</h4>' in html
    assert '<a href="/jobs/job1/notation?bars=1-4">Bars 1 to 4</a> are <a href="/jobs/job0/notation?bars=1-4">the same bars</a> in “Album”' in html
    assert '<a href="/jobs/job0/notation?bars=5-8">Bars 5 to 8</a> of “Album” are left out in this version' in html
    assert '<a href="/jobs/job1/notation?bars=5-8">Bars 5 to 8</a> are <a href="/jobs/job0/notation?bars=9-12">bars 9 to 12</a> of “Album”' in html
    assert 'Other chords: <a href="/jobs/job1/notation?bars=5-5">bar 5</a> has Am &lt;b&gt;, <a href="/jobs/job0/notation?bars=9-9">bar 9</a> of “Album” F' in html
    assert '<a href="/jobs/job1/notation?bars=9-9">Bar 9</a> is extra in this version' in html
    assert "of “Album” do not sound alike" in html and "so listen to both" in html


def test_a_draft_that_counts_twice_as_fast_is_named() -> None:
    beside = {"jobId": "job0", "truncated": False, "parts": [part([1, 4], [1, 8], True)]}
    later = shown(None, {**beside, "twiceAsFast": "job1"})
    assert "The draft of “Live” counts twice as fast, so two of its bars are one bar of “Album”." in later
    assert ">Bars 1 to 8</a> are <a" in later and ">bars 1 to 4</a> of “Album”" in later
    first = shown(None, {**beside, "twiceAsFast": "job0"})
    assert "The draft of “Album” counts twice as fast, so two of its bars are one bar of “Live”." in first
    assert "twice as fast" not in shown(None, {**beside, "twiceAsFast": None})


def test_versions_that_do_not_match_say_so() -> None:
    html = shown(None, {"jobId": "job0", "parts": None, "truncated": False}, labels=("Live", "Live", None))
    assert "could not be matched with those of the first version." in html
    assert "bars-beside" not in shown(None, None)
