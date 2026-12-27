"""Which bars of two versions of a song belong together (Cycle 307)."""

from __future__ import annotations

import copy
import json
import random

from app.library import compare_bars_of_versions
from app.version_bars import Beside, MIN_RUN, bar_signs, compare_bars
from test_frontend_score import _run_node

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
