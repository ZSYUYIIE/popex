"""A line that was not heard can be written (Cycle 363)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.score_artifacts import validate_score_artifact
from app.score_corrections import apply_corrections, new_operation, open_lines
from test_harmony_api import make_settings
from test_old_drafts import _draft
from test_roll_corrections import SONG, _roll
from test_score_corrections import add, build, client_for, saved
from test_score_percussion import _musicxml_parts
from test_score_tablature import create_stem_job


def low_e(line: str) -> dict:
    return {"op": "add_note", "measureIndex": 0, "beat": 1.0, "durationBeats": 1, "midiNote": 40, "line": line}


def without(draft: dict, *lines: str) -> dict:
    """The draft as if these lines had never been heard."""
    gone = [
        new_operation({"op": "delete_note", "target": {"noteId": note["id"]}})
        for measure in draft["measures"] for note in measure["notes"] if note["sourceKind"] in lines
    ]
    bare, _report = apply_corrections(draft, gone)
    bare["rhythmGrids"] = [grid for grid in bare["rhythmGrids"] if grid["sourceKind"] not in lines]
    return bare


def lines_of(draft: dict) -> set[str]:
    return {grid["sourceKind"] for grid in draft["rhythmGrids"]}


def test_only_lines_of_the_same_kind_of_draft_are_offered() -> None:
    def offered(*kinds: str) -> list[str]:
        return open_lines({"rhythmGrids": [{"sourceKind": kind} for kind in kinds], "measures": []})

    assert offered("mix_chords") == ["mix_melody", "mix_bass"] and offered("mix_melody", "mix_bass", "mix_chords") == []
    assert offered("other") == ["vocals", "bass"] and offered("bass", "vocals") == ["other"]
    # One voice alone is the tune; a score in which nothing was heard can have every line of a mix.
    assert offered("full_mix") == ["mix_bass", "mix_chords"] and offered() == ["mix_melody", "mix_bass", "mix_chords"]
    # Scores from before each line had its rhythm keep the lines they have.
    assert open_lines({"measures": []}) == []


@pytest.mark.parametrize("version", (8, 11, 12, 19, 22, 27))
def test_a_new_bass_line_makes_a_valid_score_in_every_version(version: int) -> None:
    draft = _draft(version)
    stems = lines_of(draft) & {"vocals", "bass", "other"}
    line = "bass" if stems else "mix_bass"
    bare = without(draft, line)
    corrected, report = apply_corrections(bare, [new_operation(low_e(line))])
    assert not report["notApplicable"] and line in lines_of(corrected) and line not in lines_of(bare)
    validate_score_artifact(corrected)
    note = next(note for note in corrected["measures"][0]["notes"] if note.get("added"))
    # The bass has tablature unless the musician chose otherwise, also when the first note has just come.
    assert (note["tab"]["instrument"], note["tab"]["status"]) == ("bass", "assigned")
    assert corrected["layers"]["tablature"]["status"] == "included"


def test_a_swung_song_stays_swung_with_a_new_line() -> None:
    bare = without(_draft(27), "mix_bass", "bass")
    line = next(line for line in open_lines(bare) if line in {"mix_bass", "bass"})
    bare["timing"]["swing"] = {"ratio": 0.66, "swungOnsets": 40, "straightOnsets": 2}
    corrected, _report = apply_corrections(bare, [new_operation(low_e(line))])
    assert next(grid for grid in corrected["rhythmGrids"] if grid["sourceKind"] == line)["reason"] == "swing"


def test_a_note_can_open_the_melody_by_moving_there() -> None:
    draft = _draft(27)
    tune, chords = ("vocals", "other") if "other" in lines_of(draft) else ("mix_melody", "mix_chords")
    bare = without(draft, tune)
    note = next(note for measure in bare["measures"] for note in measure["notes"] if note["sourceKind"] == chords)
    corrected, report = apply_corrections(
        bare, [new_operation({"op": "set_line", "target": {"noteId": note["id"]}, "line": tune})])
    assert not report["notApplicable"] and report["notes"][note["id"]]["line"] == chords
    validate_score_artifact(corrected)
    assert {"lead-vocal", "melody"} & {part["id"] for part in corrected["scoreParts"]}


def test_a_deleted_bass_line_comes_back_with_its_tablature() -> None:
    draft = _draft(27)
    line = "bass" if "bass" in lines_of(draft) else "mix_bass"
    gone = [new_operation({"op": "delete_note", "target": {"noteId": note["id"]}})
            for measure in draft["measures"] for note in measure["notes"] if note["sourceKind"] == line]
    corrected, _report = apply_corrections(draft, [*gone, new_operation(low_e(line))])
    note = next(note for note in corrected["measures"][0]["notes"] if note.get("added"))
    assert note["tab"]["status"] == "assigned"


def test_the_new_line_is_in_every_download_until_it_is_undone(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_stem_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        before = saved(client, job_id)
        line = before["openLines"][0]
        url = f"/api/jobs/{job_id}/score/saved/download?format="
        sheet, midi = client.get(url + "musicxml").text, client.get(url + "midi").content
        response = add(client, job_id, 0, {**low_e(line), "midiNote": 72})
        assert response.status_code == 200, response.text
        after = saved(client, job_id)
        assert line not in after["openLines"] and len(after["exportParts"]) == len(before["exportParts"]) + 1
        assert len(_musicxml_parts(client.get(url + "musicxml").text)) == len(_musicxml_parts(sheet)) + 1
        assert client.get(url + "midi").content != midi
        assert client.post(f"/api/jobs/{job_id}/score/corrections/undo", json={"expectedRevision": 1}).status_code == 200
        assert client.get(url + "musicxml").text == sheet


def test_the_page_offers_new_lines_and_says_so() -> None:
    song = json.loads(json.dumps(SONG).replace("mix_melody", "mix_chords"))
    song["rhythmGrids"] = [{"sourceKind": "mix_chords", "unit": "eighth"}]
    song["openLines"] = ["mix_melody", "mix_bass"]
    result = _roll(f"const alone={json.dumps(song)};" + """
t.setDetail("s",alone);R.rollChoices.set("s","low");const chosen=R.renderRollPanel(job,alone),move=R.rollOperation(alone,alone.measures[0].notes[0],"tune");
R.rollChoices.clear();R.rollPlaces.set("s",{midi:40,measureIndex:0,beat:1,durationBeats:1,line:"mix_chords"});const place=R.renderRollPanel(job,alone);
const bare={...alone,openLines:["mix_melody","mix_bass","mix_chords"],rhythmGrids:[],measures:alone.measures.map(bar=>({...bar,notes:[]}))};
console.log(JSON.stringify({chosen,move,place,likely:[40,52,72].map(midi=>R.likelyLine(bare,{midi,measureIndex:0,beat:0}))}));
""")
    assert result["move"]["operation"]["line"] == "mix_melody" and ">To the melody</button>" in result["chosen"]
    assert '<option value="mix_bass">bass (new line)</option>' in result["place"]
    assert '<option value="mix_chords" selected>accompaniment</option>' in result["place"]
    # Without any note to go by, the pitch says which line is meant.
    assert result["likely"] == ["mix_bass", "mix_chords", "mix_melody"]
