"""The beat of a song whose drums keep one steady tempo, when the beat tracker slips.

Most pop is played to a click: over a whole song the drum hits fall on the sixteenths of one tempo, and that tempo
shows to a tenth of a percent. A beat tracker knows only coarse tempos. It can lock onto one a few percent off, fall
behind, and jump a part of a beat every few bars. Every bar line, length and chord is wrong then, and following the
audio again at the right tempo slips again.

So the tracked beat is held against the drums. Only when their hits fall far better on a steady grid than on the
tracked beats, and kicks and snares lie on the beats of that grid, does it take their place. A song whose tempo
really moves fits its tracked beats better, and keeps them.

A tracker can also follow a tempo that nobody plays, such as four beats where three are played. Then the hits stand
anywhere between its beats, while they still stand on the sixteenths of the played tempo, even if it moves a little. So
where the tracked beats fit no hits at all, that tempo is looked for among all others. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
import math

import numpy as np

#: Sixteenths that swing lie on sixths of the beat.
_SIXTEENTHS, _SWUNG_SIXTEENTHS = 4, 6
#: A tempo is looked for this far around the tracked one.
_REACH = 0.07
_STEP_BPM = 0.01
_MIN_HITS, _MIN_BEATS = 40, 16
#: How sharply the hits must fall on one steady grid, from 0 to 1, and how much better than on the tracked beats.
#: In 160 test songs the grid is at most 0.16 better, but for the one whose beat slips, where it is 0.50 better.
_STEADY, _BETTER = 0.85, 0.3
#: How near a beat counts as on it, and how much of the kicks, the snares and a backbeat must be there, of 3.
_ON_THE_BEAT = 0.1
_LEAST_FIT = 2.0
#: Hip-hop has kicks between the beats and more snares than the backbeat. There this lead over any other part of the beat will do,
#: and so many kicks on it, which a slow shuffle counted half as fast again does not have. It fits the tracked beats this much less.
_CLEAR_FIT, _SOME_KICKS, _BETTER_FOR_SWUNG = 0.4, 0.25, 0.2
_BLOCK = 256
#: Tracked beats that the hits stand on less sharply than this have nothing to do with them. Songs tracked rightly,
#: or at twice their tempo, have 0.35 and more.
_UNRELATED = 0.2
#: How sharply the hits must stand on another tempo within a few seconds, and the tempos that are tried.
_HALF_AS_WELL = 0.8
_RELATED, _SLOWEST_BPM, _FASTEST_BPM = 0.55, 60.0, 220.0
#: Kicks in sixteenths at 180 beats per minute come every 83 ms, and where each is heard is too rough for that. A tempo on
#: which the hits stand less sharply still counts if it is so many times sharper than nine in ten others, and the snare
#: plays so much of a backbeat there. In triplets another tempo stands out as well, but at most 52% of the snares fit it.
_LEAST_RELATED, _STANDS_OUT, _BACKBEAT = 0.15, 4.0, 0.7
#: In dense metal many fills hide the backbeat, and the kicks are too rough to show one tempo. Then the snare chooses among those on
#: which the hits stand half as sharply as on the best and so many times more than on nine in ten others. It needs so much more of a
#: backbeat there than on the tracked beats, and more than snares at random places, which have 0.34.
_SOME_BACKBEAT = 0.4
_HALF_AS_SHARP, _ABOVE_MOST, _SAME_PEAK, _MUCH_MORE_OF_A_BACKBEAT = 0.5, 3.0, 0.03, 0.07
#: Hits that stand on the thirds#: In dense metal the hits are never that sharp. There a steady tempo has to stand out so many times from all that differ by a
#: hundredth, and the snare needs so much more of its backbeat on it than on the tracked beats.
_ALONE, _SAME_STEADY_TEMPO, _MORE_ON_THE_GRID = 2.5, 0.01, 0.1
#: Hits that stand on the thirds of the tracked beats this sharply, with a backbeat there, are triplets and no other tempo.
_IN_THIRDS = 0.4
#: So many of the tracked beats of such a song lie beside the played ones before any is moved.
_MANY_ASIDE = 0.15
#: The drums of a few bars have to fit another third so much better, of 3, before the tracker counts as slipped there.
_SLIPPED, _SNARES_OF_A_SLIP = 0.5, 4
#: A snare on every beat of a song up to this tempo is a backbeat at twice the tempo.
_SURELY_HALF_BPM = 95.0
#: Both halves of these snares are the same stroke then, so each is so much of them: 44% and more in 22 songs. Ghost notes around a
#: backbeat can look alike, but are fewer: 28% in a pop song.
_LESSER_HALF = 0.35
#: Above it, a soul beat is told from punk at up to 220 by the kick. In punk it is between the snares in so many beats, and
#: hardly ever with a snare: 3% of the kicks at most in 15 songs, where 18 soul songs have 8% or more. Then fewer snares a
#: beat will do, as some are not heard.
_KICKS_BETWEEN, _KICKS_WITH_SNARES, _LEAST_SNARES = 0.45, 0.05, 0.5
#: A tempo is held against the hits of so many seconds at once, so that it may move over the song.
_WINDOW_SECONDS, _WINDOW_HITS = 8.0, 12
_COARSE_STEP_BPM = 0.1
#: The snare speaks for the beats of a tempo half as fast again if it has so much more of a backbeat there. It is 0.16 and more in
#: 36 songs at such a tempo, and at most 0.02 in hip-hop with swung sixteenths.
_MORE_OF_A_BACKBEAT = 0.08
#: A backbeat halfway between the beats: how near counts as there, the fewest snares, and how many of them lie there. It is 74% and
#: more in the metal songs whose beats were half a beat aside. At most 54% of their kicks are on those beats and 22% or more on the
#: second and fourth sixteenths. Dance music with claps between the beats has 61% of its kicks on them, or hardly any sixteenths.
_BESIDE_A_BEAT, _SNARES_BETWEEN, _MOSTLY = 0.15, 12, 0.7
_KICK_ON_THE_BEAT, _RUNNING_KICKS = 0.6, 0.15
#: A snare between nearly every other pair of beats, and hardly any elsewhere, leaves less doubt than the kicks. The claps of dance
#: music are fewer, or as often on the beats.
_WHOLE_BACKBEAT, _NEARLY_ALL, _KICK_BESIDE_A_WHOLE_ONE = 0.4, 0.85, 0.7
#: How much a note that starts on the beat says about where the beat is, against a kick, a snare or a backbeat.
_NOTES_ON_THE_BEAT = 1.0


def steady_beats(
    tracked: Sequence[float], onsets: Sequence[float], drum_hits: Sequence[tuple[float, str]]
) -> tuple[list[float], float] | None:
    """The beats that the drums keep, and their tempo; ``None`` where the ``tracked`` beats can stay.

    ``onsets`` are the times of all drum hits, and ``drum_hits`` those named ``"low"`` (kick) and ``"mid"`` (snare).
    """
    beats, hits = np.asarray(tracked, dtype=float), np.asarray(onsets, dtype=float)
    if len(beats) < _MIN_BEATS or len(hits) < _MIN_HITS or beats[-1] <= beats[0]:
        return None
    return _on_a_steady_grid(beats, hits, drum_hits, _SIXTEENTHS) or _on_a_steady_grid(beats, hits, drum_hits, _SWUNG_SIXTEENTHS)


def _on_a_steady_grid(
    beats: np.ndarray, hits: np.ndarray, drum_hits: Sequence[tuple[float, str]], parts: int
) -> tuple[list[float], float] | None:
    """The same for a grid that divides the beat in so many ``parts``."""
    usual = 60.0 * (len(beats) - 1) / (beats[-1] - beats[0])
    tempos = np.arange(usual * (1 - _REACH), usual * (1 + _REACH), _STEP_BPM)
    sharp = np.concatenate(
        [np.abs(_turns(hits, tempos[first : first + _BLOCK, None] * parts)) for first in range(0, len(tempos), _BLOCK)]
    )
    best = int(np.argmax(sharp))
    bpm = float(tempos[best])
    inside = hits[(hits >= beats[0]) & (hits <= beats[-1])]
    swung = parts == _SWUNG_SIXTEENTHS
    rough = sharp[best] < _STEADY
    if not len(inside) or rough and (swung or not _snare_prefers(beats, drum_hits, tempos, sharp)):
        return None
    places = np.interp(inside, beats, np.arange(len(beats)))
    if not rough and sharp[best] - abs(_turns(places, 60.0 * parts)) < (_BETTER_FOR_SWUNG if swung else _BETTER):
        return None
    # Where the parts of the beat lie is known; one of them is the beat.
    aside = float(np.angle(_turns(hits, bpm * parts))) / (2 * math.pi) / parts
    fits = sorted(((_fit(drum_hits, bpm, aside + step / parts), aside + step / parts) for step in range(parts)), reverse=True)
    (fit, start), (next_fit, _start) = fits[:2]
    if fit < _LEAST_FIT and not rough:
        kicks = np.array([time * bpm / 60 for time, voice in drum_hits if voice == "low"]) - start
        if not swung or fit - next_fit < _CLEAR_FIT or _share(kicks - np.round(kicks)) < _SOME_KICKS:
            return None
    first = math.ceil(beats[0] * bpm / 60 - start - 0.5)
    last = math.floor(beats[-1] * bpm / 60 - start + 0.5)
    times = [(beat + start) * 60 / bpm for beat in range(first, last + 1)]
    return [time for time in times if time >= 0], bpm


def _snare_prefers(beats: np.ndarray, drum_hits: Sequence[tuple[float, str]], tempos: np.ndarray, sharp: np.ndarray) -> bool:
    """Whether hits heard roughly still show one steady tempo, on which the snare has more of its backbeat than on the ``beats``."""
    best = int(np.argmax(sharp))
    others = sharp[np.abs(tempos / tempos[best] - 1) > _SAME_STEADY_TEMPO]
    snares = np.array([time for time, voice in drum_hits if voice == "mid"])
    if sharp[best] < _ALONE * others.max() or len(snares) < _MIN_BEATS:
        return False
    share = _backbeat([snares[first : first + _WINDOW_HITS] for first in range(0, len(snares), _WINDOW_HITS)], float(tempos[best]))
    return share >= max(_SOME_BACKBEAT, _backbeat_on(snares, beats) + _MORE_ON_THE_GRID)


def beats_of_the_hits(
    tracked: Sequence[float], onsets: Sequence[float], drum_hits: Sequence[tuple[float, str]], starts: Sequence[float]
) -> tuple[list[float], float] | None:
    """The beats the drums play and their tempo, where the ``tracked`` beats fit none of their hits; else ``None``.

    ``starts`` are the times at which notes start. They help to say which sixteenth is the beat.
    """
    beats, hits = np.asarray(tracked, dtype=float), np.sort(np.asarray(onsets, dtype=float))
    if len(beats) < _MIN_BEATS or len(hits) < _MIN_HITS or beats[-1] <= beats[0]:
        return None
    windows = [
        part for first in np.arange(hits[0], max(hits[0] + 1, hits[-1] - _WINDOW_SECONDS / 2), _WINDOW_SECONDS / 2)
        if len(part := hits[(hits >= first) & (hits < first + _WINDOW_SECONDS)]) >= _WINDOW_HITS
    ]
    if not windows:
        return None
    count = sum(len(part) for part in windows)
    numbers = np.arange(len(beats))
    # Only hits between two tracked beats can be placed.
    places = [np.interp(part[(part >= beats[0]) & (part <= beats[-1])], beats, numbers) for part in windows]
    if sum(len(part) * float(_sharpness(part, 60.0 * _SIXTEENTHS)) for part in places if len(part) > 1) / count >= _UNRELATED:
        return None
    if _plays_triplets(places, np.interp([time for time, voice in drum_hits if voice == "mid"], beats, numbers), len(beats)):
        return None
    tempos = np.arange(_SLOWEST_BPM, _FASTEST_BPM, _COARSE_STEP_BPM)
    sharp = sum(len(part) * _sharpness(part, tempos[:, None] * _SIXTEENTHS) for part in windows) / count
    best = int(np.argmax(sharp))
    vague = bool(sharp[best] < _RELATED)
    half = np.abs(tempos - tempos[best] / 2) < 0.01 * tempos[best]
    if half.any() and sharp[half].max() >= _HALF_AS_WELL * sharp[best]:
        best = int(np.argmax(np.where(half, sharp, 0.0)))  # a few quick strokes do not make the beat twice as fast
    bpm, usual, by_the_snare = float(tempos[best]), 60.0 * (len(beats) - 1) / (beats[-1] - beats[0]), False
    if vague:
        snares = [np.array([time for time, voice in drum_hits if voice == "mid" and part[0] <= time <= part[-1]]) for part in windows]
        found = None
        if sharp[best] >= max(_LEAST_RELATED, _STANDS_OUT * float(np.percentile(sharp, 90))):
            # Where the snare has no backbeat, the hits may only be too rough to show the sixteenths of a tempo twice as fast.
            found = next((fast for fast in (bpm, 2 * bpm) if fast <= _FASTEST_BPM and _backbeat(snares, fast) >= _BACKBEAT), None)
        if found is None:
            found, by_the_snare = _tempo_of_the_backbeat(tempos, sharp, snares, usual), True
        if found is None:
            return None
        bpm = found
    # How far the sixteenths lie aside in every window, followed through the song, says how the tempo moves.
    middles = np.array([part.mean() for part in windows])
    aside = np.unwrap([float(np.angle(_turns(part, bpm * _SIXTEENTHS))) for part in windows]) / (2 * math.pi) / _SIXTEENTHS
    if len(windows) > 1:  # a tempo that moves at the ends of the song goes on moving there
        for end, inner, edge in ((0, 1, min(hits[0], beats[0])), (-1, -2, max(hits[-1], beats[-1]))):
            slope = (aside[end] - aside[inner]) / (middles[end] - middles[inner])
            outer = aside[end] + slope * (edge - middles[end])
            middles, aside = (np.append(middles, edge), np.append(aside, outer)) if end else (np.insert(middles, 0, edge), np.insert(aside, 0, outer))

    def beat_of(times: np.ndarray) -> np.ndarray:
        return times * bpm / 60 - np.interp(times, middles, aside)

    voices = {voice: beat_of(np.array([time for time, named in drum_hits if named == voice])) for voice in ("low", "mid")}
    notes = beat_of(np.asarray(starts, dtype=float))
    steps = [step / _SIXTEENTHS for step in range(_SIXTEENTHS)]
    start = max(steps, key=lambda step: _fit_of(voices, step) + _NOTES_ON_THE_BEAT * _share(notes - step - np.round(notes - step)))
    line = np.arange(max(0.0, beats[0]), beats[-1], 0.02)
    counted = beat_of(line) - start
    wanted = np.arange(math.ceil(counted[0]), math.floor(counted[-1]) + 1)
    played = np.interp(wanted, counted, line)
    snares = np.array([time for time, voice in drum_hits if voice == "mid"])
    if not by_the_snare and abs(bpm / usual - 1.5) < 0.1 and _backbeat_on(snares, played) < _backbeat_on(snares, _evened(beats)) + _MORE_OF_A_BACKBEAT:
        return None  # swung sixteenths also lie on the sixteenths of a tempo half as fast again
    return played.tolist(), bpm


def _tempo_of_the_backbeat(tempos: np.ndarray, sharp: np.ndarray, snares: Sequence[np.ndarray], usual: float) -> float | None:
    """The tempo on which the snare has most of a backbeat, of those the hits stand on best; ``None`` if the ``usual`` one is as good."""
    likely: list[float] = []
    for index in np.argsort(-sharp):
        if sharp[index] < max(_HALF_AS_SHARP * sharp.max(), _ABOVE_MOST * float(np.percentile(sharp, 90))):
            break
        if all(abs(tempos[index] / bpm - 1) > _SAME_PEAK for bpm in likely):
            likely.append(float(tempos[index]))
    if not likely:
        return None
    best = max(likely, key=lambda bpm: _backbeat(snares, bpm))
    if 2 * best <= _FASTEST_BPM and _backbeat(snares, 2 * best) >= _backbeat(snares, best):
        best *= 2
    return best if _backbeat(snares, best) >= max(_SOME_BACKBEAT, _backbeat(snares, usual) + _MUCH_MORE_OF_A_BACKBEAT) else None


def _evened(beats: np.ndarray) -> np.ndarray:
    """The beats without what comes again in every bar, as a tracker is drawn to the same early stroke each time."""
    inner = np.convolve(beats, [1 / 8, 1 / 4, 1 / 4, 1 / 4, 1 / 8], mode="valid")
    usual = (beats[-1] - beats[0]) / (len(beats) - 1)
    return np.concatenate([inner[0] - usual * np.array([2, 1]), inner, inner[-1] + usual * np.array([1, 2])])


def _backbeat_on(snares: np.ndarray, beats: np.ndarray) -> float:
    """The share of the snares on every other one of these beats, where a few snares at a time may say which."""
    places = np.interp(snares, beats, np.arange(len(beats)))
    return _backbeat([places[first : first + _WINDOW_HITS] for first in range(0, len(places), _WINDOW_HITS)], 60.0)


def beats_of_the_triplets(strokes: Sequence[float], drum_hits: Sequence[tuple[float, str]], beats: int) -> list[float] | None:
    """The beats of a song in triplets whose snare has a backbeat, where the tracked ones lie beside them; else ``None``.

    All are places counted in the tracked ``beats``. The strokes say where the thirds are, the kicks and the snares which of
    them is the beat. A tracker may slip by a third, so every few bars are judged by themselves.
    """
    places = np.sort(np.asarray(strokes, dtype=float))
    if beats < _MIN_BEATS or len(places) < _MIN_HITS:
        return None
    voices = {voice: np.array([at for at, named in drum_hits if named == voice], dtype=float) for voice in ("low", "mid")}
    within = lambda times, first: times[(times >= first) & (times < first + _MIN_BEATS)]  # noqa: E731
    firsts = range(0, beats, _MIN_BEATS)
    if not _plays_triplets([within(places, first) for first in firsts], voices["mid"], beats):
        return None
    moved: list[float] = []
    after: float | None = None
    for first in firsts:
        strokes_there, voices_there = within(places, first), {voice: within(times, first) for voice, times in voices.items()}
        if len(strokes_there) >= _WINDOW_HITS and len(voices_there["mid"]):
            third = float(np.angle(_turns(strokes_there, 180.0))) / (2 * math.pi) / 3
            steps = [(third + step / 3 + 0.5) % 1 - 0.5 for step in range(3)]
            fits = {step: _fit_of(voices_there, step) for step in steps}
            best = max(steps, key=fits.__getitem__)
            going_on = best if after is None else min(steps, key=lambda step: abs((step - after + 0.5) % 1 - 0.5))
            after = best if fits[best] - fits[going_on] > _SLIPPED and len(voices_there["mid"]) >= _SNARES_OF_A_SLIP else going_on
        moved += [beat + (after or 0.0) for beat in range(first, min(beats, first + _MIN_BEATS))]
    aside = np.abs(np.array(moved) - np.arange(beats))
    if np.mean(aside > _ON_THE_BEAT) < _MANY_ASIDE:
        return None
    return [place for number, place in enumerate(moved) if 0 <= place <= beats - 1 and (not number or place - moved[number - 1] > 0.5)]


def drums_in_threes(strokes: Sequence[float], snares: Sequence[float]) -> bool:
    """Whether the drums play triplets under a backbeat; strokes and snares are places counted in beats."""
    places = np.asarray(strokes, dtype=float)
    if len(places) < _MIN_HITS:
        return False
    beats = int(places.max()) + 1
    windows = [places[(places >= first) & (places < first + _MIN_BEATS)] for first in range(0, beats, _MIN_BEATS)]
    return _plays_triplets(windows, np.asarray(snares, dtype=float), beats)


def _plays_triplets(windows: Sequence[np.ndarray], snares: np.ndarray, beats: int) -> bool:
    """Whether the hits divide the tracked beats in three and the snare has its backbeat on them; all are places in ``beats``.

    Four strokes at three quarters of the tempo look the same but for the snare, which is seldom on every other tracked beat then.
    """
    parts = [part for part in windows if len(part) > 1]
    thirds = sum(len(part) * float(_sharpness(part, 180.0)) for part in parts) / max(1, sum(map(len, parts)))
    if thirds < _IN_THIRDS or not len(snares):
        return False
    return _backbeat([snares[(snares >= first) & (snares < first + _MIN_BEATS)] for first in range(0, beats, _MIN_BEATS)], 60.0) >= _BACKBEAT


def snare_on_every_beat(snares: Sequence[float], beats: int, bpm: float, kicks: Sequence[float] = ()) -> bool:
    """Whether a slow song has a snare on every beat: then it is as good as surely twice as fast, with a plain backbeat.

    ``snares`` and ``kicks`` are places counted in the ``beats``. A snare that says the same of the beats as they are changes nothing.
    """
    places = np.asarray(snares, dtype=float)
    if bpm > _FASTEST_BPM / 2 or beats < _MIN_BEATS:
        return False
    punk = _kicks_between(np.asarray(kicks, dtype=float), places, beats)
    if len(places) < (_LEAST_SNARES if punk else _BACKBEAT) * beats or bpm > _SURELY_HALF_BPM and not punk:
        return False
    parts = [places[(places >= first) & (places < first + _MIN_BEATS)] for first in range(0, beats, _MIN_BEATS)]
    # Counted in beats, 60 per minute is every other beat and 120 is every one.
    if not _backbeat(parts, 120.0) >= _BACKBEAT > _backbeat(parts, 60.0):
        return False
    off = lambda step: places - step - np.round(places - step)  # noqa: E731
    step = max(np.arange(2 * _SIXTEENTHS) / (2 * _SIXTEENTHS), key=lambda step: _share(off(step)))
    odd = float((np.round(places - step)[np.abs(off(step)) < _ON_THE_BEAT] % 2).mean())
    return min(odd, 1 - odd) >= _LESSER_HALF


def backbeat_between(snares: Sequence[float], kicks: Sequence[float], beats: int) -> bool:
    """Whether the beats of dense metal lie halfway between these, as its snare plays the backbeat there.

    Its kicks run on all sixteenths and say nothing. A kick on the beats, as in dance music, makes the snares claps beside it.
    """
    near = lambda places, step: np.abs(places - step - np.round(places - step)) < _BESIDE_A_BEAT  # noqa: E731
    snare, kick = np.asarray(snares, dtype=float), np.asarray(kicks, dtype=float)
    between = near(snare, 0.5)
    if between.sum() < _SNARES_BETWEEN or not len(kick) or between.mean() < _MOSTLY or near(snare, 0.0).mean() > 1 - _MOSTLY:
        return False
    odd = float((np.floor(snare[between]) % 2).mean())
    backbeat, kicked = max(odd, 1 - odd), float(near(kick, 0.0).mean())
    if between.sum() >= _WHOLE_BACKBEAT * beats and min(between.mean(), backbeat) >= _NEARLY_ALL:
        return kicked < _KICK_BESIDE_A_WHOLE_ONE
    return backbeat >= _BACKBEAT and kicked < _KICK_ON_THE_BEAT and float((near(kick, 0.25) | near(kick, 0.75)).mean()) >= _RUNNING_KICKS


def _kicks_between(kicks: np.ndarray, snares: np.ndarray, beats: int) -> bool:
    """Whether the kick plays halfway between the snares of most beats, and hardly ever with one."""
    if not len(kicks) or not len(snares):
        return False
    gaps = np.abs(kicks[:, None] - snares[None, :])
    between = np.abs(gaps - 0.5).min(axis=1) < _ON_THE_BEAT
    return len(set(np.round(kicks[between] * 2).tolist())) >= _KICKS_BETWEEN * beats and (gaps.min(axis=1) < _ON_THE_BEAT).mean() <= _KICKS_WITH_SNARES


def _backbeat(snares: Sequence[np.ndarray], bpm: float) -> float:
    """The share of the snares on every other beat, whichever it is in each part of the song."""
    counted = [part * bpm / 60 for part in snares if len(part)]
    steps = np.arange(2 * _SIXTEENTHS * 2) / (2 * _SIXTEENTHS)
    there = sum(max(_share((part - step + 1) % 2 - 1) * len(part) for step in steps) for part in counted)
    return there / max(1, sum(map(len, counted)))


def _turns(times: np.ndarray, bpm: np.ndarray | float) -> np.ndarray:
    """The mean place of ``times`` on a circle that turns once a beat: its length is 1 when all lie alike."""
    return np.exp(2j * math.pi * times * bpm / 60).mean(axis=-1)


def _sharpness(times: np.ndarray, bpm: np.ndarray | float) -> np.ndarray:
    """How alike the places are, from 0 to 1, without what a few places have in common by chance."""
    alike = np.abs(_turns(times, bpm)) ** 2
    return np.sqrt(np.maximum(0.0, (len(times) * alike - 1) / (len(times) - 1)))


def _fit(drum_hits: Sequence[tuple[float, str]], bpm: float, start: float) -> float:
    """The share of kicks on a beat, of snares on a beat, and of snares on every other one."""
    places = {voice: np.array([time * bpm / 60 for time, named in drum_hits if named == voice]) for voice in ("low", "mid")}
    return _fit_of(places, start)


def _fit_of(places: dict[str, np.ndarray], start: float) -> float:
    """The same for hits whose place is known in beats, when the beats lie ``start`` after whole numbers."""
    on_a_beat = sum(_share(place - start - np.round(place - start)) for place in places.values())
    return on_a_beat + max(_share((places["mid"] - start - beat + 1) % 2 - 1) for beat in (0, 1))


def _share(distances: np.ndarray) -> float:
    return float((np.abs(distances) < _ON_THE_BEAT).mean()) if len(distances) else 0.0


__all__ = ["backbeat_between", "beats_of_the_triplets", "drums_in_threes", "beats_of_the_hits", "snare_on_every_beat", "steady_beats"]
