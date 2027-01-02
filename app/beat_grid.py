"""A time map between seconds and beats, built from tracked beats.

A draft score used to place every bar on one constant tempo. A tempo that is
off by one percent slides the bar lines by a whole bar over a four-minute
recording, and a recording whose tempo moves never fits at all. A
:class:`BeatGrid` follows the beats the analysis actually tracked instead:

- when the tracked beats sit on one straight line, the grid is that line
  (``steady``), which removes tracker jitter from a click-track recording;
- otherwise the grid follows locally smoothed beats (``following``);
- detected onsets may nudge the grid onto the played beat, because a beat
  tracker tends to report beats a few milliseconds late;
- the first beat of the bar comes from the kick and snare pattern and from
  where the harmony changes, otherwise from confident analysis downbeats,
  otherwise the grid takes the likeliest beat and says it is unconfirmed.

Nothing here changes raw event times. The module is deterministic and uses the
standard library only.
"""

from __future__ import annotations

import bisect
import math
import statistics
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from app.half_bars import find_bars_of_four
from app.odd_metres import ODD_METRES
from app.short_bars import in_half_beat, is_bar_length, settled

BEAT_GRID_VERSION = "beat-grid-v87"
GRID_MODES = frozenset({"steady", "following"})
BAR_PHASE_SOURCES = frozenset({"musician", "drums", "harmony", "drums-and-harmony", "analysis", "none"})

MIN_TRACKED_BEATS = 8
_MAX_BEATS = 20000
_MIN_BEAT_SECONDS = 0.16  # 375 BPM: the eighths of a fast 6/8
_MAX_BEAT_SECONDS = 3.0  # 20 BPM
# A tracked beat sequence is "steady" when one straight line explains it.
_STEADY_RESIDUAL_STD_SECONDS = 0.03
_STEADY_MAX_RESIDUAL_BEATS = 0.35
_SMOOTH_HALF_WINDOW = 8
# Beats a musician gave that lie this close to a smooth curve (root mean square) are on it.
_GIVEN_BEATS_JITTER_SECONDS = 0.010
# Onsets this close to a grid beat (in beats) vote on where the beat really is.
_NEAR_BEAT = 0.2
_MIN_ONSET_VOTES = 16
_MAX_ONSET_SHIFT_BEATS = 0.2
# Bar-phase evidence.
_MIN_DRUM_VOTES = 8
MIN_DRUM_HITS = _MIN_DRUM_VOTES
# Half a sixteenth: a note this much early is written on the beat.
EARLY_BEATS = 0.125
_MIN_PHASE_MARGIN = 0.15
# Bars found by :mod:`app.bar_path` are called confirmed from this chance on.
_MIN_BAR_CHANCE = 0.75
# Beats with notes on both sides, needed before harmony changes count.
_MIN_HARMONY_BEATS = 16
# From this much difference (0 to 1) the harmony has clearly changed.
_CLEAR_HARMONY_CHANGE = 0.3
# When the tracker counted eighths as beats: tempo, how little may play between
# the beats, and how many snares must share one place in every four beats.
MIN_HALVED_BPM = 110.0
#: The share of snare hits halfway between the followed beats from which the beats of 5/4 and 7/4 are moved there, if the
#: harmony also changes there more than on them.
_MIN_SNARES_BETWEEN = 0.7
#: What the odds of a bar starting on a beat count in 5/4 and 7/4 beside the harmony, which alone often ties with the
#: beat before. Half or twice as much gives the same bars.
_SHARE_OF_ODDS = 0.1
_MIN_HALVED_BPM_WITHOUT_DRUMS = 140.0
_MAX_BETWEEN_SHARE = 0.08
_MAX_BETWEEN_SHARE_WITHOUT_DRUMS = 0.18
_MIN_ON_BEAT_SHARE = 0.75
_MIN_HALVED_SNARE_SHARE = 0.85
# Telling beat 1 from beat 3 in 4/4: the weight of a harmony change over two and
# four beats and of an uneven kick, as log odds, and how likely one of them has
# to be before the score calls the bar start confirmed. The harmony weights were
# fitted on the POP909 songs whose two sets of bar lines agree.
_HALF_BAR_HARMONY_WEIGHTS = ((2, 1.6), (4, 1.2))
_HALF_BAR_KICK_WEIGHT = 8.0
_EVEN_KICK_WEIGHT = 0.5  # enough to break a tie, never to confirm
# A kick that plays both beats alike is heard this unevenly (up to a third in
# test songs, mostly missed under a loud bass on beat 1); truly uneven ones
# begin at about a half.
_EVEN_KICK = 0.35
_LEAST_HARMONY_CHANGE = 0.15
# From this lead per bar, in log odds, the whole song decides which open beat starts the bars.
_LEAST_ODDS_LEAD = 0.1
# A half-time groove has this share of its snares on one beat and of its kicks two beats away.
_MIN_HALF_TIME_SHARE = 0.75
_MIN_FIRST_HALF_CHANCE = 0.88
# A tempo the drums contradict: how many snares it takes to tell, the share of
# them on every other beat (chance gives about 0.3), and the share of notes on
# thirds of a beat. Swing has the thirds too, but keeps its backbeat.
_MIN_FIT_SNARES = 16
_MISFIT_BACKBEAT = 0.35
_MISFIT_THIRDS = 0.3
_FIT_BACKBEAT = 0.45
_FIT_NEAR_BEATS = 0.15
_FIT_NEAR_THIRD = 0.06
# Tempos a tracker confuses with the real one, as shares of the tracked tempo.
RELATED_TEMPOS = (3 / 4, 2 / 3, 4 / 3, 3 / 2)
_MIN_ANALYSIS_DOWNBEATS = 4
_MIN_ANALYSIS_SHARE = 0.8
_MIN_ANALYSIS_METER_CONFIDENCE = 0.5
# Meter from the drums and bass: a feature counts when it has this many hits on
# the grid; one meter must score at least _MIN_METER_SCORE and beat the other by
# _MIN_METER_MARGIN (scores are summed accent contrasts, see infer_meter).
METER_CANDIDATES = (3, 4)
_MIN_METER_VOTES = 8
_MIN_METER_SCORE = 0.4
_MIN_METER_MARGIN = 0.25
# A downbeat this soon after the start (in beats) begins bar 1; a later first
# downbeat means the recording opens with a pickup, which gets its own bar.
_LEAD_IN_TOLERANCE_BEATS = 0.5
# Beats a short bar does not have stay in the grid this far apart, just before
# the next bar line, so grid times keep rising.
_MISSING_BEAT_SECONDS = 1e-6
# A marked bar is the first one that starts at the mark or after it, give or take
# this much, so a mark goes along when all bar lines are moved later.
_MARK_TOLERANCE_BEATS = 0.5


class BeatGrid:
    """Monotonic map between seconds and beats. Beat 0 is beat 1 of bar 1."""

    __slots__ = (
        "times",
        "meter",
        "mode",
        "tempo_bpm",
        "bar_phase_source",
        "bar_phase_confidence",
        "onset_shift_seconds",
        "tracked_beats",
        "short",
        "short_found",
    )

    def __init__(
        self,
        times: Sequence[float],
        *,
        meter: int,
        mode: str,
        tempo_bpm: float,
        bar_phase_source: str,
        bar_phase_confidence: float | None,
        onset_shift_seconds: float,
        tracked_beats: int,
        short: Mapping[int, float] | None = None,
        short_found: bool = False,
    ) -> None:
        # Bars with fewer beats than ``meter``; their missing beats last no time.
        self.short = dict(short or {})
        # Whether the music showed them, rather than the musician.
        self.short_found = short_found and bool(self.short)
        self.times = tuple(float(value) for value in times)
        if len(self.times) < 2 or any(b <= a for a, b in zip(self.times, self.times[1:])):
            raise ValueError("Grid beat times must be strictly increasing.")
        if mode not in GRID_MODES or bar_phase_source not in BAR_PHASE_SOURCES:
            raise ValueError("Unknown grid mode or bar-phase source.")
        self.meter = int(meter)
        self.mode = mode
        self.tempo_bpm = float(tempo_bpm)
        self.bar_phase_source = bar_phase_source
        self.bar_phase_confidence = bar_phase_confidence
        self.onset_shift_seconds = float(onset_shift_seconds)
        self.tracked_beats = int(tracked_beats)

    def beat_at(self, seconds: float) -> float:
        """Beat position of a time; extrapolates past either end."""
        times = self.times
        index = bisect.bisect_right(times, seconds) - 1
        index = min(max(index, 0), len(times) - 2)
        span = times[index + 1] - times[index]
        part = (seconds - times[index]) / span
        return index + (part / 2 if in_half_beat(index, self.meter, self.short) else part)

    def settled(self, position: float) -> float:
        """A written position, moved to the next bar line when a short bar has no such beat."""
        return settled(position, self.meter, self.short)

    def real_beats(self) -> tuple[list[float], list[int]]:
        """The times of the beats that are really there, and each one's place in its bar."""
        kept = [
            index for index in range(len(self.times))
            if index % self.meter < self.short.get(index // self.meter, self.meter)
        ]
        return [self.times[index] for index in kept], [index % self.meter for index in kept]

    def seconds_at(self, beat: float) -> float:
        """Time of a beat position; extrapolates past either end."""
        times = self.times
        index = min(max(int(math.floor(beat)), 0), len(times) - 2)
        part = beat - index
        if in_half_beat(index, self.meter, self.short):
            part = min(1.0, part * 2)  # the bar line comes half a beat later
        return times[index] + part * (times[index + 1] - times[index])

    def summary(self) -> dict[str, Any]:
        """Compact, serializable description of how the grid was built."""
        return {
            "version": BEAT_GRID_VERSION,
            "mode": self.mode,
            "barPhaseSource": self.bar_phase_source,
            "barPhaseConfidence": (
                None if self.bar_phase_confidence is None else round(self.bar_phase_confidence, 3)
            ),
            "onsetShiftSeconds": round(self.onset_shift_seconds, 4),
            "trackedBeats": self.tracked_beats,
            "firstBeatSeconds": round(self.times[0], 4),
        }


def _clean_beats(values: Any) -> list[float] | None:
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
        return None
    if not MIN_TRACKED_BEATS <= len(values) <= _MAX_BEATS:
        return None
    beats: list[float] = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        number = float(value)
        if not math.isfinite(number) or number < 0.0:
            return None
        if beats and number <= beats[-1]:
            return None
        beats.append(number)
    return beats


def _fill_gaps(beats: list[float]) -> list[float] | None:
    """Insert evenly spaced beats where the tracker skipped some."""
    median = statistics.median(b - a for a, b in zip(beats, beats[1:]))
    if not _MIN_BEAT_SECONDS <= median <= _MAX_BEAT_SECONDS:
        return None
    filled = [beats[0]]
    for previous, current in zip(beats, beats[1:]):
        steps = max(1, int(round((current - previous) / median)))
        if steps > 64:
            return None
        for step in range(1, steps + 1):
            filled.append(previous + (current - previous) * step / steps)
        if len(filled) > _MAX_BEATS:
            return None
    return filled


def _line_fit(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float]:
    """Least-squares ``y = intercept + slope * x``."""
    count = len(xs)
    mean_x = sum(xs) / count
    mean_y = sum(ys) / count
    spread = sum((x - mean_x) ** 2 for x in xs)
    if spread <= 0.0:
        return mean_y, 0.0
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / spread
    return mean_y - slope * mean_x, slope


def _curve_at(offsets: Sequence[int], values: Sequence[float]) -> float:
    """Value at offset 0 of the parabola that best fits ``values`` at ``offsets``.

    A line through the same beats would cut the corners of a tempo that swings
    or slows down, by up to a tenth of a second.
    """
    if len(offsets) < 4:
        intercept, _slope = _line_fit(offsets, values)
        return intercept
    count, one, two, three, four = (float(sum(offset**power for offset in offsets)) for power in range(5))
    base = values[0]  # fit differences, so late beats lose no precision
    y0 = sum(value - base for value in values)
    y1 = sum((value - base) * offset for offset, value in zip(offsets, values))
    y2 = sum((value - base) * offset**2 for offset, value in zip(offsets, values))
    whole = count * (two * four - three**2) - one * (one * four - three * two) + two * (one * three - two**2)
    level = y0 * (two * four - three**2) - one * (y1 * four - three * y2) + two * (y1 * three - two * y2)
    return base + level / whole


def _smooth(beats: list[float]) -> tuple[list[float], str]:
    """Return ``(grid beats, mode)`` for cleaned, gap-filled tracked beats."""
    indices = list(range(len(beats)))
    intercept, slope = _line_fit(indices, beats)
    if slope > 0.0:
        residuals = [time - (intercept + slope * index) for index, time in zip(indices, beats)]
        spread = math.sqrt(sum(value * value for value in residuals) / len(residuals))
        if (
            spread <= _STEADY_RESIDUAL_STD_SECONDS
            and max(abs(value) for value in residuals) <= _STEADY_MAX_RESIDUAL_BEATS * slope
        ):
            return [intercept + slope * index for index in indices], "steady"
    return _curve(beats), "following"


def _curve(beats: list[float]) -> list[float]:
    """Each beat on the parabola that best fits the beats around it."""
    indices = list(range(len(beats)))
    smoothed: list[float] = []
    for index in indices:
        low = max(0, index - _SMOOTH_HALF_WINDOW)
        high = min(len(beats), index + _SMOOTH_HALF_WINDOW + 1)
        smoothed.append(_curve_at([other - index for other in indices[low:high]], beats[low:high]))
    if any(b <= a for a, b in zip(smoothed, smoothed[1:])):
        return list(beats)
    return smoothed


def _given_beats(beats: list[float]) -> tuple[list[float], str]:
    """The beats a musician gave, without the last few milliseconds of jitter where the tempo moves smoothly.

    Against 36 known performances, the curve was nearer to the true beats than
    the taps wherever it lay this close to them, and farther everywhere else.
    """
    curve = _curve(beats)
    away = math.sqrt(sum((a - b) ** 2 for a, b in zip(beats, curve)) / len(beats))
    return (curve if away <= _GIVEN_BEATS_JITTER_SECONDS else list(beats)), "following"


def _position(times: Sequence[float], seconds: float) -> float:
    index = bisect.bisect_right(times, seconds) - 1
    index = min(max(index, 0), len(times) - 2)
    return index + (seconds - times[index]) / (times[index + 1] - times[index])


def beat_position(times: Sequence[float], seconds: float) -> float:
    """Where a moment lies on a grid of beats, counted from its first one."""
    return _position(times, seconds)


def smooth_beats(tracked_beats: Any) -> list[float] | None:
    """The tracked beats cleaned, without gaps and with the tracker's jitter evened out."""
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    return None if beats is None else _smooth(beats)[0]


def settled_beats(tracked_beats: Any, onsets: Sequence[float] | None) -> tuple[list[float], list[float]] | None:
    """The tracked beats without gaps, and where the grid of :func:`build_beat_grid` puts them."""
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None:
        return None
    grid = _smooth(beats)[0]
    steps = [b - a for a, b in zip(grid, grid[1:])]
    shift = _onset_shift(grid, onsets)
    return beats, [time + shift * step for time, step in zip(grid, [*steps, steps[-1]])]


def _onset_shift(times: list[float], onsets: Sequence[float] | None) -> float:
    """Median offset, in beats, of onsets that fall near a grid beat."""
    if not onsets:
        return 0.0
    offsets = []
    for onset in onsets:
        if isinstance(onset, bool) or not isinstance(onset, (int, float)) or not math.isfinite(onset):
            continue
        if not times[0] - 1.0 <= onset <= times[-1] + 1.0:
            continue
        position = _position(times, float(onset))
        offset = position - round(position)
        if abs(offset) <= _NEAR_BEAT:
            offsets.append(offset)
    if len(offsets) < _MIN_ONSET_VOTES:
        return 0.0
    shift = statistics.median(offsets)
    return shift if abs(shift) <= _MAX_ONSET_SHIFT_BEATS else 0.0


def _beat_counts(times: list[float], meter: int, hits: Sequence[tuple[float, str]], voice: str) -> list[float]:
    """Hits of one voice that fall near a grid beat, counted by beat position modulo ``meter``."""
    counts = [0.0] * meter
    for seconds, kind in hits:
        if kind != voice or not math.isfinite(seconds):
            continue
        position = _position(times, seconds)
        nearest = round(position)
        if abs(position - nearest) <= _NEAR_BEAT:
            counts[nearest % meter] += 1.0
    return counts


def _accent_contrast(counts: Sequence[float]) -> float:
    """How strongly one beat position stands out: 0 when all are alike, near 1 when one holds every hit."""
    total = sum(counts)
    if total <= 0:
        return 0.0
    best = max(counts)
    return (best - total / len(counts)) / best


def infer_meter(
    tracked_beats: Any,
    *,
    drum_hits: Sequence[tuple[float, str]] | None = None,
    bass_onsets: Sequence[float] | None = None,
) -> tuple[int, float] | None:
    """Beats per bar from where kicks, snares and bass notes repeat on the tracked beats.

    For each candidate meter and each feature (kick hits, snare hits, bass-note
    onsets) with enough hits near beats, the accent contrast is how much its
    busiest beat position stands out from the average position. A waltz's kick
    on every third beat scores high for 3 and zero for 4; a rock beat's kick on
    1 and 3 and snare on 2 and 4 score for 4 and not for 3. The contrasts are
    summed per meter. Returns ``(meter, margin)`` only when one meter scores at
    least ``_MIN_METER_SCORE`` and beats the other by ``_MIN_METER_MARGIN``.
    """
    beats = _clean_beats(tracked_beats)
    if beats is None:
        return None
    beats = _fill_gaps(beats)
    if beats is None or len(beats) < 2 * max(METER_CANDIDATES):
        return None
    events: list[tuple[float, str]] = [
        (float(seconds), voice) for seconds, voice in drum_hits or () if voice in ("low", "mid")
    ]
    for onset in bass_onsets or ():
        if not isinstance(onset, bool) and isinstance(onset, (int, float)) and math.isfinite(onset):
            events.append((float(onset), "bass"))
    scores: dict[int, float] = {}
    for meter in METER_CANDIDATES:
        score = 0.0
        for voice in ("low", "mid", "bass"):
            counts = _beat_counts(beats, meter, events, voice)
            if sum(counts) >= _MIN_METER_VOTES:
                score += _accent_contrast(counts)
        scores[meter] = score
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    (best, best_score), (_other, other_score) = ranked[0], ranked[1]
    if best_score < _MIN_METER_SCORE or best_score - other_score < _MIN_METER_MARGIN:
        return None
    return best, min(1.0, best_score - other_score)


# Compound meter (6/8): two dotted-quarter beats per bar, each of three eighths.
COMPOUND_PULSES = ("quarter", "quarter-offbeat", "eighth")
_MIN_COMPOUND_VOTES = 8
_COMPOUND_TOLERANCE = 0.2  # beats
_MIN_EIGHTH_PULSE_BPM = 110.0


def infer_compound(
    tracked_beats: Any,
    *,
    drum_hits: Sequence[tuple[float, str]] | None = None,
    bass_onsets: Sequence[float] | None = None,
    bass_notes: Sequence[tuple[float, int]] | None = None,
) -> str | None:
    """Whether bars of three tracked beats are really 6/8, and which pulse was tracked.

    Called when the drums and bass give three beats per bar. Returns:

    - ``"quarter"`` when the tracked beats are quarter notes and the second
      accent of the bar (snare hits and bass onsets) falls 1.5 beats after the
      kick, on the "and" of beat 2, at least twice as often as on beats 2 or
      3: a 3/4 bar of the same length grouped 3 + 3 eighths. Positions are
      counted on half beats within a three-beat cycle, from the kick's most
      common position, so a doubled kick hit does not move it.
    - ``"quarter-offbeat"`` the same, when the tracker's quarter notes fall
      between the eighths the kick plays on, so the grid moves by half a beat.
    - ``"eighth"`` when the tracked beats are eighth notes (at least 110 per
      minute), the kick returns every six beats and seldom three beats later
      (at most a quarter as often), and most snare hits fall three beats after
      it: two 3/8 bars that are one 6/8 bar. A fast waltz's kick on every bar
      returns every three beats and stays 3/4.
    - Without drums (fewer than eight kicks), ``"quarter"`` or
      ``"quarter-offbeat"`` from the bass alone (``bass_notes``, as
      ``(seconds, midi)``): at least eight bass onsets on each of two
      half-beat positions 1.5 beats apart (root and fifth on the two dotted
      quarters), together at least twice as many as on the positions of beats
      2 and 3 of a 3/4 bar. The lower-pitched position is the downbeat. A 6/8
      tracked at the eighth note cannot be told from a fast waltz by the bass
      alone, so it is not claimed.
    - ``None`` otherwise.
    """
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None or len(beats) < 12:
        return None
    hits = [(float(seconds), voice) for seconds, voice in drum_hits or () if math.isfinite(seconds)]
    kicks = sorted(_position(beats, seconds) for seconds, voice in hits if voice == "low")
    if len(kicks) < _MIN_COMPOUND_VOTES:
        return _compound_from_bass(beats, bass_notes)
    accents = [_position(beats, seconds) for seconds, voice in hits if voice == "mid"]
    accents += [
        _position(beats, float(onset))
        for onset in bass_onsets or ()
        if not isinstance(onset, bool) and isinstance(onset, (int, float)) and math.isfinite(onset)
    ]
    def half_beats(positions: Sequence[float]) -> list[int]:
        """Half-beat slot within a three-beat cycle of positions near a half beat."""
        return [
            round(2.0 * position) % 6
            for position in positions
            if abs(2.0 * position - round(2.0 * position)) <= 2.0 * _COMPOUND_TOLERANCE
        ]

    kick_slots = half_beats(kicks)
    if len(kick_slots) >= _MIN_COMPOUND_VOTES:
        kick_slot = max(range(6), key=lambda slot: (kick_slots.count(slot), -slot))
        relative = [(slot - kick_slot) % 6 for slot in half_beats(accents)]
        compound, simple = relative.count(3), relative.count(2) + relative.count(4)
        if compound >= _MIN_COMPOUND_VOTES and compound >= 2 * simple:
            return "quarter" if kick_slot % 2 == 0 else "quarter-offbeat"
    tempo = 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:]))
    if tempo < _MIN_EIGHTH_PULSE_BPM:
        return None
    kick_residues = [round(k) % 6 for k in kicks if abs(k - round(k)) <= _COMPOUND_TOLERANCE]
    if len(kick_residues) < _MIN_COMPOUND_VOTES:
        return None
    best = max(range(6), key=lambda residue: (kick_residues.count(residue), -residue))
    across = (best + 3) % 6
    snares = [
        round(position) % 6
        for seconds, voice in hits
        if voice == "mid"
        for position in [_position(beats, seconds)]
        if abs(position - round(position)) <= _COMPOUND_TOLERANCE
    ]
    if (
        kick_residues.count(across) <= 0.25 * kick_residues.count(best)
        and len(snares) >= _MIN_COMPOUND_VOTES
        and snares.count(across) >= 0.6 * len(snares)
    ):
        return "eighth"
    return None


def _compound_from_bass(beats: list[float], bass_notes: Sequence[tuple[float, int]] | None) -> str | None:
    """6/8 at the quarter-note pulse from the bass alone; see :func:`infer_compound`."""
    by_slot: dict[int, list[int]] = {}
    for seconds, midi in bass_notes or ():
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
            continue
        position = 2.0 * _position(beats, float(seconds))
        if abs(position - round(position)) <= 2.0 * _COMPOUND_TOLERANCE:
            by_slot.setdefault(round(position) % 6, []).append(int(midi))
    counts = [len(by_slot.get(slot, ())) for slot in range(6)]
    first = max(range(3), key=lambda slot: (counts[slot] + counts[slot + 3], -slot))
    second = first + 3
    if min(counts[first], counts[second]) < _MIN_COMPOUND_VOTES:
        return None
    # Beats 2 and 3 of a 3/4 bar starting on either position.
    beat_slots = {(first + 2) % 6, (first + 4) % 6, (second + 2) % 6, (second + 4) % 6} - {first, second}
    if counts[first] + counts[second] < 2 * sum(counts[slot] for slot in beat_slots):
        return None
    downbeat = min((first, second), key=lambda slot: (statistics.median(by_slot[slot]), -counts[slot], slot))
    return "quarter" if downbeat % 2 == 0 else "quarter-offbeat"


def halved_beats(
    tracked_beats: Any,
    *,
    drum_hits: Sequence[tuple[float, str]] | None = None,
    onsets: Sequence[float] | None = None,
    notes: Sequence[tuple[float, float, int, float]] | None = None,
) -> list[float] | None:
    """Every other tracked beat when the tracker counted eighths as beats, else ``None``.

    A tracker often counts a slow song twice as fast. Two things then show at
    once. Nothing plays between the tracked beats, which a song counted right
    would fill with eighths. And the bar takes eight of them: the snare falls on
    every fourth instead of every second, or, without drums, the harmony changes
    every eighth and not every fourth. A slower tracked tempo is left alone.
    """
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None or len(beats) < 16:
        return None
    grid, _mode = _smooth(beats)
    tempo = 60.0 / statistics.median(b - a for a, b in zip(grid, grid[1:]))
    if tempo < MIN_HALVED_BPM:
        return None

    def quarters(moments: Iterable[float]) -> list[int]:
        """Where in its beat each moment falls, in quarters of the beat."""
        inside = [moment for moment in moments if math.isfinite(moment) and grid[0] <= moment <= grid[-1]]
        return [round((_position(grid, moment) % 1.0) * 4) % 4 for moment in inside]

    snares = [
        round(position)
        for seconds, voice in drum_hits or ()
        if voice == "mid" and math.isfinite(seconds) and grid[0] <= seconds <= grid[-1]
        and abs((position := _position(grid, seconds)) - round(position)) <= _NEAR_BEAT
    ]
    if drum_hits and len(drum_hits) >= _MIN_DRUM_VOTES:
        places = quarters(onsets or ())
        if (
            len(snares) < _MIN_DRUM_VOTES
            or not places
            or places.count(2) > _MAX_BETWEEN_SHARE * len(places)
            or places.count(0) < _MIN_ON_BEAT_SHARE * len(places)
        ):
            return None
        kept = max(range(4), key=lambda place: (sum(snare % 4 == place for snare in snares), -place))
        if sum(snare % 4 == kept for snare in snares) < _MIN_HALVED_SNARE_SHARE * len(snares):
            return None
        return beats[kept % 2 :: 2]
    if not notes or tempo < _MIN_HALVED_BPM_WITHOUT_DRUMS:
        return None
    places = quarters(note[0] for note in notes)
    if len(places) < _MIN_ONSET_VOTES or places.count(2) > _MAX_BETWEEN_SHARE_WITHOUT_DRUMS * len(places):
        return None
    changes = _harmony_changes(grid, notes, 2)
    if len(changes) < 2 * _MIN_HARMONY_BEATS:
        return None
    sizes = [statistics.fmean([size for beat, size in changes.items() if beat % 8 == place]) for place in range(8)]
    kept = max(range(8), key=lambda place: (sizes[place], -place))
    if sizes[kept] < _CLEAR_HARMONY_CHANGE or sizes[(kept + 4) % 8] > 0.5 * sizes[kept]:
        return None
    return beats[kept % 2 :: 2]


def tempo_fit(
    tracked_beats: Any, *, drum_hits: Sequence[tuple[float, str]] | None, starts: Sequence[float]
) -> tuple[float, float] | None:
    """How well drums and notes fit a tempo: the backbeat share and the thirds share.

    The first is the share of snares that fall on every other beat, or on every
    other "and", whichever holds more. The second is the share of ``starts``
    that fall on a third of a beat. ``None`` when too few snares are heard.
    """
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None or len(beats) < 16:
        return None

    def inside(moments: Iterable[float]) -> list[float]:
        return [_position(beats, value) for value in moments if math.isfinite(value) and beats[0] <= value <= beats[-1]]

    snares = inside(seconds for seconds, voice in drum_hits or () if voice == "mid")
    places = inside(starts)
    if len(snares) < _MIN_FIT_SNARES or not places:
        return None
    backbeat = max(
        sum(abs((snare - quarter / 4 + 1) % 2 - 1) < _FIT_NEAR_BEATS for snare in snares) for quarter in range(8)
    )
    thirds = sum(min(abs(place % 1 - 1 / 3), abs(place % 1 - 2 / 3)) < _FIT_NEAR_THIRD for place in places)
    return backbeat / len(snares), thirds / len(places)


def unevenness(beats: Sequence[float]) -> float:
    """How far beats lie from an even pulse: the mean difference of each beat's length from those around it, in beats."""
    lengths = [after - before for before, after in zip(beats, beats[1:])]
    if not lengths:
        return 0.0
    usual = statistics.median(lengths)
    around = (statistics.median(lengths[max(0, index - 4) : index + 5]) for index in range(len(lengths)))
    return statistics.fmean(abs(length - near) for length, near in zip(lengths, around)) / usual if usual > 0 else 0.0


def is_misheard_tempo(fit: tuple[float, float] | None) -> bool:
    """Whether the snare repeats nowhere and many notes fall on thirds of a beat."""
    return fit is not None and fit[0] < _MISFIT_BACKBEAT and fit[1] > _MISFIT_THIRDS


def is_better_tempo(fit: tuple[float, float] | None, than: tuple[float, float]) -> bool:
    """Whether a related tempo gives the snare its backbeat and clears the thirds."""
    return fit is not None and fit[0] >= max(_FIT_BACKBEAT, 2 * than[0]) and fit[1] <= 0.5 * than[1]


def beats_on_the_snare(
    tracked_beats: Any, *, drum_hits: Sequence[tuple[float, str]] | None = None
) -> list[float] | None:
    """The tracked beats moved half a beat when the backbeat falls between them, else ``None``.

    A tracker given the right tempo can still settle on the "and" of every
    beat, where syncopated parts are loudest. The snare says which is which.
    """
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None or len(beats) < 3:
        return None
    places = [
        round(_position(beats, seconds) * 2) % 2
        for seconds, voice in drum_hits or ()
        if voice == "mid" and math.isfinite(seconds) and beats[0] <= seconds <= beats[-1]
        and abs(_position(beats, seconds) * 2 - round(_position(beats, seconds) * 2)) <= 2 * _NEAR_BEAT
    ]
    if len(places) < _MIN_DRUM_VOTES or places.count(1) <= 2 * places.count(0):
        return None
    return [(a + b) / 2.0 for a, b in zip(beats, beats[1:])]


def quarter_beats_on_the_kick(tracked_beats: Any) -> list[float] | None:
    """Tracked quarter notes moved half a beat, onto the eighths the kick plays."""
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None or len(beats) < 3:
        return None
    return [(a + b) / 2.0 for a, b in zip(beats, beats[1:])]


def quarter_beats_from_eighths(
    tracked_beats: Any, *, drum_hits: Sequence[tuple[float, str]] | None = None
) -> list[float] | None:
    """Every other tracked eighth, keeping the ones the kick falls on."""
    beats = _clean_beats(tracked_beats)
    beats = _fill_gaps(beats) if beats is not None else None
    if beats is None:
        return None
    parity = [0, 0]
    for seconds, voice in drum_hits or ():
        if voice == "low" and math.isfinite(seconds):
            position = _position(beats, float(seconds))
            if abs(position - round(position)) <= _COMPOUND_TOLERANCE:
                parity[round(position) % 2] += 1
    start = 0 if parity[0] >= parity[1] else 1
    kept = beats[start::2]
    return kept if len(kept) >= 2 else None


def _drum_scores(times: list[float], meter: int, drum_hits: Sequence[tuple[float, str]] | None) -> list[float] | None:
    """How well each beat position fits as beat 1 by the drums, from -2 to 2.

    In 4/4 that is a backbeat (snare on beats 2 and 4) and a kick favouring
    beat 1 over beat 3; in other meters the kick on beat 1, snare away from it.
    ``None`` when there are too few hits. Positions can tie: a kick that plays
    beats 1 and 3 alike does not say which of them starts the bar.
    """
    if not drum_hits:
        return None
    low = _beat_counts(times, meter, drum_hits, "low")
    mid = _beat_counts(times, meter, drum_hits, "mid")
    low_total, mid_total = sum(low), sum(mid)
    if low_total < _MIN_DRUM_VOTES and (meter != 4 or mid_total < _MIN_DRUM_VOTES):
        return None
    scores = []
    for phase in range(meter):
        score = 0.0
        if meter == 4:
            if mid_total >= _MIN_DRUM_VOTES:
                score += (mid[(phase + 1) % 4] + mid[(phase + 3) % 4] - mid[phase] - mid[(phase + 2) % 4]) / mid_total
            if low_total >= _MIN_DRUM_VOTES:
                score += (low[phase] - low[(phase + 2) % 4]) / low_total
        elif meter > 1:
            score = (low[phase] - (low_total - low[phase]) / (meter - 1)) / low_total
            if mid_total >= _MIN_DRUM_VOTES:
                score += ((mid_total - mid[phase]) / (meter - 1) - mid[phase]) / mid_total
        scores.append(score)
    return scores


def _half_time_start(
    times: list[float], drum_hits: Sequence[tuple[float, str]] | None
) -> tuple[int, float] | None:
    """Beat 1 of a half-time groove in 4/4, with the kick on 1 and the snare on 3, and how clear it is.

    The backbeat rule of :func:`_drum_scores` would take the beat before or
    after it, since it looks for snares on beats 2 and 4.
    """
    if not drum_hits:
        return None
    low, mid = (_beat_counts(times, 4, drum_hits, kind) for kind in ("low", "mid"))
    if min(sum(low), sum(mid)) < _MIN_DRUM_VOTES:
        return None
    snare = max(range(4), key=lambda beat: mid[beat])
    kick = (snare + 2) % 4
    clear = min(mid[snare] / sum(mid), low[kick] / sum(low))
    return (kick, clear) if clear >= _MIN_HALF_TIME_SHARE else None


def _harmony_changes(
    times: list[float], notes: Sequence[tuple[float, float, int, float]], span: int
) -> dict[int, float]:
    """How much the harmony differs, 0 to 1, between the ``span`` beats before and after each beat."""
    count = len(times)
    sounding = [[0.0] * 12 for _ in range(count)]
    for start, end, midi, weight in notes:
        if not (math.isfinite(start) and math.isfinite(end)) or end <= start or end < times[0] or start > times[-1]:
            continue
        first, last = _position(times, start), _position(times, end)
        for beat in range(max(0, math.floor(first)), min(count, math.ceil(last))):
            overlap = min(last, beat + 1) - max(first, beat)
            if overlap > 0:
                sounding[beat][midi % 12] += overlap * weight
    differences: dict[int, float] = {}
    for beat in range(span, count - span + 1):
        before = [sum(column) for column in zip(*sounding[beat - span : beat])]
        after = [sum(column) for column in zip(*sounding[beat : beat + span])]
        size = math.sqrt(sum(x * x for x in before) * sum(x * x for x in after))
        if size > 0:
            differences[beat] = 1.0 - sum(x * y for x, y in zip(before, after)) / size
    return differences


def _harmony_scores(
    times: list[float],
    meter: int,
    notes: Sequence[tuple[float, float, int, float]] | None,
) -> list[float] | None:
    """How well each beat position fits as beat 1 by the harmony, from -2 to 2.

    Chords and bass notes change on the first beat of a bar far more often than
    inside it. Every beat is scored by how the notes sounding in the half
    bar after it differ from those in the half bar before it. ``notes`` is
    ``(start seconds, end seconds, MIDI note, weight)``.
    """
    if not notes or meter < 2:
        return None
    differences = _harmony_changes(times, notes, max(1, meter // 2))
    by_position: list[list[float]] = [[] for _ in range(meter)]
    for beat, difference in differences.items():
        by_position[beat % meter].append(difference)
    if len(differences) < _MIN_HARMONY_BEATS or not all(by_position):
        return None
    sizes = [statistics.fmean(values) for values in by_position]
    largest = max(_CLEAR_HARMONY_CHANGE, max(sizes))
    if meter != 4:
        return [(size - (sum(sizes) - size) / (meter - 1)) / largest for size in sizes]
    # Beats 1 and 3 stand out together from 2 and 4, since the half bars around a
    # neighbouring beat hold only part of a change. Which of the two starts the
    # bar is :func:`_first_half_lead`'s question.
    return [
        (sizes[beat] + sizes[(beat + 2) % 4] - sizes[(beat + 1) % 4] - sizes[(beat + 3) % 4]) / (2 * largest)
        for beat in range(4)
    ]


def _first_half_lead(
    times: list[float],
    beat: int,
    drum_hits: Sequence[tuple[float, str]] | None,
    notes: Sequence[tuple[float, float, int, float]] | None,
) -> tuple[float, bool, bool]:
    """How much more ``beat`` than the beat two later looks like beat 1 of a 4/4 bar.

    The first value is the logarithm of the odds; the others say whether the
    harmony and the kick were heard at all. With two chords in every bar the
    harmony moves on both beats, yet it moves further over the bar line: that
    holds in 93% of 615 stretches of pop songs, where the weights come from. A
    kick counts only when it clearly plays one of the two beats more often.
    """
    lead, harmony, kick = 0.0, False, False
    for span, weight in _HALF_BAR_HARMONY_WEIGHTS:
        sizes = _harmony_changes(times, notes, span) if notes else {}
        first = [size for position, size in sizes.items() if position % 4 == beat % 4]
        second = [size for position, size in sizes.items() if position % 4 == (beat + 2) % 4]
        if len(sizes) < _MIN_HARMONY_BEATS or not first or not second:
            continue
        usual = max(_LEAST_HARMONY_CHANGE, statistics.fmean(sizes.values()))
        change = (statistics.fmean(first) - statistics.fmean(second)) / usual
        lead += weight * max(-1.0, min(1.0, change))
        harmony = True
    low = _beat_counts(times, 4, drum_hits, "low") if drum_hits else [0.0] * 4
    if sum(low) >= _MIN_DRUM_VOTES:
        uneven = (low[beat % 4] - low[(beat + 2) % 4]) / sum(low)
        clearly = _HALF_BAR_KICK_WEIGHT * max(0.0, abs(uneven) - _EVEN_KICK)
        lead += math.copysign(clearly + _EVEN_KICK_WEIGHT * abs(uneven), uneven)
        kick = abs(uneven) > _EVEN_KICK
    return lead, harmony, kick


def odd_bar_beats(
    tracked_beats: Any,
    meter: int,
    followed_per_beat: int,
    notes: Sequence[tuple[float, float, int, float]],
    drum_hits: Sequence[tuple[float, str]],
    *,
    bar_line_seconds: float | None = None,
) -> list[float] | None:
    """The beats of bars of five or seven, or ``None`` where the followed beats are they.

    They are every other followed beat (``followed_per_beat`` is two), those on which the harmony changes once a bar. Or
    they lie halfway between the followed ones, where the snare and the harmony both say so. A bar line that the
    musician set decides in either case.
    """
    beats = smooth_beats(tracked_beats)
    if beats is None:
        return None
    if followed_per_beat == 2:
        if bar_line_seconds is not None:
            return beats[round(_position(beats, bar_line_seconds)) % 2 :: 2]
        scores = _harmony_scores(beats, 2 * meter, notes)
        return beats[0 if scores is None else scores.index(max(scores)) % 2 :: 2]
    halves = [time for a, b in zip(beats, beats[1:]) for time in (a, (a + b) / 2)] + [beats[-1]]
    if bar_line_seconds is not None:
        return halves[1::2] if round(_position(halves, bar_line_seconds)) % 2 else None
    scores = _harmony_scores(halves, 2 * meter, notes)
    snares = [round(_position(halves, seconds)) % 2 for seconds, voice in drum_hits if voice == "mid"]
    if scores is None or len(snares) < _MIN_DRUM_VOTES or sum(snares) < _MIN_SNARES_BETWEEN * len(snares):
        return None
    return halves[1::2] if max(scores[1::2]) > max(scores[::2]) else None


def odd_bar_start(
    eighths: Sequence[float],
    count: int,
    notes: Sequence[tuple[float, float, int, float]],
    drum_hits: Sequence[tuple[float, str]],
    *,
    bar_line_seconds: float | None = None,
) -> tuple[int, float | None]:
    """Which of ``count`` eighths starts the bars of 5/8 or 7/8, and how clearly. A bar line that the musician set decides."""
    times = list(eighths)
    if bar_line_seconds is not None:
        return round(_position(times, bar_line_seconds)) % count, 1.0
    return _bar_phase(times, count, drum_hits, notes)[:2]


def _bar_phase(
    times: list[float],
    meter: int,
    drum_hits: Sequence[tuple[float, str]] | None,
    notes: Sequence[tuple[float, float, int, float]] | None,
    song_odds: Sequence[float] | None = None,
) -> tuple[int, float | None, str]:
    """Return the likeliest first beat, how clearly it wins, and what says so.

    ``song_odds`` says how much each of the four beats looks like the start of
    the bars over the whole song (:mod:`app.half_bars`); it settles in 4/4 what
    the rest leaves open, and has a small say in 5/4 and 7/4. The clearness is ``None`` and the source ``"none"`` when no beat wins
    clearly; the beat is then still the likeliest one, so bars at least agree
    with the backbeat.
    """
    drums = _drum_scores(times, meter, drum_hits)
    harmony = _harmony_scores(times, meter, notes)
    if meter in ODD_METRES and harmony is not None:
        drums = None  # in so long a bar the kick also plays inside it, but the harmony still changes at its start
    if drums is None and harmony is None:
        return 0, None, "none"
    if meter == 4:
        return _bar_phase_of_four(times, drums, harmony, drum_hits, notes, song_odds)
    scores = [sum(pair) for pair in zip(drums or [0.0] * meter, harmony or [0.0] * meter)]
    if meter in ODD_METRES and song_odds is not None:
        scores = [score + _SHARE_OF_ODDS * odds for score, odds in zip(scores, song_odds)]
    ranked = sorted(range(meter), key=lambda phase: (-scores[phase], phase))
    if meter == 1 or scores[ranked[0]] <= 0.0:
        return 0, None, "none"
    margin = scores[ranked[0]] - scores[ranked[1]]
    if margin < _MIN_PHASE_MARGIN:
        return ranked[0], None, "none"
    source = "drums" if harmony is None else "harmony" if drums is None else "drums-and-harmony"
    return ranked[0], min(1.0, margin), source


def _bar_phase_of_four(
    times: list[float],
    drums: list[float] | None,
    harmony: list[float] | None,
    drum_hits: Sequence[tuple[float, str]] | None,
    notes: Sequence[tuple[float, float, int, float]] | None,
    song_odds: Sequence[float] | None = None,
) -> tuple[int, float | None, str]:
    """:func:`_bar_phase` in 4/4: first the strong beats, then which of the two starts the bar."""
    half_time = _half_time_start(times, drum_hits)
    if half_time is not None:
        return *half_time, "drums"
    scores = [sum(pair) for pair in zip(drums or [0.0] * 4, harmony or [0.0] * 4)]
    strong = [(scores[beat] + scores[beat + 2]) / 2 for beat in (0, 1)]
    beat = 0 if strong[0] >= strong[1] else 1
    if strong[beat] <= 0.0 and max(scores) <= 0.0:
        return 0, None, "none"
    lead, harmony_heard, kick_heard = _first_half_lead(times, beat, drum_hits, notes)
    phase = beat if lead >= 0.0 else beat + 2
    sure = 1.0 / (1.0 + math.exp(-abs(lead)))
    margin = strong[beat] - strong[1 - beat]
    if margin < _MIN_PHASE_MARGIN or sure < _MIN_FIRST_HALF_CHANCE:
        if song_odds is not None:
            # Clear strong beats stay, and only which of the two comes first is open.
            open_beats = range(4) if margin < _MIN_PHASE_MARGIN else (phase, (phase + 2) % 4)
            best = max(open_beats, key=lambda candidate: song_odds[candidate])
            if song_odds[best] - song_odds[phase] >= _LEAST_ODDS_LEAD:
                phase = best
        return phase, None, "none"
    if harmony is None or not harmony_heard:
        source = "drums"
    else:
        source = "harmony" if drums is None and not kick_heard else "drums-and-harmony"
    return phase, min(1.0, margin, 2.0 * sure - 1.0), source


def _analysis_phase(
    times: list[float],
    meter: int,
    downbeats: Sequence[float] | None,
    meter_confidence: float | None,
) -> tuple[int, float] | None:
    if (
        not downbeats
        or meter_confidence is None
        or meter_confidence < _MIN_ANALYSIS_METER_CONFIDENCE
    ):
        return None
    votes = [0] * meter
    for seconds in downbeats:
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
            continue
        position = _position(times, float(seconds))
        nearest = round(position)
        if abs(position - nearest) <= _NEAR_BEAT:
            votes[nearest % meter] += 1
    total = sum(votes)
    if total < _MIN_ANALYSIS_DOWNBEATS:
        return None
    best = max(range(meter), key=lambda phase: (votes[phase], -phase))
    share = votes[best] / total
    return (best, share) if share >= _MIN_ANALYSIS_SHARE else None


def _tracked_beats(
    times: Sequence[float], start: float, beats: float, until: float | None = None
) -> tuple[float, float | None]:
    """How many intervals of ``times`` a bar of ``beats`` beats takes from position ``start``, and its beat in seconds.

    Beats tracked steadily run on through a bar that ends in the middle of a beat and lie between the beats after it.
    When they follow the music, half a beat is lost or gained there, in one interval or spread over the next few, so
    the time of the bar and the beats after it, up to the next marked bar at ``until``, tells which it was. The beat is
    given only then.
    """
    whole, first = int(beats), int(start)
    if beats == whole or start != first or first < 0 or first + whole + 1 >= len(times):
        return beats, None
    resumed = first + whole + 2
    before, after = times[max(0, first - 8) : first + 1], times[resumed : resumed + 9]
    steps = [b - a for side in (before, after) for a, b in zip(side, side[1:])]
    if len(steps) < 2:
        return beats, None
    usual = statistics.median(steps)
    end = min(first + whole + 5, len(times) - 1)
    if until is not None:
        end = max(first + whole + 1, min(end, int(until)))
    moved = (times[end] - times[first]) / usual - (end - first)
    if abs(moved) < 0.25:
        return beats, None
    return beats - math.copysign(0.5, moved), usual


def _with_short_bars(
    times: list[float], meter: int, marks: Sequence[tuple[float, float]], steady: bool = False
) -> tuple[list[float], dict[int, float]]:
    """Grid times whose bars at the marked moments have fewer beats.

    ``times`` start on a bar line and hold whole bars. Going through the song,
    the first bar that starts at a mark ``(seconds, beats)`` or after it gets that
    many beats, and the bars after it start that much earlier. Its missing beats
    are kept in the list, a hair before the next bar line, so every bar still
    starts at a multiple of ``meter``. The marks of ``steady`` beats were counted on these very beats.
    """
    pending = [
        (_position(times, seconds), beats) for seconds, beats in marks
    ]
    last = times[-1] - times[-2]
    tracked_times = list(times)
    written: list[float] = []
    short: dict[int, float] = {}
    cursor = 0.0

    def at(position: float) -> float:
        index = min(int(position), len(times) - 2)
        return times[index] + (position - index) * (times[index + 1] - times[index])

    last_beat = len(times) - 1
    while cursor < last_beat:
        beats: float = meter
        while pending and pending[0][0] < cursor + _MARK_TOLERANCE_BEATS:
            beats = min(beats, pending.pop(0)[1])
        times += [times[-1] + step * last for step in range(1, math.ceil(cursor + beats) + 2 - len(times))]
        until = pending[0][0] if pending else None
        tracked, usual = (beats, None) if steady else _tracked_beats(tracked_times, cursor, beats, until)
        steps = [at(cursor + step) for step in range(math.ceil(beats))]
        if usual is not None:
            resumed, bar_line = int(cursor + tracked), steps[0] + beats * usual
            if abs(times[resumed] - bar_line) > 0.15 * usual and bar_line < times[resumed + 1]:
                # The tracked beats were still on their way to the new place. Count this bar from its start, and the
                # next beats evenly up to where the tracking has settled.
                steps = [steps[0] + step * usual for step in range(len(steps))]
                end = min(resumed + 4, len(times) - 1)
                if pending:
                    end = max(resumed + 1, min(end, int(pending[0][0])))
                even = (times[end] - bar_line) / (end - resumed)
                times[resumed:end] = [bar_line + step * even for step in range(end - resumed)]
        bar_line = at(cursor + tracked)
        if steps[-1] >= bar_line:
            steps[-1] = steps[-2] + (bar_line - steps[-2]) / 1.5  # one long interval holds the last beat and the half
        if beats < meter:
            short[len(written) // meter] = beats
        missing = meter - len(steps)
        written += steps + [bar_line - step * _MISSING_BEAT_SECONDS for step in range(missing, 0, -1)]
        cursor += tracked
    return written + [at(cursor)], short


def build_beat_grid(
    tracked_beats: Any,
    *,
    meter: int,
    end_seconds: float,
    onsets: Sequence[float] | None = None,
    drum_hits: Sequence[tuple[float, str]] | None = None,
    notes: Sequence[tuple[float, float, int, float]] | None = None,
    analysis_downbeats: Sequence[float] | None = None,
    analysis_meter_confidence: float | None = None,
    bar_line_seconds: float | None = None,
    whole_bars: tuple[int, float] | None = None,
    half_bars: Sequence[int] = (),
    groove_start: tuple[int, float] | None = None,
    drummed_odds: Callable[[Sequence[float]], Any] | None = None,
    short_bars: Sequence[tuple[float, int]] | None = None,
    exact: bool = False,
    music_start: float | None = None,
    resumed: Sequence[float] = (),
    sections: float | None = None,
) -> BeatGrid | None:
    """Build a grid from tracked beats, or return ``None`` when they cannot carry one.

    ``drum_hits`` is ``(seconds, "low" | "mid")`` for kick-like and snare-like
    hits. ``onsets`` are any detected attack times used to settle the grid on
    the played beat. ``notes`` are ``(start seconds, end seconds, MIDI note,
    weight)``, used to find where the harmony changes. ``bar_line_seconds`` is a
    moment the musician marked as beat 1; bars then start on the beat nearest
    to it, whatever the evidence says. ``whole_bars`` says that the beats are
    already those of whole bars (:mod:`app.bar_path`): which of them starts the
    first bar, and how likely the bar lines are in place; ``half_bars`` are the beats among them that start a bar of
    two. ``groove_start`` says
    the same of 4/4 with drums (:mod:`app.groove_bars`), where bars of two beats
    are still looked for. ``drummed_odds`` tells for the beats of a grid how much each looks like the start of a
    bar (:mod:`app.drummed_bars`); the bars are then the likeliest path, whatever ``groove_start`` says. ``short_bars`` are the
    moments ``(seconds, beats)`` where the musician found a shorter bar; without
    ``bar_line_seconds`` the bars are counted from the first of them. An empty
    list says that every bar is whole; with ``None``, bars of two beats are
    looked for in music in 4/4 with a tracked beat (:mod:`app.half_bars`).
    ``exact`` says that a musician gave every beat: a long one is a held beat,
    not a gap, and each stays within a few hundredths of a second. With
    ``music_start``, the first note or drum hit, bar 1 is the bar that it lies in;
    silence before it gets no bar. ``resumed`` are the moments when the music goes on after a silence. With
    ``sections`` the music, not a musician, gave the bar line and every one of the ``short_bars`` (:mod:`app.sections`);
    it is how likely they are in place, 1.0 where a musician marked one of them.
    """
    if isinstance(meter, bool) or not isinstance(meter, int) or not 1 <= meter <= 12:
        return None
    if isinstance(end_seconds, bool) or not isinstance(end_seconds, (int, float)) or not math.isfinite(end_seconds):
        return None
    beats = _clean_beats(tracked_beats)
    if beats is None:
        return None
    tracked_count = len(beats)
    if whole_bars is None and not exact:
        beats = _fill_gaps(beats)
    if beats is None:
        return None
    grid, mode = _given_beats(beats) if exact else _smooth(beats)

    shift_beats = 0.0 if exact else _onset_shift(grid, onsets)
    shift_seconds = 0.0
    if shift_beats:
        intervals = [b - a for a, b in zip(grid, grid[1:])]
        intervals.append(intervals[-1])
        shift_seconds = shift_beats * statistics.median(intervals)
        grid = [time + shift_beats * interval for time, interval in zip(grid, intervals)]
        if any(b <= a for a, b in zip(grid, grid[1:])):
            return None

    marks = sorted((seconds, beats) for seconds, beats in short_bars or () if is_bar_length(beats) and beats < meter)
    heard = None
    if meter == 4 and whole_bars is None and notes:
        known = None
        if bar_line_seconds is not None and math.isfinite(bar_line_seconds):
            known = round(_position(grid, float(bar_line_seconds)))
        heard = find_bars_of_four(
            [(_position(grid, start), _position(grid, end), midi, weight) for start, end, midi, weight in notes],
            len(grid),
            bar_line=known,
            drummed_odds=None if drummed_odds is None else drummed_odds(grid),
            resumed=[round(_position(grid, seconds)) for seconds in resumed],
        )
    # Without drums only a bar of two is worth more than what the harmony says of the whole song.
    found = heard if heard is not None and (heard.short_bars or drummed_odds is not None) and short_bars is None else None
    if found is not None:
        marks = [(grid[beat], length) for beat, length in found.short_bars]
    halves_found = whole_bars is not None and short_bars is None and bool(half_bars)
    if halves_found:
        marks = [(grid[beat], 2) for beat in half_bars]
    if marks and found is None and not halves_found and bar_line_seconds is None:
        bar_line_seconds = marks[0][0]
    if bar_line_seconds is not None and math.isfinite(bar_line_seconds):
        place = _position(grid, float(bar_line_seconds))
        halves = any(beats % 1 for _seconds, beats in marks)
        if halves and 0.25 < place % 1 < 0.75:
            # Bars that end in the middle of a beat: the beats on this side lie between the tracked ones.
            grid = [(a + b) / 2 for a, b in zip(grid, grid[1:])]
            place = _position(grid, float(bar_line_seconds))
        nearest = round(place)
        # Shorter bars before this bar line moved it against the start of the song.
        before = 0.0
        for number, (seconds, beats) in enumerate(marks):
            start = _position(grid, seconds)
            start = round(start * 2) / 2 if halves else round(start)
            following = _position(grid, marks[number + 1][0]) if number + 1 < len(marks) else None
            tracked, _usual = _tracked_beats(grid, start, beats, following)
            if start + tracked <= nearest:
                before += tracked
        if before % 1:
            # Its bars start between the beats tracked at the start of the song.
            grid = [(a + b) / 2 for a, b in zip(grid, grid[1:])]
            before += 0.5
        nearest -= int(before)
        phase_index, phase_confidence, source = nearest % meter, 1.0, "musician"
        if sections is not None and sections < 1.0:
            phase_confidence, source = sections, "drums-and-harmony"
    elif found is not None and drummed_odds is not None:
        phase_index, phase_confidence = found.first_beat % meter, found.chance
        source = "drums-and-harmony" if phase_confidence >= _MIN_BAR_CHANCE else "none"
        phase_confidence = phase_confidence if source != "none" else None
    elif found is not None:
        phase_index, phase_confidence, source = found.first_beat % meter, found.chance, "harmony"
    elif whole_bars is not None:
        phase_index, phase_confidence = whole_bars[0] % meter, whole_bars[1]
        source = "harmony" if phase_confidence >= _MIN_BAR_CHANCE else "none"
        phase_confidence = phase_confidence if source == "harmony" else None
    elif groove_start is not None:
        phase_index, phase_confidence = groove_start[0] % meter, groove_start[1]
        source = "drums-and-harmony" if phase_confidence >= _MIN_BAR_CHANCE else "none"
        phase_confidence = phase_confidence if source != "none" else None
    else:
        song_odds = heard.odds if heard is not None else None
        if meter in ODD_METRES and drummed_odds is not None:
            odds = drummed_odds(grid)
            song_odds = [statistics.fmean(odds[beat::meter]) for beat in range(meter)]
            song_odds = [beat - statistics.fmean(song_odds) for beat in song_odds]
        phase_index, phase_confidence, source = _bar_phase(grid, meter, drum_hits, notes, song_odds)
    if source == "none" and whole_bars is None and groove_start is None and drummed_odds is None:
        analysed = _analysis_phase(grid, meter, analysis_downbeats, analysis_meter_confidence)
        if analysed is not None:
            (phase_index, phase_confidence), source = analysed, "analysis"

    first_interval = statistics.median(b - a for a, b in zip(grid[:9], grid[1:9]))
    last_interval = statistics.median(b - a for a, b in zip(grid[-9:], grid[-8:]))
    if not exact and not (
        _MIN_BEAT_SECONDS <= first_interval <= _MAX_BEAT_SECONDS
        and _MIN_BEAT_SECONDS <= last_interval <= _MAX_BEAT_SECONDS
    ):
        return None

    def time_of(index: int) -> float:
        if index < 0:
            return grid[0] + index * first_interval
        if index >= len(grid):
            return grid[-1] + (index - len(grid) + 1) * last_interval
        return grid[index]

    # First downbeat at or just before the start of the recording.
    tolerance = _LEAD_IN_TOLERANCE_BEATS * first_interval
    origin = phase_index
    while time_of(origin - meter) >= -tolerance:
        origin -= meter
    while time_of(origin) < -tolerance:
        origin += meter
    if time_of(origin) > tolerance:
        origin -= meter  # the recording opens with a pickup into this downbeat
    if music_start is not None and math.isfinite(music_start):
        # A first note a little before the bar line is written on it.
        while origin + meter < len(grid) and time_of(origin + meter) <= music_start + EARLY_BEATS * first_interval:
            origin += meter

    final_index = origin + 1
    limit = max(float(end_seconds), grid[-1]) + meter * last_interval
    while time_of(final_index) <= limit:
        final_index += 1
        if final_index - origin > _MAX_BEATS:
            return None
    final_index = origin + meter * int(math.ceil((final_index - origin) / meter))
    times = [time_of(index) for index in range(origin, final_index + 1)]
    short: dict[int, float] = {}
    if marks:
        times, short = _with_short_bars(times, meter, marks, steady=sections is not None)

    tempo = 60.0 / statistics.median(b - a for a, b in zip(grid, grid[1:]))
    if mode == "steady":
        tempo = 60.0 / ((grid[-1] - grid[0]) / (len(grid) - 1))
    if not 20.0 <= tempo <= 300.0:
        return None
    return BeatGrid(
        times,
        meter=meter,
        mode=mode,
        tempo_bpm=tempo,
        bar_phase_source=source,
        bar_phase_confidence=phase_confidence,
        onset_shift_seconds=shift_seconds,
        tracked_beats=tracked_count,
        short=short,
        short_found=sections is not None or halves_found or (found is not None and bool(found.short_bars)),
    )


# A chord change this close to a 6/8 bar line (in beats) counts for that bar line.
_CHORD_CHANGE_NEAR = 0.5


def compound_bars_from(
    grid: BeatGrid, bar_line_seconds: float, music_start: float | None = None, *, by_musician: bool = True
) -> BeatGrid:
    """The same beats of a 6/8 or 12/8 grid with a bar line at the eighth nearest to a moment the musician marked.

    The dotted quarters of such bars lie between the quarter beats of the grid as often as on them, so the
    grid is read half a beat further where needed. Bar 1 is the bar in which the music starts.
    """
    eighths = round(2.0 * grid.beat_at(float(bar_line_seconds)))
    origin = eighths / 2.0 % grid.meter - grid.meter
    first = 0.0 if music_start is None else max(0.0, music_start)
    while grid.seconds_at(origin + grid.meter) <= first + EARLY_BEATS * (grid.times[1] - grid.times[0]):
        origin += grid.meter
    count = grid.meter * math.ceil((len(grid.times) - 1 - origin) / grid.meter)
    return BeatGrid(
        [grid.seconds_at(origin + step) for step in range(count + 1)],
        meter=grid.meter,
        mode=grid.mode,
        tempo_bpm=grid.tempo_bpm,
        bar_phase_source="musician" if by_musician else grid.bar_phase_source,
        bar_phase_confidence=1.0 if by_musician else grid.bar_phase_confidence,
        onset_shift_seconds=grid.onset_shift_seconds,
        tracked_beats=grid.tracked_beats,
    )


def pair_compound_bars(
    grid: BeatGrid, chord_changes: Sequence[float] | None = None, *, bar_line_seconds: float | None = None
) -> tuple[BeatGrid, str]:
    """Turn a 6/8 grid (bars of three quarter beats) into 12/8 bars of six.

    A 12/8 bar is two 6/8 bars, and the drums of a 12/8 groove (kick on beats
    1 and 3, snare on 2 and 4) repeat every 6/8 bar, so they cannot say which
    6/8 bar starts a 12/8 bar. The chords can: the pairing that puts more
    chord changes (``chord_changes``, in seconds) on 12/8 bar lines than on
    their middles wins. Returns the grid and how its pairing was decided,
    ``"chords"`` or ``"none"`` (the first 6/8 bar starts a 12/8 bar). A bar line
    the musician gave settles it (``"musician"``).
    """
    if grid.meter != 3:
        raise ValueError("Only a grid of three-beat bars can be paired into 12/8.")
    times = list(grid.times)
    votes = [0, 0]
    for seconds in chord_changes or ():
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
            continue
        position = grid.beat_at(float(seconds))
        bar_line = round(position / 3.0)
        if abs(position - 3.0 * bar_line) <= _CHORD_CHANGE_NEAR:
            votes[bar_line % 2] += 1
    source = "chords" if votes[0] != votes[1] else "none"
    if bar_line_seconds is not None:
        odd = round(grid.beat_at(bar_line_seconds) / 3.0) % 2
        votes, source = [1 - odd, odd], "musician"
    first = times[1] - times[0]
    if votes[1] > votes[0]:
        # The second 6/8 bar starts a 12/8 bar: open with a half bar of lead-in.
        times = [times[0] - step * first for step in (3, 2, 1)] + times
    if (len(times) - 1) % 6:
        last = times[-1] - times[-2]
        times += [times[-1] + step * last for step in (1, 2, 3)]
    paired = BeatGrid(
        times,
        meter=6,
        mode=grid.mode,
        tempo_bpm=grid.tempo_bpm,
        bar_phase_source=grid.bar_phase_source,
        bar_phase_confidence=grid.bar_phase_confidence,
        onset_shift_seconds=grid.onset_shift_seconds,
        tracked_beats=grid.tracked_beats,
    )
    return paired, source


__all__ = [
    "BAR_PHASE_SOURCES",
    "BEAT_GRID_VERSION",
    "GRID_MODES",
    "MIN_HALVED_BPM",
    "BeatGrid",
    "METER_CANDIDATES",
    "COMPOUND_PULSES",
    "build_beat_grid",
    "compound_bars_from",
    "infer_compound",
    "infer_meter",
    "pair_compound_bars",
    "quarter_beats_from_eighths",
    "halved_beats",
    "odd_bar_beats",
    "odd_bar_start",
    "quarter_beats_on_the_kick",
    "settled_beats",
    "unevenness",
]
