"""A walking bass gives the roots that a jazz pianist leaves out."""

from __future__ import annotations

import numpy as np
import pytest

from app.audio_chords import _SYMBOL_RE, ANALYSIS_SAMPLE_RATE, recognize_chords
from app.chord_sevenths import HeardNote, Triad
from app.walking_chords import KINDS, STATES, read_chords, roots_are_missing, sevenths_of

BEATS, STEP = 64, 0.4
EDGES = [(beat * STEP, (beat + 1) * STEP) for beat in range(BEATS)]
POSITION = [beat % 4 for beat in range(BEATS)]
#: Root, kind, and what the pianist plays: thirds and sevenths with a ninth or a fifth, and no root.
TURNS = ((2, "m7", (65, 69, 72, 76)), (7, "7", (65, 69, 71, 76)), (0, "maj7", (64, 67, 71, 74)), (9, "7", (61, 64, 67, 71)))


def band(walk: bool = True) -> list[HeardNote]:
    notes = []
    for bar in range(BEATS // 4):
        root, kind, chord = TURNS[bar % 4]
        for place, length in ((0, 1.4), (1.5, 2)):
            notes += [HeardNote((4 * bar + place) * STEP, (4 * bar + place + length) * STEP, midi, 0.8, "mix_chords", False, False) for midi in chord]
        for beat in range(4):
            tone = KINDS[kind][(0, 2, 3, 1)[beat]] if walk else 0
            notes.append(HeardNote((4 * bar + beat) * STEP + 0.01, (4 * bar + beat + 0.9) * STEP, 36 + root + tone, 0.9, "mix_bass", False, False))
    return notes


def test_the_root_comes_from_the_bass() -> None:
    path, chances, walks = read_chords(band(), EDGES, POSITION, 4)
    assert walks
    assert [STATES[state] for state in path] == [TURNS[beat // 4 % 4][:2] for beat in range(BEATS)]
    assert chances.shape == (BEATS, len(STATES)) and chances.sum(axis=1) == pytest.approx(1)
    assert np.mean([chances[beat, state] for beat, state in enumerate(path)]) > 0.75


def test_only_a_walking_bass_is_read_so() -> None:
    walks = lambda notes, beats=BEATS: read_chords(notes, EDGES[:beats], POSITION[:beats], 4).walks  # noqa: E731
    assert not walks(band(walk=False))  # the same note again and again
    assert not walks([note for note in band() if note.source != "mix_bass"])
    assert not walks(band(), 20)  # too short to tell
    between = [note._replace(start=note.start + STEP / 2, end=note.end + STEP / 2) for note in band() if note.source == "mix_bass"]
    assert not walks(band() + between)  # a busy line of eighths


def _over(bass: tuple[tuple[int, ...], ...], chords: tuple[tuple[int, ...], ...]) -> list[HeardNote]:
    """Bars of a walking bass, and above each only one chord on its first beat."""
    notes = []
    for bar in range(BEATS // 4):
        start = 4 * bar * STEP
        notes += [HeardNote(start, start + 0.5, midi, 0.5, "mix_chords", False, False) for midi in chords[bar % len(chords)]]
        notes += [
            HeardNote(start + beat * STEP + 0.01, start + (beat + 0.9) * STEP, midi, 0.4, "mix_bass", False, False)
            for beat, midi in enumerate(bass[bar % len(bass)])
        ]
    return notes


def test_a_dominant_that_only_the_bass_plays_is_read_where_it_leads_on() -> None:
    """Dm7 and G7 in one bar, Cmaj7 in the next, while the pianist plays the Dm7 alone."""
    path, _chances, walks = read_chords(_over(((38, 41, 43, 47), (36, 40, 43, 40)), ((60, 65, 69), (59, 64, 67))), EDGES, POSITION, 4)
    assert walks and [STATES[state] for state in path] == [(2, "m7"), (2, "m7"), (7, "7"), (7, "7"), *[(0, "maj7")] * 4] * (BEATS // 8)
    # In a tune on one chord the bass passes the same note, and nothing leads on.
    path, _chances, walks = read_chords(_over(((38, 40, 41, 43), (45, 43, 41, 40)), ((60, 62, 65, 69),)), EDGES, POSITION, 4)
    assert walks and {STATES[state] for state in path} == {(2, "m7")}


def test_a_bass_between_the_beats_gives_the_roots() -> None:
    """House music, where the bass waits for the kick (Cycle 455)."""
    late = [note._replace(start=note.start + STEP / 2, end=note.end + STEP / 2) if note.source == "mix_bass" else note for note in band(walk=False)]
    path, _chances, walks = read_chords(late, EDGES, POSITION, 4)
    assert not walks and [STATES[state] for state in path] == [TURNS[beat // 4 % 4][:2] for beat in range(BEATS)]


def test_sevenths_are_taken_where_the_roots_agree() -> None:
    reading = read_chords(band(walk=False), EDGES, POSITION, 4)
    triads = [Triad(4 * bar, 4 * bar + 4, TURNS[bar % 4][0], TURNS[bar % 4][1] == "m7") for bar in range(BEATS // 4)]
    assert sevenths_of(reading, triads) == ["7", "7", "maj7", "7"] * (BEATS // 16)
    assert sevenths_of(reading, [triad._replace(root=(triad.root + 4) % 12) for triad in triads]) is None
    assert sevenths_of(reading, []) is None


def test_a_reading_a_fifth_too_high_has_missed_the_roots() -> None:
    reading = read_chords(band(walk=False), EDGES, POSITION, 4)
    bars = range(BEATS // 4)
    apart = lambda by, which: [  # noqa: E731
        Triad(4 * bar, 4 * bar + 4, (TURNS[bar % 4][0] + by * (bar % 4 in which)) % 12, TURNS[bar % 4][1] == "m7") for bar in bars
    ]
    assert roots_are_missing(reading, apart(7, (0, 2))) and roots_are_missing(reading, apart(7, (1,)))
    assert not roots_are_missing(reading, apart(0, ())) and not roots_are_missing(reading, apart(3, (0, 2)))
    assert not roots_are_missing(reading, apart(7, (0, 1, 2, 3))) and not roots_are_missing(reading, [])
    plain = reading._replace(path=[STATES.index((STATES[state][0], "")) for state in reading.path])
    assert not roots_are_missing(plain, apart(7, (0, 2)))
    # Unsure of itself it needs more than half of the differences.
    unsure, mixed = reading._replace(chances=reading.chances * 0.5), apart(7, (0, 2))
    assert roots_are_missing(unsure, mixed)
    for bar in range(0, len(mixed), 4):
        mixed[bar] = mixed[bar]._replace(root=(TURNS[0][0] + 3) % 12)
    assert roots_are_missing(reading, mixed) and not roots_are_missing(unsure, mixed)


def test_played_sevenths_make_less_enough() -> None:
    """Hip-hop, where the reading from the bass is less sure of itself (Cycle 469)."""
    reading = read_chords(band(walk=False), EDGES, POSITION, 4)
    unsure = reading._replace(chances=reading.chances * 0.5)
    bars = range(BEATS // 4)
    triads = [Triad(4 * bar, 4 * bar + 4, TURNS[bar % 4][0], TURNS[bar % 4][1] == "m7") for bar in bars]
    for bar in bars:  # a fifth too high in one bar of four, and a third in another
        triads[bar] = triads[bar]._replace(root=(triads[bar].root + {0: 7, 2: 3}.get(bar % 4, 0)) % 12)
    assert not roots_are_missing(unsure, triads) and roots_are_missing(unsure, triads, band(walk=False), EDGES)
    # A pop song with the same roots, whose accompaniment plays only what the plain reading names.
    plain = [note for note in band(walk=False) if note.source == "mix_bass"] + [
        HeardNote(EDGES[triad.first][0], EDGES[triad.after - 1][1], 60 + (triad.root + tone) % 12, 0.8, "mix_chords", False, False)
        for triad in triads for tone in (0, 3 if triad.minor else 4, 7)
    ]
    assert not roots_are_missing(unsure, triads, plain, EDGES)


def test_a_line_alone_has_the_chords() -> None:
    line = [note._replace(source="mix_melody") if note.source == "mix_chords" else note for note in band(walk=False)]
    triads = [Triad(4 * bar, 4 * bar + 4, TURNS[bar % 4][0], TURNS[bar % 4][1] == "m7") for bar in range(BEATS // 4)]
    assert sevenths_of(read_chords(line, EDGES, POSITION, 4), triads) == ["7", "7", "maj7", "7"] * (BEATS // 16)


def test_a_seventh_that_is_not_heard_is_not_written() -> None:
    plain = [note for note in band(walk=False) if note.source == "mix_bass"]
    plain += [
        HeardNote(start, end, 60 + (TURNS[beat // 4 % 4][0] + tone) % 12, 0.8, "mix_chords", False, False)
        for beat, (start, end) in enumerate(EDGES) for tone in (0, 3 if TURNS[beat // 4 % 4][1] == "m7" else 4, 7)
    ]
    reading = read_chords(plain, EDGES, POSITION, 4)
    assert {STATES[state][1] for state in reading.path} == {"", "m"}
    triads = [Triad(4 * bar, 4 * bar + 4, TURNS[bar % 4][0], TURNS[bar % 4][1] == "m7") for bar in range(BEATS // 4)]
    assert sevenths_of(reading, triads) is None


def test_the_listener_writes_them() -> None:
    times = [beat * STEP for beat in range(BEATS + 1)]
    clock = np.arange(int(times[-1] * ANALYSIS_SAMPLE_RATE)) / ANALYSIS_SAMPLE_RATE
    sound = np.zeros_like(clock)
    for note in band():
        sounding = (clock >= note.start) & (clock < note.end)
        sound[sounding] += 0.04 * np.sin(2 * np.pi * 440 * 2 ** ((note.midi - 69) / 12) * clock[sounding])
    notes = [(note.start, note.end, note.midi, note.confidence, note.source) for note in band()]
    found = recognize_chords(times, meter=4, mix=sound.astype(np.float32), notes=notes, every_note=band())
    named = [segment for segment in found["segments"] if segment["symbol"]]
    assert [segment["symbol"] for segment in named[:4]] == ["Dm7", "G7", "Cmaj7", "A7"]
    assert all(segment["beats"] == 4 and 0.4 <= segment["confidence"] <= 0.98 and len(segment["others"]) == 3 for segment in named)
    assert all(segment["symbol"] not in {other["symbol"] for other in segment["others"]} for segment in named)


def test_half_diminished_chords_can_be_saved() -> None:
    assert _SYMBOL_RE.fullmatch("F#m7b5") and not _SYMBOL_RE.fullmatch("F#m7b")


@pytest.mark.parametrize("bass, chord, root", [((36, 40, 43, 40), (55, 60, 64, 67), 0), ((33, 36, 40, 36), (57, 60, 64), 9)])
def test_a_plain_chord_is_not_named_by_a_root_that_nobody_plays(bass: tuple[int, ...], chord: tuple[int, ...], root: int) -> None:
    """C with E and G in a walking bass has all notes of Am7 but its A, and Am all of Fmaj7 but its F."""
    faint = [note._replace(confidence=0.12) if note.source == "mix_bass" else note for note in _over((bass,), (chord,))]
    path, _chances, walks = read_chords(faint, EDGES, POSITION, 4)
    assert walks and {STATES[state][0] for state in path} == {root}
