"""The numbers of the contributor script that measures whole drafts (Cycle 225). No song and no audio is needed."""

from __future__ import annotations

from pathlib import Path
import random
import struct
import sys

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from measure_pop_songs import (  # noqa: E402
    TUNE_CHANNEL, _fifths, _known_chord, arrange, beats_fit, compare, divides_in_three, drum_pattern, found_and_right, in_thirds, known_chords, real_drummer,
    recording, songs, strokes,
)

BEATS = [0.5 + index * 0.5 for index in range(17)]
SONG = {
    "beats": BEATS, "downbeats": BEATS[::4], "end": BEATS[-1], "key": "G:maj",
    "chords": [(0.5, 4.5, "G:maj"), (4.5, 6.5, "E:min7/G"), (6.5, 8.5, "C:sus4")],
    "melody": [(0.5, 0.9, 79, 90), (1.0, 1.4, 81, 90), (1.25, 1.4, 83, 90)],
    "bass": [(0.5, 2.0, 43, 88)], "accompaniment": [(0.5, 2.4, 59, 70), (0.5, 2.4, 62, 70)],
    "drums": [(0.5, 36, 100), (0.5, 42, 80), (1.0, 38, 100), (1.0, 42, 80)],
}


def note(kind: str, start: float, midi: int, beat: float) -> dict:
    return {"sourceKind": kind, "startSeconds": start, "midiNote": midi, "quantizedBeat": beat}


def hit(voice: str, start: float) -> dict:
    return {"broadVoice": voice, "rawTimeSeconds": start}


def score(shift: float = 0.0, tempo: float = 120.0) -> dict:
    first = [
        note("mix_melody", 0.51, 79, 0), note("mix_melody", 1.01, 81, 1), note("mix_melody", 1.26, 83, 2),
        note("mix_bass", 0.5, 43, 0), note("mix_bass", 1.5, 43, 2), note("mix_chords", 0.52, 59, 0),
    ]
    symbols = ["G", "G", "Em", "C"]
    return {
        "timing": {"tempoBpm": tempo, "beatsPerMeasure": 4}, "tonality": {"keySignature": {"fifths": 1}},
        "measures": [
            {"measureIndex": bar, "startSeconds": 0.5 + 2 * bar + shift, "endSeconds": 2.5 + 2 * bar + shift,
             "chordSymbol": symbols[bar], "chordChanges": [], "notes": first if bar == 0 else [],
             "percussionHits": [hit("low_drum", 0.51), hit("mid_drum", 0.5), hit("closed_high_frequency", 1.02)] if bar == 0 else []}
            for bar in range(4)
        ],
    }


def test_a_draft_is_compared_with_what_was_played() -> None:
    found = compare(score(), SONG)
    assert (found["tempo"], found["bars"], found["key"], found["chords"]) == (100, 100, 100, 100)
    assert (found["melody right"], found["melody found"]) == (100, 100)
    assert (found["bass right"], found["bass found"]) == (50, 100)
    assert (found["accompaniment right"], found["accompaniment found"]) == (100, 50)
    # The bass drum and one hi-hat are right; the snare is written where the bass drum played.
    assert (found["drums right"], found["drums found"]) == (pytest.approx(200 / 3), 50)
    assert found["rhythm"] == pytest.approx(80)  # the third melody note is written half a beat late


def test_bars_half_a_beat_off_and_a_double_tempo_count_as_wrong() -> None:
    found = compare(score(shift=0.25, tempo=240), SONG)
    assert (found["tempo"], found["bars"], found["rhythm"]) == (0, 0, 0)


def in_twelve_eight(first: float = 1 / 3, second: float = 2 / 3) -> dict:
    """The song with an accompaniment on every beat and at two places after it, in beats."""
    places = [beat + part for beat in range(16) for part in (0, first, second)]
    return {**SONG, "melody": [], "accompaniment": [(0.5 + place / 2, 0.6 + place / 2, 59, 70) for place in places]}


def bars_of(quarters: int, seconds: float) -> dict:
    """An empty score in 6/8 or 12/8, whose bars last so long."""
    count = round(8 / seconds)
    return {
        "timing": {"tempoBpm": 180.0, "beatsPerMeasure": quarters, "compound": True}, "tonality": None,
        "measures": [
            {"measureIndex": bar, "startSeconds": 0.5 + seconds * bar, "endSeconds": 0.5 + seconds * (bar + 1), "chordChanges": [],
             "notes": [], "percussionHits": []} for bar in range(count)
        ],
    }


def test_a_song_in_twelve_eight_may_be_written_in_threes() -> None:
    song = in_twelve_eight()
    assert divides_in_three(song)
    for written in (bars_of(6, 2.0), bars_of(3, 1.0)):
        assert (compare(written, song)["tempo"], compare(written, song)["bars"]) == (100, 100)
    twice = bars_of(3, 0.5)
    twice["timing"]["tempoBpm"] = 360.0
    assert compare(twice, song)["tempo"] == 0 and compare(twice, song)["bars"] < 100
    assert compare(score(), song)["tempo"] == 100  # triplets in 4/4 are right too


def test_other_songs_may_not_be_written_in_threes() -> None:
    straight, shuffle = in_twelve_eight(0.25, 0.5), in_twelve_eight(2 / 3, 2 / 3)
    assert not divides_in_three(straight) and not divides_in_three(shuffle) and not divides_in_three(SONG)
    assert compare(bars_of(6, 2.0), straight)["tempo"] == 0


def test_the_written_place_follows_the_metre_of_the_score() -> None:
    in_two = score()
    in_two["timing"]["beatsPerMeasure"] = 2
    in_two["measures"] = [
        {**in_two["measures"][0], "measureIndex": bar, "startSeconds": 0.5 + bar, "endSeconds": 1.5 + bar,
         "notes": [note("mix_bass", 0.5, 43, 2)] if bar == 1 else []}
        for bar in range(4)
    ]
    assert compare(in_two, SONG)["rhythm"] == 0
    in_two["measures"][1]["notes"] = [note("mix_melody", 1.01, 81, 1)]
    assert compare(in_two, SONG)["rhythm"] == 100


def test_keys_chords_and_matches() -> None:
    assert [_fifths(key) for key in ("C:maj", "A:min", "Gb:maj", "F#:maj", "F:maj", "E:min", None)] == [0, 0, -6, -6, -1, 1, None]
    assert _known_chord("Bb:min7") == _known_chord("A#:min") and _known_chord("C:sus4") is None and _known_chord("N") is None
    assert found_and_right([1.0, 2.0, 2.02], [1.05, 2.0], 0.07) == pytest.approx(80)


def test_a_published_chord_has_the_third_that_is_played() -> None:
    def chords(name: str, *pitches: int) -> list:
        return known_chords({"chords": [(0.0, 2.0, name)], "melody": [(1.96, 3.0, 64, 90)], "bass": [], "accompaniment": [(0.0, 1.0, pitch, 70) for pitch in pitches]})

    major, minor = (0.0, 2.0, (0, "maj")), (0.0, 2.0, (0, "min"))
    assert chords("C:maj", 60, 63, 67) == chords("C:min", 60, 63, 67) == [minor]
    assert chords("C:maj", 60, 64, 67) == chords("C:min7", 60, 64, 67) == [major]
    # Nothing speaks against the name: no third, or both. The E of the melody only begins as the chord ends.
    assert chords("C:maj", 60, 67) == chords("C:7", 60, 63, 64) == [major]
    assert chords("C:min", 60, 67) == chords("C:min", 60, 63, 64) == [minor]


def test_a_diminished_chord_is_not_a_minor_one() -> None:
    assert _known_chord("C:dim") == _known_chord("C:hdim7/b3") == (0, "other")
    diminished = score()
    diminished["measures"][2]["chordSymbol"] = "Edim"
    song = {**SONG, "chords": [*SONG["chords"][:1], (4.5, 6.5, "E:dim")]}
    assert compare(diminished, song)["chords"] == 100
    assert compare(score(), song)["chords"] == pytest.approx(200 / 3)


def test_no_shuffle_is_played_under_a_song_in_straight_beats() -> None:
    assert in_thirds([0, 0.25, 0.5, 0.75, 1]) == 0 and in_thirds([1 / 3, 2 / 3, 1.34, 2]) == 3
    straight, shuffled = [step / 4 for step in range(40)], [step / 3 for step in range(40)]
    bars = lambda places: [[hit[0] for hit in drum_pattern(random.Random(seed), places)] for seed in range(60)]  # noqa: E731
    assert not any(in_thirds(bar) for bar in bars(straight))
    assert any(in_thirds(bar) for bar in bars(shuffled))  # a song in thirds may have one
    # Where the first pattern fits, it is the one that was always drawn.
    assert sum(a == b for a, b in zip(bars(straight), bars(shuffled))) > 40


def test_a_song_whose_published_beats_are_not_its_own_is_no_test() -> None:
    pick = random.Random(1)
    played = lambda bpm, parts: {  # noqa: E731
        "MELODY": [(at, at + 0.2, 72, 90) for step in range(128 * parts) if pick.random() < 0.6 for at in [step * 60 / bpm / parts]]
    }
    beats = lambda bpm: [beat * 60 / bpm for beat in range(129)]  # noqa: E731
    assert beats_fit(played(120, 4), beats(120)) and beats_fit(played(120, 3), beats(120))
    assert not beats_fit(played(120, 4), beats(138)) and not beats_fit(played(120, 4), beats(127))
    assert not beats_fit({"MELODY": []}, beats(120))  # nothing to tell by


def test_a_sung_note_may_begin_a_little_further_off() -> None:
    late = {**SONG, "melody": [(start - 0.07, end, pitch, velocity) for start, end, pitch, velocity in SONG["melody"]]}
    assert compare(score(), late)["melody found"] == 0
    found = compare(score(), late, sung=True)
    assert (found["melody found"], found["bass found"]) == (100, 100)
    assert compare(score(), {**SONG, "bass": [(0.43, 2.0, 43, 88)]}, sung=True)["bass found"] == 0  # only the singer


def test_the_singer_takes_the_place_of_the_sampled_tune(tmp_path, monkeypatch) -> None:
    played = []

    def silence(messages, _soundfont, folder):
        played.append({message[0] & 0x0F for _time, message in messages})
        sf.write(folder / "part.wav", np.full((44_100, 2), 1e-3), 44_100)
        return folder / "part.wav"

    monkeypatch.setattr("train_melody_line.play", silence)
    song = {**SONG, "melody": [(0.5, 1.5, 69, 90), (2.0, 3.0, 69, 90)]}
    sound, rate = sf.read(recording(song, "001", "none.sf2", tmp_path, sung=True))
    assert {TUNE_CHANNEL} not in played and len(played) == 3
    loud = lambda start, end: float(np.sqrt(np.mean(sound[int(start * rate) : int(end * rate)] ** 2)))  # noqa: E731
    assert loud(2.1, 2.9) > 5 * loud(4.0, 5.0)
    recording(song, "001", "none.sf2", tmp_path)
    assert {TUNE_CHANNEL} in played


def _take(folder: Path, name: str, bpm: int, strokes: list[tuple[float, int, int]]) -> str:
    """Write a drummer's take, in beats, as a MIDI file; return its row of info.csv."""
    events = sorted(event for beat, pitch, velocity in strokes for event in (
        (round(beat * 480), 1, pitch, velocity), (round(beat * 480) + 30, 0, pitch, 0)))
    body, before = b"\x00\xff\x51\x03" + (60_000_000 // bpm).to_bytes(3, "big"), 0
    for tick, _on, pitch, velocity in events:
        wait, before = tick - before, tick
        body += (bytes([wait >> 7 | 128, wait & 127]) if wait > 127 else bytes([wait])) + bytes([0x99, pitch, velocity])
    body += b"\x00\xff\x2f\x00"
    (folder / name).write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(body)) + body)
    return f"{bpm},beat,4-4,{name},{max(beat for beat, _p, _v in strokes) * 60 / bpm:.3f}\n"


def _backbeat(late: float = 0.0) -> list[tuple[float, int, int]]:
    return [
        (bar * 4 + beat + late, pitch, 100) for bar in range(20)
        for beat, pitch in ((0, 36), (1, 38), (2, 36), (3, 38), *((eighth / 2, 22) for eighth in range(8)))
    ]


def test_a_fast_file_is_read_at_its_own_tempo(tmp_path: Path) -> None:
    for bpm in (100, 160):
        _take(tmp_path, "a.mid", bpm, _backbeat())
        starts = sorted({round(note[0], 3) for note in songs.read_midi(tmp_path / "a.mid")[""]})
        assert starts[:3] == pytest.approx([0, 30 / bpm, 60 / bpm], abs=0.002)


def test_a_real_drummer_plays_from_bar_line_to_bar_line(tmp_path: Path) -> None:
    head = "bpm,beat_type,time_signature,midi_filename,duration\n"
    # One take is far too fast, and one starts a beat off, so its snare is on 1 and 3.
    rows = [_take(tmp_path, "fast.mid", 170, _backbeat()), _take(tmp_path, "off.mid", 100, _backbeat(1))]
    (tmp_path / "info.csv").write_text(head + "".join(rows))
    assert real_drummer(tmp_path, random.Random(1), [0, 0.5], 110, 30) == []
    (tmp_path / "info.csv").write_text(head + "".join([*rows, _take(tmp_path, "good.mid", 100, _backbeat())]))
    played = real_drummer(tmp_path, random.Random(1), [0, 0.5], 110, 30)
    assert {round(place % 4, 2) for place, pitch, _velocity in played if pitch == 38} == {1, 3}
    assert {pitch for _place, pitch, _velocity in played} == {36, 38, 42}  # the pad is written as a hi-hat
    assert max(place for place, _pitch, _velocity in played) > 28 * 4  # a short take is played again


def _song_with_bars(folder: Path, lengths: list[int]) -> Path:
    """Half a second to the beat, a chord on every bar line, and the root of it on every beat."""
    folder.mkdir()
    beats = [(0.5 * number, place == 0) for number, place in enumerate(place for length in lengths for place in range(length))]
    beats.append((0.5 * len(beats), True))
    (folder / "beat_midi.txt").write_text("".join(f"{time} 0.0 {float(first)}\n" for time, first in beats))
    lines = [time for time, first in beats if first]
    (folder / "chord_midi.txt").write_text(
        "".join(f"{a} {b} {'C:maj' if number % 2 else 'G:maj'}\n" for number, (a, b) in enumerate(zip(lines, lines[1:])))
    )
    (folder / "key_audio.txt").write_text(f"0.0 {beats[-1][0]} C:maj\n")
    return folder


def test_a_passage_around_a_half_bar(tmp_path: Path, monkeypatch) -> None:
    folder = _song_with_bars(tmp_path / "001", [4] * 20 + [2] + [4] * 20)
    notes = [(0.5 * beat, 0.5 * beat + 0.4, 60, 80) for beat in range(160)]
    monkeypatch.setattr(songs, "read_midi", lambda _file: {"MELODY": notes, "PIANO": notes})
    song = arrange(folder, 90, half_bars=True)
    lengths = [round(2 * (b - a)) for a, b in zip(song["downbeats"], song["downbeats"][1:])]
    assert lengths.count(2) == 1 and set(lengths) == {2, 4}
    half = lengths.index(2)
    assert 8 <= half <= 16 and len(lengths) - half > 8
    # The drummer starts anew after it, and nothing is struck twice at the seam.
    after = song["downbeats"][half + 1]
    in_bar = lambda start: {(round(4 * (at - start)), pitch) for at, pitch, _v in song["drums"] if start - 0.01 <= at < start + 0.2}  # noqa: E731
    assert in_bar(after) == in_bar(song["downbeats"][0])


def test_a_song_without_a_half_bar_has_no_such_passage(tmp_path: Path, monkeypatch) -> None:
    notes = [(0.5 * beat, 0.5 * beat + 0.4, 60, 80) for beat in range(160)]
    monkeypatch.setattr(songs, "read_midi", lambda _file: {"MELODY": notes, "PIANO": notes})
    assert arrange(_song_with_bars(tmp_path / "001", [4] * 40), 90, half_bars=True) is None
    # Too near to the start for the bars before it to be judged.
    assert arrange(_song_with_bars(tmp_path / "002", [4] * 4 + [2] + [4] * 30), 90, half_bars=True) is None


def test_a_flam_is_one_stroke() -> None:
    song = {"drums": [(1.0, 38, 90), (1.02, 38, 40), (1.5, 40, 10), (2.0, 38, 90), (2.0, 36, 90)]}
    assert strokes(song, (38, 40)) == [1.0, 1.5, 2.0] and strokes(song, (38, 40), 30) == [1.0, 2.0]
