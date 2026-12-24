"""The written notes of a score can be heard, in the recording's own time (Cycle 120)."""

from __future__ import annotations

import io
import json

import numpy as np
import pytest
import soundfile as sf

from app import score_audio
from app.score_audio import (
    SAMPLE_RATE, ScoreAudioError, count_times, mix_count, mix_together, one_part, recording_without, score_audio_file,
    score_sound, stem_of_part,
)
from test_frontend_score import _run_node
from test_harmony_api import make_settings
from test_score_corrections import EDIT_DETAIL, EDIT_JOB, add, build, client_for, notes_of, saved, score_file_digest
from test_score_notation_audio import audio_node
from test_score_percussion import create_drum_job


def note(midi, start, end, source="mix_melody"):
    return {"midiNote": midi, "quantizedBeat": start, "quantizedEndBeat": end, "sourceKind": source}


def hit(voice, beat, **more):
    return {"broadVoice": voice, "quantizedBeat": beat, "notation": "notated", "strength": 0.8, **more}


def score(*bars, meter=4, swing=None):
    """Bars of ``(start, end, notes, hits, beats)``; times in seconds, positions in beats of the song."""
    measures = []
    for start, end, notes, hits, beats in bars:
        measures.append({"startSeconds": start, "endSeconds": end, "notes": notes, "percussionHits": hits,
                         **({"beats": beats} if beats < meter else {})})
    return {"timing": {"beatsPerMeasure": meter, **({"swing": {"ratio": swing}} if swing else {})}, "measures": measures}


def loud(sound, start, end):
    piece = sound[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)]
    return float(np.sqrt(np.mean(piece**2)))


def pitch(sound, start, end):
    piece = sound[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)]
    spectrum = np.abs(np.fft.rfft(piece * np.hanning(len(piece)), 1 << 17))
    return 69 + 12 * np.log2(np.argmax(spectrum) * SAMPLE_RATE / (1 << 17) / 440)


# -- sound -----------------------------------------------------------------------


def test_a_note_sounds_where_its_bar_is_in_the_recording() -> None:
    # The second bar is played slower than the first, and the third is far away.
    sound = score_sound(score((1.0, 3.0, [], [], 4), (3.0, 7.0, [note(69, 5, 6)], [], 4), (9.0, 11.0, [note(60, 8, 10)], [], 4)))
    assert loud(sound, 0, 3.99) == 0.0
    assert pitch(sound, 4.05, 4.95) == pytest.approx(69, abs=0.1)
    assert loud(sound, 5.1, 8.99) == 0.0
    assert pitch(sound, 9.05, 9.95) == pytest.approx(60, abs=0.1)
    assert len(sound) == 12 * SAMPLE_RATE


def test_a_note_held_into_a_later_bar_ends_there() -> None:
    sound = score_sound(score((0.0, 2.0, [note(60, 3, 6)], [], 4), (4.0, 6.0, [], [], 4)))
    assert loud(sound, 1.55, 4.9) > 0.01 and loud(sound, 5.1, 6.9) == 0.0


def test_a_short_bar_is_not_stretched() -> None:
    # A bar of two beats lasts one second here, like half of the bar before it.
    sound = score_sound(score((0.0, 2.0, [], [], 4), (2.0, 3.0, [note(60, 5, 8)], [], 2), (3.0, 5.0, [note(67, 8, 9)], [], 4)))
    assert loud(sound, 2.0, 2.49) == 0.0 and pitch(sound, 2.55, 2.95) == pytest.approx(60, abs=0.2)
    assert pitch(sound, 3.1, 3.45) == pytest.approx(67, abs=0.2)


def test_swung_offbeats_are_played_late() -> None:
    sound = score_sound(score((0.0, 4.0, [note(60, 0.5, 1)], [], 4), swing=2 / 3))
    assert loud(sound, 0, 0.66) == 0.0 and loud(sound, 0.7, 0.9) > 0.01


def test_a_score_that_starts_before_the_recording_loses_only_that_beginning() -> None:
    sound = score_sound(score((-0.5, 1.5, [note(60, 0, 2)], [hit("low_drum", 0)], 4)))
    assert loud(sound, 0.0, 0.4) > 0.01 and loud(sound, 0.6, 1.0) == 0.0


@pytest.mark.parametrize("voice", ["low_drum", "mid_drum", "tom_like", "closed_high_frequency",
                                   "open_high_frequency", "cymbal_like", "unresolved_percussion"])
def test_every_drum_voice_sounds_and_a_hit_that_is_not_written_does_not(voice) -> None:
    assert loud(score_sound(score((0.0, 2.0, [], [hit(voice, 1)], 4))), 0.5, 0.55) > 0.005
    assert loud(score_sound(score((0.0, 2.0, [], [hit(voice, 1, notation="collapsed")], 4))), 0, 2) == 0.0


def test_together_puts_the_recording_left_and_the_notes_right_equally_loud() -> None:
    time = np.arange(2 * SAMPLE_RATE) / SAMPLE_RATE
    notes, song = 0.02 * np.sin(2 * np.pi * 440 * time), 0.5 * np.sin(2 * np.pi * 220 * time[:SAMPLE_RATE])
    left, right = mix_together(notes, song).T
    assert pitch(left, 0, 1) == pytest.approx(57, abs=0.1) and pitch(right, 0, 1) == pytest.approx(69, abs=0.1)
    assert loud(left, 0, 1) == pytest.approx(loud(right, 0, 1), rel=0.1)
    assert len(left) == 2 * SAMPLE_RATE


def test_bars_without_usable_times_are_refused() -> None:
    for start, end in ((1.0, 1.0), (0.0, float("nan")), (0.0, 1e6)):
        with pytest.raises(ScoreAudioError):
            score_sound(score((start, end, [], [], 4)))


def test_a_first_bar_cut_off_by_the_start_of_the_recording_is_not_squeezed() -> None:
    # Two beats of bar 1 come before the recording; bar 2 has half a second per beat.
    bars = score((0.0, 1.0, [note(60, 2, 3)], [], 4), (1.0, 3.0, [], [], 4))
    assert loud(score_sound(bars), 0.05, 0.45) > 0.01 and loud(score_sound(bars), 0.6, 0.95) == 0.0
    assert [round(at, 3) for at, _first in count_times(bars)] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    assert [first for _at, first in count_times(bars)] == [False, False, True, False, False, False]


# -- the count -------------------------------------------------------------------


def test_the_count_clicks_on_every_beat_and_higher_on_the_first() -> None:
    bars = score((0.0, 2.0, [], [], 4), (2.0, 3.0, [], [], 2), (3.0, 5.0, [], [], 4))
    assert [at for at, first in count_times(bars) if first] == [0.0, 2.0, 3.0]
    assert len(count_times(bars)) == 10
    sound = mix_count(bars, np.zeros(SAMPLE_RATE))
    assert pitch(sound, 2.0, 2.05) > pitch(sound, 2.5, 2.55) + 5
    assert loud(sound, 2.1, 2.45) < 0.001 < loud(sound, 2.0, 2.05)
    assert len(sound) == 6 * SAMPLE_RATE  # the bars go on after a recording that is too short


def test_six_eight_is_counted_in_two() -> None:
    bars = score((0.0, 1.5, [], [], 3), (1.5, 3.0, [], [], 3), meter=3)
    bars["timing"]["compound"] = True
    assert [at for at, _first in count_times(bars)] == [0.0, 0.75, 1.5, 2.25]


def test_the_count_is_heard_through_the_music() -> None:
    time = np.arange(4 * SAMPLE_RATE) / SAMPLE_RATE
    for level in (0.01, 0.5):
        music = level * np.sin(2 * np.pi * 220 * time)
        sound = mix_count(score((0.0, 4.0, [], [], 4)), music)
        assert np.abs(sound).max() > 2 * level


# -- files -----------------------------------------------------------------------


def test_the_file_is_made_once_and_only_the_newest_are_kept(tmp_path) -> None:
    first = score_audio_file(score((0.0, 1.0, [note(60, 0, 1)], [], 4)), tmp_path, "written")
    made = first.stat().st_ino
    assert score_audio_file(score((0.0, 1.0, [note(60, 0, 1)], [], 4)), tmp_path, "written") == first
    assert first.stat().st_ino == made
    names = [score_audio_file(score((0.0, 1.0, [note(midi, 0, 1)], [], 4)), tmp_path, "written") for midi in range(61, 70)]
    kept = sorted((tmp_path / "playback").iterdir())
    assert len(kept) == 6 and names[-1] in kept and first not in kept


def test_together_needs_the_recording(tmp_path) -> None:
    with pytest.raises(ScoreAudioError):
        score_audio_file(score((0.0, 1.0, [note(60, 0, 1)], [], 4)), tmp_path, "together")
    assert not (tmp_path / "playback").exists()


# -- the app ---------------------------------------------------------------------


def test_the_app_plays_the_corrected_score_and_changes_nothing(tmp_path) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    recording = settings.exports_dir / job_id / "analysis.wav"
    recording.parent.mkdir(parents=True, exist_ok=True)
    sf.write(recording, np.zeros(44100, "float32"), 44100)
    url = f"/api/jobs/{job_id}/score/saved/audio"
    with client_for(settings) as client:
        assert client.get(url + "?sound=written").status_code == 404
        build(client, job_id)
        digest = score_file_digest(settings, job_id)
        before = client.get(url + "?sound=written")
        assert before.status_code == 200 and before.headers["content-type"] == "audio/wav"
        sound, rate = sf.read(io.BytesIO(before.content))
        assert rate == SAMPLE_RATE and sound.ndim == 1 and np.abs(sound).max() == pytest.approx(0.85, abs=0.01)
        part = client.get(url + "?sound=written", headers={"Range": "bytes=100-199"})
        assert part.status_code == 206 and part.content == before.content[100:200]
        count = client.get(url + "?sound=count")
        assert count.status_code == 200 and count.content != before.content
        both, _rate = sf.read(io.BytesIO(client.get(url + "?sound=together").content))
        assert both.ndim == 2

        first = notes_of(saved(client, job_id))[0]
        assert add(client, job_id, 0, {"op": "set_pitch", "target": {"noteId": first["id"]}, "midiNote": first["midiNote"] + 1}).status_code < 300
        assert client.get(url + "?sound=written").content != before.content
        assert client.get(url + "?sound=written&view=original").content == before.content
        assert score_file_digest(settings, job_id) == digest
        for wrong in ("", "?sound=mp3", "?sound=../analysis"):
            assert client.get(url + wrong).status_code == 422
        assert client.get(f"/api/jobs/{'0' * 32}/score/saved/audio?sound=written").status_code == 404


def test_a_failure_leaves_the_score_alone(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    with client_for(settings) as client:
        build(client, job_id)
        answer = client.get(f"/api/jobs/{job_id}/score/saved/audio?sound=together")
        assert answer.status_code == 500 and "score and its downloads are unchanged" in answer.json()["detail"]
        assert str(settings.exports_dir) not in answer.text
        assert client.get(f"/api/jobs/{job_id}/score/saved").status_code == 200


# -- the pages -------------------------------------------------------------------


def test_the_review_offers_the_written_notes_once_there_is_a_score() -> None:
    result = _run_node(
        f"""
const before=t.renderScore({json.dumps(EDIT_JOB)});
t.setDetail("edit", {json.dumps(EDIT_DETAIL)});
const html=t.renderScore({json.dumps(EDIT_JOB)});
console.log(JSON.stringify({{before,html}}));
"""
    )
    assert '<option value="written">Written notes</option>' in result["html"]
    assert '<option value="together">Recording left, written notes right</option>' in result["html"]
    assert '<option value="count">Recording with a count</option>' in result["html"]
    assert "Written notes</option>" not in result["before"]


WRITTEN = 'value.writtenUrl="/api/jobs/"+value.jobId+"/score/saved/audio?view=corrected&v=2026.3";'


def test_the_notation_page_goes_on_from_the_same_moment_in_another_sound() -> None:
    result = audio_node(WRITTEN + '''
review.setScore(value);const first=audio.src;await review.playRange(2);audio.currentTime=2.5;
get("notation-sound").value="written";await review.changeSound();
const now={src:audio.src,time:audio.currentTime,paused:audio.paused,position:report().position};
audio.currentTime=4;audio.fire("timeupdate");
console.log(JSON.stringify({first,now,stopped:audio.paused}));
''')
    assert result["first"].endswith("/files/analysis.wav")
    assert result["now"]["src"].endswith("&v=2026.3&sound=written")
    assert result["now"]["time"] == 2.5 and not result["now"]["paused"] and result["now"]["position"] == "Playing bar 2"
    assert result["stopped"]  # bar 2 still ends where it ends


def test_the_notation_plays_slower_whatever_the_sound() -> None:
    result = audio_node(WRITTEN + '''
review.setScore(value);get("notation-speed").value="0.75";get("notation-speed").fire("change");
console.log(JSON.stringify([audio.playbackRate,audio.defaultPlaybackRate]));
''')
    assert result == [0.75, 0.75]


def test_another_sound_does_not_start_playing_by_itself() -> None:
    result = audio_node(WRITTEN + '''
review.setScore(value);get("notation-sound").value="together";await review.changeSound();
console.log(JSON.stringify({src:audio.src,calls:audio.playCalls,message:report().message}));
''')
    assert result["src"].endswith("&sound=together") and result["calls"] == 0
    assert result["message"] == "Now hearing the recording on the left and the written notes on the right."


@pytest.mark.parametrize("url", ["https://evil.test/a.wav", "/api/jobs/" + "b" * 32 + "/score/saved/audio?view=corrected&v=1",
                                 "/api/jobs/" + "a" * 32 + "/score/saved/audio?view=corrected&v=1&sound=x"])
def test_only_this_score_s_own_notes_are_played(url) -> None:
    result = audio_node(f'''
value.writtenUrl={url!r};review.setScore(value);get("notation-sound").value="written";await review.changeSound();
console.log(JSON.stringify({{src:audio.src,off:get("notation-sound").disabled}}));
''')
    assert result["src"].endswith("/files/analysis.wav") and result["off"]


def test_the_version_is_part_of_the_name(tmp_path, monkeypatch) -> None:
    document = score((0.0, 1.0, [note(60, 0, 1)], [], 4))
    first = score_audio_file(document, tmp_path, "written")
    monkeypatch.setattr(score_audio, "SCORE_AUDIO_VERSION", "score-audio-v0")
    assert score_audio_file(document, tmp_path, "written") != first


# -- one part, or all but one ----------------------------------------------------


def band():
    """A tune, a bass written with tablature, chords and a drum, each on its own beat of one long bar."""
    bass = {**note(40, 1, 2, "bass"), "tab": {"instrument": "bass", "status": "assigned", "string": 4, "fret": 0}}
    document = score((0.0, 8.0, [note(76, 0, 1, "vocals"), bass, note(60, 2, 3, "other")], [hit("low_drum", 3)], 4))
    document["scoreParts"] = [{"id": "lead-vocal"}, {"id": "accompaniment"}]
    return document


@pytest.mark.parametrize("part, beat, stem", [("lead-vocal", 0, "vocals"), ("bass-tab", 1, "bass"), ("accompaniment", 2, "other"), ("drums", 3, "drums")])
def test_a_part_is_heard_alone_or_left_out(part, beat, stem) -> None:
    def sounding(document):
        sound = score_sound(document)
        return [number for number in range(4) if loud(sound, 2 * number + 0.06, 2 * number + 0.2) > 0.005]

    document = band()
    before = json.dumps(document)
    assert sounding(document) == [0, 1, 2, 3]
    assert sounding(one_part(document, part, "only")) == [beat]
    assert sounding(one_part(document, part, "without")) == [number for number in range(4) if number != beat]
    assert stem_of_part(document, part) == stem
    assert json.dumps(document) == before


def test_a_line_of_a_full_mix_has_no_stem() -> None:
    document = score((0.0, 2.0, [note(76, 0, 1, "mix_melody"), note(60, 0, 1, "mix_chords")], [], 4))
    assert stem_of_part({**document, "scoreParts": []}, "melody") is None
    assert stem_of_part(document, "combined") is None and stem_of_part(document, "nothing") is None


def test_the_recording_without_a_part_is_the_other_stems_as_loud_as_they_are(tmp_path) -> None:
    time = np.arange(SAMPLE_RATE) / SAMPLE_RATE
    levels = {"vocals": (0.2, 440), "bass": (0.3, 110), "drums": (0.1, 1760), "other": (0.25, 660)}
    stems = {}
    for kind, (level, frequency) in levels.items():
        stems[kind] = tmp_path / f"{kind}.wav"
        sf.write(stems[kind], np.stack([level * np.sin(2 * np.pi * frequency * time)] * 2, axis=1), SAMPLE_RATE)
    path = recording_without(stems, "bass", tmp_path)
    heard, rate = sf.read(path)
    assert rate == SAMPLE_RATE and heard.shape == (SAMPLE_RATE, 2)
    spectrum = np.abs(np.fft.rfft(heard[:, 0])) * 2 / SAMPLE_RATE
    for kind, (level, frequency) in levels.items():
        assert spectrum[frequency] == pytest.approx(0.0 if kind == "bass" else level, abs=0.01)
    assert recording_without(stems, "bass", tmp_path) == path
    assert recording_without(stems, "drums", tmp_path) != path
    with pytest.raises(ScoreAudioError):
        recording_without({"bass": stems["bass"]}, "bass", tmp_path)


def test_stems_louder_than_full_scale_together_are_turned_down_not_cut(tmp_path) -> None:
    stems = {}
    for kind in ("vocals", "bass", "drums", "other"):
        stems[kind] = tmp_path / f"{kind}.wav"
        sf.write(stems[kind], 0.8 * np.sin(2 * np.pi * 100 * np.arange(8000) / 8000), 8000)
    heard, _rate = sf.read(recording_without(stems, "other", tmp_path))
    assert np.abs(heard).max() == pytest.approx(1.0, abs=0.001)
    assert np.sqrt(np.mean(heard**2)) == pytest.approx(2**-0.5, abs=0.01)


def test_the_app_plays_one_part_of_the_score_and_of_its_stems(tmp_path, monkeypatch) -> None:
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    url = f"/api/jobs/{job_id}/score/saved"
    with client_for(settings) as client:
        build(client, job_id)
        parts = {item["id"]: item for item in client.get(url).json()["exportParts"]}
        assert "drums" in parts and all(item["stem"] is None for item in parts.values())
        whole, only, without = (client.get(f"{url}/audio?sound=written{more}") for more in ("", "&part=drums&hear=only", "&part=drums&hear=without"))
        assert whole.status_code == only.status_code == without.status_code == 200
        assert len({whole.content, only.content, without.content}) == 3
        for wrong in ("sound=written&part=drums", "sound=written&hear=only", "sound=written&part=drums&hear=both", "sound=recording", "sound=count&part=drums&hear=only"):
            assert client.get(f"{url}/audio?{wrong}").status_code == 422
        assert client.get(f"{url}/audio?sound=written&part=../x&hear=only").status_code == 404
        # Not separated: there is nothing to take apart.
        assert client.get(f"{url}/audio?sound=recording&part=drums&hear=without").status_code == 404

        stems = {}
        for kind in ("vocals", "bass", "drums", "other"):
            stems[kind] = tmp_path / f"{kind}.wav"
            sf.write(stems[kind], np.full(800, 0.1), 8000)
        monkeypatch.setattr("app.main._stem_artifact_or_http_error", lambda job, kind, *_: type("Stem", (), {"path": stems[kind]}))
        assert client.get(f"{url}/audio?sound=recording&part=drums&hear=only").content == stems["drums"].read_bytes()
        rest, _rate = sf.read(io.BytesIO(client.get(f"{url}/audio?sound=recording&part=drums&hear=without").content))
        assert rest.max() == pytest.approx(0.3, abs=0.001)


SELECT = '''
class Group{constructor(){this.items=[]}append(item){this.items.push(item)}remove(){choice.group=null}}
global.document={createElement:()=>new Group()};
const choice=get("notation-sound");choice.querySelector=()=>choice.group||null;choice.append=group=>{choice.group=group};
const offered=()=>choice.group?.items.map(item=>item.textContent)||[];
'''


def test_the_notation_offers_the_shown_part_and_leaves_it_out() -> None:
    result = audio_node(WRITTEN + SELECT + '''
review.setScore(value);const full=offered();
review.setScore({...value,part:{id:"bass-line",name:"Bass line (draft)",stem:true}});
const stem=offered(),label=choice.group.label;
choice.value="without:recording";await review.changeSound();const heard=[audio.src,report().message];
review.setScore({...value,part:{id:"melody",name:"Melody (from the full mix, draft)",stem:false}});
const next=[choice.value,audio.src,offered().length];
review.setScore(value);
console.log(JSON.stringify({full,stem,label,heard,next,last:[choice.value,audio.src]}));
''')
    assert result["full"] == []
    assert result["label"] == "Bass line"
    assert result["stem"] == ["Only bass line: recording", "Without bass line: recording", "Only bass line: written notes",
                              "Without bass line: written notes", "Both, only bass line notes right"]
    assert result["heard"][0].endswith("&sound=recording&part=bass-line&hear=without")
    assert result["heard"][1] == "Now hearing the recording without the bass line."
    # A line without a stem goes on with the written notes, the full score with all of them.
    assert result["next"][0] == "without:written" and result["next"][1].endswith("&sound=written&part=melody&hear=without")
    assert result["next"][2] == 3
    assert result["last"][0] == "written" and result["last"][1].endswith("&sound=written")


def test_a_part_with_an_odd_name_is_not_asked_for() -> None:
    result = audio_node(WRITTEN + SELECT + '''
review.setScore({...value,part:{id:"../x",name:"x",stem:true}});choice.value="only:written";await review.changeSound();
console.log(JSON.stringify([offered(),audio.src]));
''')
    assert result[0] == [] and result[1].endswith("/files/analysis.wav")
