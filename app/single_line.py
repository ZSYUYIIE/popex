"""One voice or instrument alone: a tune that is hummed, sung or played without anything beside it.

Taking such a recording for a full mix tears its line apart. A singer or a
violin lets one note ring into the next, and the room keeps both sounding, so
notes of the tune end up in the chords. Here the notes themselves say whether
only one line plays: hardly ever do two of them sound together, and almost never
three. A band of which little is heard may look the same, but its notes reach
from the bass to the treble. The notes of a line then follow each other, each
until the next begins. See docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

Note = tuple[float, float, int, float]

#: Of the time in which anything sounds, the most in which two and three notes may sound at once, without echoes and
#: overtones. Tunes alone reach 0.32 and 0.03; the nearest music with an accompaniment has 0.29 and 0.08.
_TWO_SHARE, _THREE_SHARE = 0.45, 0.055
_LEAST_NOTES = 8
#: One line over a bass: this share of the starts has one note and hardly any has three, among notes that are likely played,
#: and there are so many starts a second. On 16 made-up guitar pieces at least 0.88, at most 0.025 and at least 3.4; on 21 pop
#: songs and 19 pieces of other styles at most 0.80, or 0.92 in a song with 1.5 starts a second.
_ALONE_SHARE, _CHORD_SHARE, _QUICK = 0.85, 0.03, 2.5
_SURE, _AT_ONCE_SECONDS, _FEWEST_STARTS = 0.5, 0.05, 48
_LOWEST_MIDI = 43  # G2; what lies lower and is not in the bass line is an echo of it
#: Between the lowest and the highest twentieth of its notes one voice or instrument spans 24 semitones at most, on 66
#: lines alone. Bands of which so little was heard that two notes hardly met span 38 to 59. A wider line is one line only
#: when its notes meet less still, as when a violin plays alone over its whole range.
_WIDE_SEMITONES, _WIDE_TWO_SHARE = 30, 0.15
#: Notes that start this close together are one note, and the surer one is it.
_TOGETHER_SECONDS = 0.08
_OVERTONES = frozenset({12, 19, 24, 28, 31})
_OVERTONE_LOUDNESS = 0.8
#: A note less likely than this to be struck is an echo, or the note before it going on. On 74 tunes and bass lines alone
#: any limit from 0.15 to 0.35 does about as well.
_LEAST_CHANCE = 0.25
_GOING_ON_SECONDS = 0.12
#: A line whose middle note lies below E3 and that goes below E2 is a bass. A man who sings alone has as low a middle
#: note, but hardly ever goes below E2. All of 178 bass lines go down to A1 or lower. The lowest twentieth of the
#: notes does not count, so that one wrong low note does not make a voice a bass.
BASS_BELOW_MIDI, BASS_REACHES_BELOW_MIDI = 52, 40

SINGLE_LINE_NOTE = (
    "Only one note at a time sounds in this recording, so it is written as one line, without an accompaniment or chord symbols."
)


def _is_overtone(note: Note, others: Iterable[Note]) -> bool:
    """Whether a note lies on a harmonic of a clearly louder one that sounds when it starts."""
    start, _end, midi, loudness = note
    return any(
        midi - other[2] in _OVERTONES
        and other[0] <= start + _TOGETHER_SECONDS
        and other[1] > start + 0.03
        and loudness < _OVERTONE_LOUDNESS * other[3]
        for other in others
    )


def line_over_a_bass(notes: Sequence[Note], chances: Mapping[tuple[float, int], float], bass: Iterable[Note]) -> bool:
    """Whether one quick line alone plays above the bass, as in music for one guitar, and no chords beside it.

    Nearly all its notes start alone. A slow tune over broken chords may look the same, so the line has to be quick.
    """
    low = {(note[0], note[2]) for note in bass}
    starts = sorted(
        (note[0], note[2]) for note in notes
        if note[2] >= _LOWEST_MIDI and (note[0], note[2]) not in low and chances.get((note[0], note[2]), 1.0) >= _SURE
    )
    groups: list[tuple[float, set[int]]] = []
    for start, midi in starts:
        if groups and start - groups[-1][0] < _AT_ONCE_SECONDS:
            groups[-1][1].add(midi)
        else:
            groups.append((start, {midi}))
    if len(groups) < _FEWEST_STARTS or len(groups) < _QUICK * (groups[-1][0] - groups[0][0]):
        return False
    alone = sum(len(pitches) == 1 for _start, pitches in groups) / len(groups)
    chords = sum(len(pitches) > 2 for _start, pitches in groups) / len(groups)
    return alone >= _ALONE_SHARE and chords <= _CHORD_SHARE


def is_single_line(notes: Sequence[Note], chances: Mapping[tuple[float, int], float]) -> bool:
    """Whether the notes of a whole recording, without its echoes, are those of one voice or instrument."""
    struck = sorted(note for note in notes if chances.get((note[0], note[2]), 1.0) >= _LEAST_CHANCE)
    # Seven notes to either side reach every note that still sounds in a line of one voice.
    notes = [
        note for index, note in enumerate(struck)
        if not _is_overtone(note, struck[max(0, index - 7) : index] + struck[index + 1 : index + 8])
    ]
    if len(notes) < _LEAST_NOTES:
        return False
    edges = sorted([(start, 1) for start, end, *_ in notes if end > start] + [(end, -1) for start, end, *_ in notes if end > start])
    sounding, before = 0, 0.0
    time = [0.0, 0.0, 0.0]
    for moment, step in edges:
        for least in range(min(sounding, 3)):
            time[least] += moment - before
        sounding, before = sounding + step, moment
    pitches = sorted(note[2] for note in notes)
    aside = len(pitches) // 20
    wide = pitches[-1 - aside] - pitches[aside] > _WIDE_SEMITONES
    most = _WIDE_TWO_SHARE if wide else _TWO_SHARE
    return time[0] > 0.0 and time[1] <= most * time[0] and time[2] <= _THREE_SHARE * time[0]


def single_line(notes: Iterable[Note], chances: Mapping[tuple[float, int], float]) -> list[Note]:
    """The line itself, in order. ``chances`` say how likely each note is to be struck (:mod:`app.struck_notes`)."""
    ordered = sorted(notes, key=lambda item: (item[0], item[2]))
    chance = {(note[0], note[2]): chances.get((note[0], note[2]), 1.0) for note in ordered}
    # An overtone does not sound without its note, which is then at least as likely struck.
    for index, note in enumerate(ordered):
        for other in ordered[max(0, index - 7) : index + 8]:
            if abs(other[0] - note[0]) < _TOGETHER_SECONDS and _is_overtone(other, [note]):
                chance[(note[0], note[2])] = max(chance[(note[0], note[2])], chances.get((other[0], other[2]), 1.0))

    def surely(note: Note) -> float:
        return chance[(note[0], note[2])] * note[3]

    line: list[Note] = []
    for note in ordered:
        start, end, midi, loudness = note
        if chance[(start, midi)] < _LEAST_CHANCE:
            if line and line[-1][2] == midi and start - line[-1][1] < _GOING_ON_SECONDS:
                line[-1] = (line[-1][0], max(end, line[-1][1]), midi, line[-1][3])
            continue
        if line and start - line[-1][0] < _TOGETHER_SECONDS:
            if surely(note) > surely(line[-1]):
                line[-1] = note
            continue
        if _is_overtone(note, line[-4:]):
            continue
        line.append(note)
    ends = [following[0] for following in line[1:]] + [float("inf")]
    return [(start, max(start + 0.02, min(end, limit)), midi, loudness) for (start, end, midi, loudness), limit in zip(line, ends)]


def is_bass(line: Sequence[Note]) -> bool:
    pitches = sorted(note[2] for note in line)
    return (
        bool(pitches)
        and pitches[len(pitches) // 2] < BASS_BELOW_MIDI
        and pitches[len(pitches) // 20] < BASS_REACHES_BELOW_MIDI
    )


def written_as_one_line(warnings: Iterable[object]) -> bool:
    """Whether a transcription says that its recording is one line."""
    return any(isinstance(text, str) and SINGLE_LINE_NOTE in text for text in warnings)


__all__ = ["BASS_BELOW_MIDI", "BASS_REACHES_BELOW_MIDI", "SINGLE_LINE_NOTE", "is_bass", "is_single_line", "line_over_a_bass", "single_line", "written_as_one_line"]
