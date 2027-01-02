"""Read-only score preview built on demand from published job artifacts.

This module is the HTTP-facing half of the score-construction vertical slice.
It combines the already-published raw transcription (pitched-note evidence)
with audio-analysis tempo/meter evidence into the versioned draft score
document from :mod:`app.score_construction` and renders stdlib-only MIDI and
MusicXML bytes. It performs no database writes, no filesystem writes, and no
network access.

Honesty rules:
- transcription and tempo evidence are both required; nothing is invented;
- meter falls back to a 4/4 draft grid only with an explicit warning;
- chord-symbol measure mapping is deferred and reported, not fabricated.
"""

from __future__ import annotations

import bisect
import copy
import hashlib
import json
import math
import os
import stat
from dataclasses import replace
import statistics
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from app.analysis import (
    ANALYSIS_JSON_RELATIVE_PATH,
)
from app.bar_path import BarPath, find_bars
from app.beat_grid import (
    BEAT_GRID_VERSION,
    BeatGrid,
    MIN_DRUM_HITS,
    beat_position,
    beats_on_the_snare,
    smooth_beats,
    build_beat_grid,
    compound_bars_from,
    halved_beats,
    infer_compound,
    infer_meter,
    odd_bar_beats,
    odd_bar_start,
    pair_compound_bars,
    quarter_beats_from_eighths,
    quarter_beats_on_the_kick,
    settled_beats,
)
from app.beats_in_threes import grid_in_threes, in_threes, more_on_thirds
from app.chosen_six_eight import FASTEST_BPM, eighths_of_six_eight
from app.chosen_tempo import (
    TEMPO_SOURCE_DRUMS,
    TEMPO_SOURCE_MUSICIAN,
    TEMPO_SOURCE_NOTES,
    ChosenTempoError,
    chosen_timing,
    quarter_tempo,
    timing_that_runs_evenly,
    timing_through_stops,
    timing_the_drums_support,
)
from app.config import Settings
from app.note_beats import beats_of_the_notes
from app.note_tempo import beats_that_notes_divide
from app.drummed_bars import drummed_bar_odds
from app.groove_bars import BEATS_PER_BAR, GrooveBars, Heard, find_groove_bars, lead_between, odds_of_beats, running_sixteenths
from app.score_sources import (
    COMPOUND_METER_REQUESTS,
    ODD_EIGHTHS_REQUESTS,
    MAX_TEMPO_REQUEST,
    stored_bar_line_request,
    encode_short_bars_request,
    stored_short_bars_request,
    encode_tapped_beats_request,
    stored_tapped_beats_request,
    tapped_beats_identity,
    stored_meter_request,
    stored_tempo_request,
)
from app.faint_notes import SOFT_WARNING
from app.note_model import DOUBT_WARNING, ECHO_WARNING, STRAY_WARNING, is_doubtful
from app.percussion_interpretation import broad_voice_for_hit
from app.review_notes import counted
from app.score_construction import (
    SCORE_BUILDER_VERSION,
    SCORE_SCHEMA_VERSION,
    ScoreConstructionError,
    build_score_document,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.odd_metres import ODD_METRES, bars_around, bars_in_one, odd_metre
from app.sections import bars_in_parts, bars_in_sections, bars_with_marks
from app.short_bars import SHORT_BAR_KEY, measure_beats, signature_of
from app.slipping_beat import beats_in_line, even_stretches, lie_apart, tracker_wandered
from app.slow_shuffle import slow_shuffle_beats
from app.samba_kick import SLOWEST_SAMBA_BPM, beat_of_the_kick, kick_beside, kick_on_every_beat, lone_kick, snare_outweighs, steady_kick
from app.steady_drums import backbeat_between, beats_of_the_triplets, drums_in_threes, beats_of_the_hits, snare_on_every_beat, steady_beats
from app.tempo_changes import SAME_CHANGE_SECONDS, tempo_changes
from app.sixteenth_slip import beats_in_the_groove
from app.stops import Joined, joined_at_stops, silences
from app.swung_beats import swung_beats
from app.single_line import written_as_one_line
from app.six_eight import eighths_grouped
from app.tapped_beats import even_taps, place_taps, quarters_from_dotted, tapped_eighths, with_missed_taps, without_double_taps
from app.transcription_events import (
    RAW_TRANSCRIPTION_RELATIVE_PATH,
    RawTranscriptionError,
    load_raw_transcription,
)
from app.three_or_six import SIX_EIGHT
from app.tune_beats import tune_beats
from app.walking_beats import beats_of_a_walk
from app.walking_bars import bars_by_chords, three_or_four

_METER_FALLBACK = 4
# Beats are even when so many in a row differ by no more than this share, and a tracker may take so many to find them.
_EVEN_BEATS, _EVEN, _LONGEST_STUMBLE = 8, 0.025, 16
_FIRST_TEMPI = ("misheardBpm", "stumblingBpm", "unplayedBpm", "swungBpm", "backbeatBpm", "halfSpeedBpm")
_CYMBAL_WEIGHT = 0.2  # hi-hats and cymbals play between the beats as well, so they say little about how late taps are
_SAME_TEMPO = 0.04  # a tempo the musician counts may be this much beside the one that is found
_FASTEST_IN_HALVES_BPM = 110.0  # up to this tempo of the musician, half beats are followed without drums
_FASTEST_ODD_QUARTERS_BPM = 200.0  # five or seven beats to the bar that are faster are eighths
_SAME_TEMPO = 0.08  # a tapped tempo is a little off
_MAX_ANALYSIS_BYTES = 8 * 1024 * 1024
#: By how much the music must like beats put in line better than the tracked ones, in log odds summed over the stretches
#: that they move.
_IN_LINE_LEAD = 0.5
#: So often the silences of a song are fitted anew when its tempo changed.
_STOP_ROUNDS = 3
_LONGEST_GROOVE = 8  # beats after which it repeats, where they may be eighths
_EDGE_SECONDS = 0.05  # a beat this far outside an even stretch still belongs to it


def _analysis_directory_state(paths: tuple[Path, ...]) -> tuple:
    state = []
    for path in paths:
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ScorePreviewError("Saved audio analysis directory is unsafe.")
        state.append((info.st_dev, info.st_ino, info.st_mode))
    return tuple(state)


def _analysis_file_state(info: os.stat_result) -> tuple:
    state = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
    # Windows lstat and fstat can report different creation-time values for
    # the same unchanged file. ctime is a mutation guard only on POSIX.
    return state if os.name == "nt" else (*state, info.st_ctime_ns)


def _reject_analysis_constant(value: str) -> None:
    raise ValueError("Non-finite analysis JSON is invalid.")


def _load_score_analysis(job_id: str, settings: Settings) -> Mapping | None:
    """Read bounded, stable analysis evidence after raw loader validates the ID."""
    job_dir = settings.exports_dir / job_id
    analysis_dir = job_dir / "analysis"
    path = analysis_dir / "audio-analysis.json"
    directories = (settings.exports_dir, job_dir, analysis_dir)
    try:
        directory_state = _analysis_directory_state(directories)
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ScorePreviewError("Saved audio analysis is unavailable.") from exc
    if not stat.S_ISREG(before.st_mode) or before.st_size > _MAX_ANALYSIS_BYTES:
        raise ScorePreviewError("Saved audio analysis is unsafe or too large.")
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    try:
        with os.fdopen(os.open(path, flags), "rb") as reader:
            opened = os.fstat(reader.fileno())
            if _analysis_file_state(opened) != _analysis_file_state(before):
                raise ScorePreviewError("Saved audio analysis changed during validation.")
            data = reader.read(_MAX_ANALYSIS_BYTES + 1)
            after_read = os.fstat(reader.fileno())
        if (
            len(data) > _MAX_ANALYSIS_BYTES
            or _analysis_file_state(before) != _analysis_file_state(after_read)
            or _analysis_file_state(before) != _analysis_file_state(path.lstat())
            or directory_state != _analysis_directory_state(directories)
        ):
            raise ScorePreviewError("Saved audio analysis changed during validation.")
    except OSError as exc:
        raise ScorePreviewError("Saved audio analysis could not be read safely.") from exc
    try:
        payload = json.loads(data.decode("utf-8"), parse_constant=_reject_analysis_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ScorePreviewError("Saved audio analysis is unreadable.") from exc
    if (
        not isinstance(payload, Mapping)
        or type(payload.get("schemaVersion")) is not int
        or payload["schemaVersion"] != 1
    ):
        raise ScorePreviewError("Saved audio analysis schema is invalid.")
    return payload


def _optional_confidence(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    confidence = float(value)
    if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
        return None
    return confidence


class ScorePreviewUnavailableError(RuntimeError):
    """A score preview cannot be built because required evidence is missing."""


class ScorePreviewError(RuntimeError):
    """A score preview cannot be built because saved evidence is invalid."""


def _record_pointer(record: Mapping[str, Any]) -> None:
    if (
        record.get("preparation_status") != "completed"
        or record.get("analysis_status") != "completed"
    ):
        raise ScorePreviewUnavailableError(
            "Completed source preparation and audio analysis are required before score preview."
        )
    if (
        record.get("analysis_json_file_name") != ANALYSIS_JSON_RELATIVE_PATH
        or not isinstance(record.get("analysis_version"), str)
        or not record.get("analysis_version")
    ):
        raise ScorePreviewUnavailableError(
            "A published versioned audio analysis is required before score preview."
        )
    if record.get("transcription_status") != "completed":
        raise ScorePreviewUnavailableError(
            "A completed raw transcription is required before score preview."
        )
    if (
        record.get("transcription_artifact_file_name")
        != RAW_TRANSCRIPTION_RELATIVE_PATH
    ):
        raise ScorePreviewUnavailableError(
            "A published raw transcription is required before score preview."
        )


_BASS_SOURCE_KINDS = frozenset({"bass", "mix_bass"})


def _grid_drum_hits(raw_transcription: Mapping[str, Any]) -> tuple[list[float], list[tuple[float, str]], float]:
    """Percussion onsets, kick- and snare-like hits, and the latest event time."""
    onsets: list[float] = []
    drum_hits: list[tuple[float, str]] = []
    end_seconds = 0.0
    for event in raw_transcription.get("percussionEvents", ()):
        seconds = event.get("timeSeconds") if isinstance(event, Mapping) else None
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            continue
        onsets.append(float(seconds))
        end_seconds = max(end_seconds, float(seconds))
        for hit in event.get("hits", ()):
            if not isinstance(hit, Mapping) or not isinstance(hit.get("kind"), str):
                continue
            confidence = hit.get("confidence")
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                continue
            voice, resolved = broad_voice_for_hit(hit["kind"], float(confidence))
            if resolved and voice in ("low_drum", "mid_drum"):
                drum_hits.append((float(seconds), "low" if voice == "low_drum" else "mid"))
    return onsets, drum_hits, end_seconds


def _grid_notes(raw_transcription: Mapping[str, Any]) -> list[tuple[float, float, int, float]]:
    """Every pitched note as start, end, MIDI note and confidence, without the soft ones of :mod:`app.faint_notes`."""
    notes = []
    # What a tune alone leaves over are its echoes. In a mix they still tell something.
    alone = written_as_one_line(raw_transcription.get("warnings") or ())
    for event in raw_transcription.get("pitchedNoteEvents", ()):
        if not isinstance(event, Mapping) or {SOFT_WARNING, *([ECHO_WARNING] if alone else [])} & set(event.get("warnings") or ()):
            continue
        values = [event.get(key) for key in ("startSeconds", "endSeconds", "midiNote", "confidence")]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in values):
            continue
        start, end, midi, confidence = values
        notes.append((float(start), float(end), int(midi), float(confidence)))
    return notes


def score_timing(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    timing: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
) -> dict[str, Any]:
    """The timing bars and chords follow, with the bars themselves as ``barsInThrees`` where their beats are three eighths.

    That is the case in a song in four whose other notes lie on thirds of the beat (:mod:`app.beats_in_threes`), which
    is written in 12/8, and in one in three quarters whose notes fall in two groups (:mod:`app.six_eight`), which is
    written in 6/8. Without drums, such a song in four is followed again in eighths and written in 6/8, as
    ``dottedBeatsTracked``. A time signature the musician chose decides.
    """
    set_by_hand = _in_set_parts(job_id, settings, record, timing, raw_transcription)
    if set_by_hand is not None:
        return set_by_hand
    heard = _heard_at_chosen_tempo(job_id, settings, record, timing, raw_transcription)
    if heard is not None and heard[1]:
        return heard[0]
    timing = _timing_of_the_beats(job_id, settings, record, timing, raw_transcription) if heard is None else heard[0]
    request = stored_meter_request(record)
    if request is None:
        in_sections = _in_sections(timing, raw_transcription)
        if in_sections is not None:
            return in_sections
    if "markedInParts" in timing:  # the song is counted in one time signature now, and the marks are all that is known
        timing = _marked_as_whole(timing, stored_short_bars_request(record))
    if request in ODD_EIGHTHS_REQUESTS:
        return _in_chosen_eighths(timing, raw_transcription, ODD_EIGHTHS_REQUESTS[request])
    odd = None
    if request is None or (not timing.get("tappedBeats") and request in {f"{metre}/4" for metre in ODD_METRES}):
        odd = _in_odd_metre(timing, raw_transcription, as_chosen=request is not None)
    if request is not None:
        return odd if odd is not None and request == f"{odd['oddMetre'][0]}/4" else timing
    if odd is not None:
        return odd
    analysis = {"timing": timing}
    meter, source, confidence = score_meter(analysis, raw_transcription)
    fours = meter in (2, 4)
    if not fours:
        grid, simple, doubtful = _bars_in_six_eight(analysis, raw_transcription, meter, source)
        timing = {**timing, "threeOrSix": True} if doubtful else timing
        if simple:
            return {**timing, "inThreeQuarters": True}
    else:
        grid = score_beat_grid(analysis, raw_transcription, beats_per_measure=meter)
        places = [] if grid is None else [grid.beat_at(note[0]) for note in _grid_notes(raw_transcription)]
        # Swing plays on thirds as well.
        if not places or timing.get("swings") or not in_threes(places, grid.tempo_bpm, drummed=_drummed_in_threes(grid, raw_transcription)):
            return _followed_in_eighths(timing, raw_transcription, meter) or timing
        grid = grid_in_threes(grid)
    if grid is None:
        return timing
    source = "notes" if source.startswith("fallback") else source
    return {**timing, "barsInThrees": grid, "metreInThrees": (grid.meter, source, confidence), "beatsInThrees": fours}


def _drummed_in_threes(grid: BeatGrid, raw_transcription: Mapping[str, Any]) -> bool:
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    return drums_in_threes([grid.beat_at(at) for at in onsets], [grid.beat_at(at) for at, voice in drum_hits if voice == "mid"])


def _heard_at_chosen_tempo(
    job_id: str, settings: Settings, record: Mapping[str, Any], timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]
) -> tuple[dict[str, Any], bool] | None:
    """The timing PopEx finds by itself where the musician gave its tempo, and whether that is all; ``None`` at any other tempo.

    Drums say far more about the beat than a tempo does, so the sound is not followed anew then. At twice or half the
    tempo only the beats are kept, and their bars are looked for again.
    """
    tempo, request = quarter_tempo(record), stored_meter_request(record)
    if tempo is None or stored_tapped_beats_request(record) is not None or len(_grid_drum_hits(raw_transcription)[1]) < MIN_DRUM_HITS:
        return None
    unset = {key: value for key, value in record.items() if key != "score_tempo_request"}
    heard = score_timing(job_id, settings, unset, timing, raw_transcription)
    meter, source, _confidence = score_meter({"timing": heard}, raw_transcription, request)
    compound = score_compound({"timing": heard}, raw_transcription, beats_per_measure=meter, meter_source=source, request=request)
    if compound is not None and request not in COMPOUND_METER_REQUESTS:
        return None  # the musician counts quarter notes
    grid = score_beat_grid({"timing": heard}, raw_transcription, beats_per_measure=meter, compound=compound)
    if grid is None:
        return None
    near = lambda bpm: abs(bpm / tempo - 1) <= _SAME_TEMPO  # noqa: E731
    if near(grid.tempo_bpm):
        # The musician has checked the tempo, so the draft need not say at which one the beat was followed first.
        return {key: value for key, value in heard.items() if key not in _FIRST_TEMPI}, True
    beats, places = grid.real_beats()
    if compound is not None or heard.get("sections"):
        return None
    if near(2 * grid.tempo_bpm):
        beats = _with_halves(beats)
    elif near(grid.tempo_bpm / 2) and meter % 2 == 0:
        beats = [beat for beat, place in zip(beats, places) if place % 2 == 0]
    else:
        return None
    choices = {key: heard[key] for key in ("barLineSeconds", "shortBars") if key in heard}
    return {
        **copy.deepcopy(dict(timing)), "beatsSeconds": [beat for beat in beats if beat >= 0], "downbeatsSeconds": None,
        "tempoBpm": 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:])),
        "tempoSource": TEMPO_SOURCE_MUSICIAN, "dottedBeat": False, **choices,
    }, False


def _marked_as_whole(timing: Mapping[str, Any], shorter: Mapping[str, Any] | None) -> dict[str, Any]:
    """The timing with the bars marked in parts as the shorter bars of a song without parts."""
    timing, line = {key: value for key, value in timing.items() if key != "markedInParts"}, (shorter or {}).get("barLine")
    marked = (shorter or {}).get("bars") or []
    line = next((seconds for seconds in (line, timing.get("barLineSeconds"), *(bar["seconds"] for bar in marked[:1])) if seconds is not None), None)
    return {**timing, **({} if line is None else {"barLineSeconds": line}), **({"shortBars": marked} if marked else {})}


def _in_eighths(
    bars: Sequence[tuple[int, int]], beats: Sequence[float], events: Mapping[str, Any], bar_line: float | None
) -> list[tuple[float, float]] | None:
    """The bars cut again in eighths where a part has five or seven beats, which may be two bars of 5/8 or 7/8 each.

    ``None`` where no bar has five or seven eighths. A bar starts at ``bar_line``, a place among the beats.
    """
    lengths = {length for _beat, length in bars}
    odd = lengths & set(ODD_METRES)
    if not odd:
        return None
    eighths, looks = _with_halves(beats), _drummed_odds(events)
    odds = [0.0] * len(eighths)
    odds[::2], odds[1::2] = looks(beats), looks(eighths[1::2])
    cut = lambda lengths, marked: bars_in_sections(  # noqa: E731
        eighths, _voices(events), _grid_notes(events), odds, marked, lengths=sorted(lengths)
    )
    found = cut({*odd, *(2 * length for length in lengths)}, None)
    if found is None or not any(length in odd for _eighth, length in found):
        return None
    if bar_line is not None:
        found = cut({length for _eighth, length in found}, min(max(round(2 * bar_line), 0), len(eighths) - 1)) or found
    return [(eighth / 2, length / 2 if length % 2 else length // 2) for eighth, length in found]


def _in_sections(timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]) -> dict[str, Any] | None:
    """The timing of a song with drums whose parts have different time signatures, with the bars as ``sections``.

    The longest bar becomes the time signature, and the others are shorter than it. A bar line that the musician marked
    moves them all with it. With a list of all shorter bars they are not looked for. Single bars marked in such a song
    (``markedInParts``) are kept, and the bars around them are counted from them.
    """
    if timing.get("shortBars") is not None or len(_grid_drum_hits(raw_transcription)[1]) < MIN_DRUM_HITS:
        return None
    joined = _joined(timing, raw_transcription)
    whole, events = (timing, raw_transcription) if joined is None else (joined.timing(timing), joined.raw(raw_transcription))
    tapped = bool(timing.get("tappedBeats"))
    groove = None if tapped else _groove(whole, events, BEATS_PER_BAR, None)
    beats = list(timing["beatsSeconds"]) if tapped else smooth_beats(groove[0] if groove is not None else _beats(whole, events)[0])
    if beats is None:
        return None
    odds = _drummed_odds(events)(beats)
    bars = bars_in_sections(beats, _voices(events), _grid_notes(events), odds)
    if bars is None:
        return None
    chance = statistics.fmean(1.0 / (1.0 + math.exp(-odds[beat])) for beat, _length in bars if beat >= 0)
    bar_line = None if timing.get("barLineSeconds") is None else beat_position(beats, whole["barLineSeconds"])
    eighths = _in_eighths(bars, beats, events, bar_line)
    if eighths is not None:
        bars = eighths
    elif bar_line is not None:
        if not (0 <= round(bar_line) < len(beats) and abs(bar_line - round(bar_line)) <= 0.25):
            return None
        bars = bars_in_sections(beats, _voices(events), _grid_notes(events), odds, round(bar_line))
        if bars is None:
            return None
    if bar_line is not None:
        chance = 1.0
    longest = math.ceil(max(length for _beat, length in bars))
    if timing.get("markedInParts"):
        bars = bars_with_marks(bars, [
            (round(2 * beat_position(beats, bar["seconds"])) / 2, bar["beats"]) for bar in whole["markedInParts"]
        ])
    halved = False if tapped else groove[1].pulses_per_beat == 2 if groove is not None else _beats(whole, events)[1]
    return _with_sections({**timing, "oddMetre": (longest, chance), "oddHalved": halved}, beats, bars, events, joined)


def _with_sections(
    timing: Mapping[str, Any], beats: Sequence[float], bars: Sequence[tuple[float, float]], events: Mapping[str, Any], joined: Joined | None
) -> dict[str, Any]:
    """The timing with these beats, and with the bars, given by their places among them, as ``sections``."""
    # Bars of silence before the music are left to the grid, and a last one may begin where the beats end.
    first_sound = _first_sound(events)
    bars = [(beat, length) for beat, length in bars if beat + length > beat_position(beats, first_sound) + 0.25]
    bars.append((bars[-1][0] + bars[-1][1], bars[-1][1]))
    opened = (lambda seconds: seconds) if joined is None else joined.opened
    usual = statistics.median(b - a for a, b in zip(beats, beats[1:]))
    last = len(beats) - 1
    moment = lambda beat: _seconds_at(beats, min(max(beat, 0), last)) + (min(beat, 0) + max(beat - last, 0)) * usual  # noqa: E731
    return {
        **timing, "beatsSeconds": [opened(beat) for beat in beats if beat >= 0], "tempoBpm": 60.0 / usual,
        "sections": [(opened(moment(beat)), length) for beat, length in bars],
    }


def _in_set_parts(
    job_id: str, settings: Settings, record: Mapping[str, Any], timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]
) -> dict[str, Any] | None:
    """The timing with the bars of the parts that the musician set, on the beats that are found without them."""
    shorter = stored_short_bars_request(record)
    if shorter is None or "parts" not in shorter:
        return None
    unset = {key: value for key, value in record.items() if key not in {"score_short_bars_request", "score_bar_line_request"}}
    taps = stored_tapped_beats_request(unset)
    if taps is not None:
        parts = [(part["seconds"], part["beats"]) for part in shorter["parts"]]
        unset["score_tapped_beats_request"] = encode_tapped_beats_request(even_taps(without_double_taps(taps), parts))
    heard = score_timing(job_id, settings, unset, timing, raw_transcription)
    if taps is not None:
        heard["tappedBeats"] = len(taps)
    request = stored_meter_request(unset)
    meter, source, _confidence = score_meter({"timing": heard}, raw_transcription, request)
    compound = score_compound({"timing": heard}, raw_transcription, beats_per_measure=meter, meter_source=source, request=request)
    grid = score_beat_grid({"timing": heard}, raw_transcription, beats_per_measure=meter, compound=compound)
    if grid is None or compound is not None:
        return heard  # its beats are not the quarters that the parts were counted in
    found = {
        **{key: value for key, value in heard.items() if key not in {"oddMetre", "sections", "eighthsPerBar"}},
        "downbeatsSeconds": None, "setParts": shorter["parts"], "markedInParts": shorter["bars"],
        "beatsSeconds": [beat for beat in (heard["beatsSeconds"] if heard.get("sections") else grid.real_beats()[0]) if beat >= 0],
    }
    joined = _joined(found, raw_transcription)
    whole, events = (found, raw_transcription) if joined is None else (joined.timing(found), joined.raw(raw_transcription))
    beats = list(whole["beatsSeconds"])
    places = lambda items: [(round(2 * beat_position(beats, item["seconds"])) / 2, item["beats"]) for item in items]  # noqa: E731
    bars = bars_in_parts(places(whole["setParts"]), len(beats), places(whole["markedInParts"]))
    longest = math.ceil(max(part["beats"] for part in shorter["parts"]))
    return _with_sections({**found, "oddMetre": (longest, 1.0), "barLineSeconds": shorter["parts"][1]["seconds"]}, beats, bars, events, joined)


def _in_odd_metre(timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], *, as_chosen: bool = False) -> dict[str, Any] | None:
    """The timing of a song with drums that clearly repeats every five or seven beats, with its beats and ``oddMetre``.

    Where it repeats after half or a quarter of that as well, a bar has five or seven eighths, or quarters twice as fast.
    """
    if len(_grid_drum_hits(raw_transcription)[1]) < MIN_DRUM_HITS:
        return None
    joined = _joined(timing, raw_transcription)
    if joined is not None:
        whole, raw_transcription = joined.timing(timing), joined.raw(raw_transcription)
    else:
        whole = timing
    notes, hits = _grid_notes(raw_transcription), _grid_drum_hits(raw_transcription)[1]
    chosen = timing.get("tempoSource") == TEMPO_SOURCE_MUSICIAN
    odd = odd_metre(whole.get("beatsSeconds"), _voices(raw_transcription), notes, pulses_are_beats=chosen)
    if odd is None:
        return None
    if timing.get("tappedBeats"):
        return {**timing, "oddMetre": (odd.beats_per_bar, odd.confidence)}  # the taps are the beats, and the first starts a bar
    found = {**timing, "oddMetre": (odd.beats_per_bar, odd.confidence), "oddHalved": odd.followed_per_beat == 2}
    line = whole.get("barLineSeconds")
    beats = odd_bar_beats(whole["beatsSeconds"], odd.beats_per_bar, odd.followed_per_beat, notes, hits, bar_line_seconds=line)
    if beats is not None:
        found["beatsSeconds"] = beats if joined is None else [joined.opened(beat) for beat in beats]
        found["tempoBpm"] = 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:]))
    if chosen or as_chosen:
        return found
    opened = (lambda seconds: seconds) if joined is None else joined.opened
    faster = _in_odd_eighths(found, beats or whole["beatsSeconds"], odd.beats_per_bar, raw_transcription, line, whole.get("shortBars"), opened)
    return found if faster is None else faster


def _in_odd_eighths(
    found: Mapping[str, Any], beats: Sequence[float], count: int, raw_transcription: Mapping[str, Any], line: float | None,
    others: Sequence[Mapping[str, Any]] | None, opened: Callable[[float], float],
) -> dict[str, Any] | None:
    """The timing with bars of 5/8 or 7/8 as ``sections``, or of faster quarters, where a bar of ``count`` beats holds several."""
    beats, notes = smooth_beats(beats), _grid_notes(raw_transcription)
    if beats is None:
        return None
    beats = _counted_back(beats)
    parts = bars_in_one(beats, count, _voices(raw_transcription), notes)
    if parts == 1:
        return None
    pulses = [_seconds_at(beats, place / parts) for place in range((len(beats) - 1) * parts + 1)]
    pulse = statistics.median(b - a for a, b in zip(pulses, pulses[1:]))
    found = {**found, "oddHalved": False}
    if 60.0 / pulse <= _FASTEST_ODD_QUARTERS_BPM:
        return {**found, "beatsSeconds": [opened(beat) for beat in pulses if beat >= 0], "tempoBpm": 60.0 / pulse}
    return _in_bars_of_eighths(found, pulses, count, raw_transcription, line, others, opened)


def _in_chosen_eighths(timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], count: int) -> dict[str, Any]:
    """The timing with the bars of 5/8 or 7/8 that the musician chose, heard in the drums or else counted in halves of the beats.

    The first tap starts a bar.
    """
    heard = None if timing.get("tappedBeats") else _in_odd_metre(timing, raw_transcription)
    if heard is not None and heard.get("eighthsPerBar") == count:
        return heard
    joined = None if timing.get("tappedBeats") else _joined(timing, raw_transcription)
    whole, events = (timing, raw_transcription) if joined is None else (joined.timing(timing), joined.raw(raw_transcription))
    beats, halved = _beats(whole, events)
    beats = beats if timing.get("tappedBeats") else smooth_beats(beats)
    if beats is None:
        return dict(timing)
    pulses = _with_halves(beats)
    line = beats[0] if timing.get("tappedBeats") and whole.get("barLineSeconds") is None else whole.get("barLineSeconds")
    return _in_bars_of_eighths(
        {**timing, "oddHalved": halved}, pulses, count, events, line, whole.get("shortBars"),
        (lambda seconds: seconds) if joined is None else joined.opened,
    )


def _in_bars_of_eighths(
    found: Mapping[str, Any], pulses: Sequence[float], count: int, raw_transcription: Mapping[str, Any], line: float | None,
    others: Sequence[Mapping[str, Any]] | None, opened: Callable[[float], float],
) -> dict[str, Any]:
    """The timing whose ``pulses`` are eighths, with bars of ``count`` of them as ``sections``, but for the ``others`` the musician marked."""
    pulse = statistics.median(b - a for a, b in zip(pulses, pulses[1:]))
    notes, hits = _grid_notes(raw_transcription), _grid_drum_hits(raw_transcription)[1]
    start, chance = odd_bar_start(pulses, count, notes, hits, bar_line_seconds=line)
    marked = [(beat_position(pulses, other["seconds"]), round(other["beats"] * 2)) for other in others or ()]
    counted_from = round(beat_position(pulses, line)) if marked and line is not None else start
    first = beat_position(pulses, _first_sound(raw_transcription))
    bars = bars_around(counted_from, count, first=first + 0.5, end=len(pulses), others=marked)
    # The longest bar is the time signature of the grid, and a bar of an odd number ends in the middle of its last beat.
    longest, chance = (max(count, *(length for _place, length in bars)) + 1) // 2, 0.0 if chance is None else chance
    moment = lambda place: pulses[place] if place >= 0 else pulses[0] + place * pulse  # noqa: E731
    return {
        **found, "beatsSeconds": [opened(beat) for beat in pulses[start % 2 :: 2] if beat >= 0], "tempoBpm": 30.0 / pulse,
        "oddMetre": (longest, chance), "sections": [(opened(moment(place)), length / 2 if length % 2 else length // 2) for place, length in bars], "eighthsPerBar": count,
    }


def _counted_back(beats: list[float]) -> list[float]:
    """The same beats, with those at the start that a tracker stumbled over counted back from where they become even."""
    for first in range(min(_LONGEST_STUMBLE, len(beats) - _EVEN_BEATS) + 1):
        steps = [b - a for a, b in zip(beats[first:], beats[first + 1 : first + _EVEN_BEATS])]
        usual = statistics.median(steps)
        if max(abs(step / usual - 1) for step in steps) <= _EVEN:
            return [beats[first] - usual * back for back in range(first, 0, -1)] + beats[first:]
    return beats


def _followed_in_eighths(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], meter: int
) -> dict[str, Any] | None:
    """The eighths of a song without drums in 6/8 whose dotted quarters were tracked as the beats of 4/4.

    Beats, tempi and shorter bars that the musician gave say that it is counted as it was. A bar line they set moves
    the bars only, so the beats are looked at without it.
    """
    counted = timing.get("tappedBeats") or timing.get("tempoSource") == TEMPO_SOURCE_MUSICIAN or timing.get("shortBars")
    alone = written_as_one_line(raw_transcription.get("warnings") or ())
    if counted or alone or len(_grid_drum_hits(raw_transcription)[1]) >= MIN_DRUM_HITS:
        return None
    notes, found = _grid_notes(raw_transcription), {key: value for key, value in timing.items() if key != "barLineSeconds"}
    grid = score_beat_grid({"timing": found}, raw_transcription, beats_per_measure=meter)
    if grid is None:
        return None
    fast = 3 * grid.tempo_bpm > FASTEST_BPM
    if not more_on_thirds([(grid.beat_at(note[0]), note[3]) for note in notes], grid.tempo_bpm, fast=fast):
        return None
    if fast:
        # By themselves such eighths are not followed: only every other one would be.
        beats = grid.real_beats()[0]
        thirds = [a + part * (b - a) / 3 for a, b in zip(beats, beats[1:]) for part in range(3)]
        eighths = {"beatsSeconds": [at for at in [*thirds, beats[-1]] if at >= 0], "tempoBpm": 3 * grid.tempo_bpm, "downbeatsSeconds": None}
    else:
        eighths = eighths_of_six_eight(notes)
    if eighths is None:
        return None
    found = {**copy.deepcopy(dict(timing)), **eighths, "countedInSix": (SIX_EIGHT,), "dottedBeatsTracked": True}
    bars = _free_bars(found, raw_transcription)
    return found if bars is not None and bars.eighths_in_threes else None


def _bars_in_six_eight(
    analysis: Mapping[str, Any], raw_transcription: Mapping[str, Any], meter: int, source: str
) -> tuple[BeatGrid | None, bool, bool]:
    """The bars of a song counted in three quarters that are really six eighths in two groups, whether they are not, and whether that is doubtful.

    Beats that the musician gave are quarter notes. Where drums already say 6/8, it is left to :func:`score_compound`,
    and so is where the tracker followed the eighths, unless the notes clearly say 3/4.
    """
    timing = analysis["timing"]
    if meter != 3 or timing.get("tempoSource") == TEMPO_SOURCE_MUSICIAN:
        return None, False, False
    pulse = score_compound(analysis, raw_transcription, beats_per_measure=3, meter_source=source)
    if pulse is not None and len(_grid_drum_hits(raw_transcription)[1]) >= MIN_DRUM_HITS:
        return None, False, False
    bars = _free_bars(timing, raw_transcription)
    if bars is not None and bars.eighths_in_threes:
        return None, False, False  # six eighths were found, and in two groups
    # A bar line the musician set may lie between two quarter notes, so the bars are moved to it at the end.
    found = {"timing": {key: value for key, value in timing.items() if key != "barLineSeconds"}}
    grid = score_beat_grid(found, raw_transcription, beats_per_measure=3)
    if grid is None or grid.short:
        return None, False, False
    notes = [(grid.beat_at(start), grid.beat_at(end), midi, weight) for start, end, midi, weight in _grid_notes(raw_transcription)]
    start, in_six, doubtful = eighths_grouped(notes, len(grid.times), grid.tempo_bpm)
    if not in_six or pulse == "eighth":
        return None, in_six is False, doubtful
    first = _first_sound(raw_transcription)
    if start:
        grid = compound_bars_from(grid, grid.seconds_at(start / 2), first, by_musician=False)
    bar_line = timing.get("barLineSeconds")
    return (grid if bar_line is None else compound_bars_from(grid, bar_line, first)), False, doubtful


def _timing_of_the_beats(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    timing: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
) -> dict[str, Any]:
    """The musician's beats or tempo, or the tracked one unless the drums contradict it.

    A bar line the musician set travels along as ``barLineSeconds``, and the
    bars they found shorter as ``shortBars``. Marking a shorter bar says where
    bars start as well, on the side the musician called right. Where the musician
    tapped every beat, those are the beats.
    """
    bar_line, shorter = stored_bar_line_request(record), stored_short_bars_request(record)
    in_parts = shorter is not None and "inParts" in shorter
    if shorter is not None and not in_parts:
        known = shorter["barLine"], bar_line, *(bar["seconds"] for bar in shorter["bars"][:1])
        bar_line = next((seconds for seconds in known if seconds is not None), None)
    if bar_line is not None or shorter is not None:
        choices = {"score_bar_line_request", "score_short_bars_request"}
        unset = {key: value for key, value in record.items() if key not in choices}
        return {
            **_timing_of_the_beats(job_id, settings, unset, timing, raw_transcription),
            **({} if bar_line is None else {"barLineSeconds": bar_line}),
            **({} if shorter is None else {"markedInParts" if in_parts else "shortBars": shorter["bars"]}),
        }
    taps = stored_tapped_beats_request(record)
    if taps is not None:
        request = stored_meter_request(record)
        if request in ODD_EIGHTHS_REQUESTS:
            eighths = tapped_eighths(taps, ODD_EIGHTHS_REQUESTS[request], 60.0 / _FASTEST_ODD_QUARTERS_BPM)
            if eighths is not None:
                # The quarters go to the notes, which are farther apart than eighths.
                quarters = [*eighths[::2], *([2 * eighths[-1] - eighths[-2]] if len(eighths) % 2 == 0 else [])]
                return {**_tapped_timing(quarters, timing, raw_transcription, request), "tappedBeats": len(taps)}
        return _tapped_timing(taps, timing, raw_transcription, request)
    of_the_tune = _timing_of_the_tune(record, timing, raw_transcription)
    if of_the_tune is not None:
        return of_the_tune
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    if len(drum_hits) < MIN_DRUM_HITS:
        notes, tempo = _grid_notes(raw_transcription), quarter_tempo(record)
        dotted = stored_meter_request(record) in COMPOUND_METER_REQUESTS
        # In 6/8 the eighths are followed, since a bar may start on any of them.
        eighths = dotted and (tempo is None or 2.0 * tempo <= FASTEST_BPM)
        walked = None if dotted else _beats_of_the_walk(raw_transcription)
        if walked is not None and (tempo is None or abs(walked["tempoBpm"] / tempo - 1) <= _SAME_TEMPO):
            return {**copy.deepcopy(dict(timing)), **walked, **({} if tempo is None else {"tempoSource": TEMPO_SOURCE_MUSICIAN, "dottedBeat": False})}
        if eighths:
            on_the_notes = eighths_of_six_eight(notes) if tempo is None else beats_of_the_notes(notes, 2.0 * tempo)
        else:
            on_the_notes = beats_of_the_notes(notes, tempo)
            if on_the_notes is not None and tempo is None:
                on_the_notes = beats_that_notes_divide(notes, on_the_notes)
        if on_the_notes is not None:
            source = {} if tempo is None else {"tempoSource": TEMPO_SOURCE_MUSICIAN, "dottedBeat": dotted}
            counted = {"countedInSix": (SIX_EIGHT,)} if eighths else {}
            followed = {**copy.deepcopy(dict(timing)), **on_the_notes, **source, **counted}
            return (None if dotted else _chosen_in_halves(timing, followed, raw_transcription, record)) or followed
    if stored_tempo_request(record) is not None:
        chosen = chosen_timing(job_id, settings, record, timing)
        # A tracker can slip at the right tempo too.
        steady = None if chosen.get("dottedBeat") else steady_beats(chosen.get("beatsSeconds") or (), onsets, drum_hits)
        return chosen if steady is None else {**chosen, "beatsSeconds": steady[0], "tempoBpm": steady[1], "tempoStable": True}
    if stored_meter_request(record) in COMPOUND_METER_REQUESTS:
        return dict(timing)
    return _followed_through_stops(job_id, settings, timing, raw_transcription)


def _beats_of_the_walk(raw_transcription: Mapping[str, Any]) -> dict[str, Any] | None:
    """The timing of jazz without drums, where the bass plays every beat (:mod:`app.walking_beats`)."""
    bass, others = [], []
    for event in raw_transcription.get("pitchedNoteEvents", ()):
        if not {ECHO_WARNING, STRAY_WARNING, SOFT_WARNING} & set(event.get("warnings") or ()):
            (bass if event.get("sourceKind") in _BASS_SOURCE_KINDS else others).append((event["startSeconds"], event["midiNote"]))
    beats = beats_of_a_walk(bass, [start for start, _midi in others])
    if beats is None:
        return None
    tempo = 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:]))
    return {
        "beatsSeconds": beats, "tempoBpm": tempo, "tempoStable": True, "tempoConfidence": None, "beatConfidence": None, "downbeatsSeconds": None,
        "meter": None, "meterConfidence": None, "writtenSpeed": True, "swings": True,
    }


def _chosen_in_halves(
    timing: Mapping[str, Any], beats: Mapping[str, Any], raw_transcription: Mapping[str, Any], record: Mapping[str, Any]
) -> dict[str, Any] | None:
    """The timing at the musician's tempo with its half beats followed, or ``None`` where whole ones are as good.

    Only the bars can say which of two half beats is the beat. The metre, if they did not choose it, is still counted in ``beats``.
    """
    tempo = quarter_tempo(record)
    if tempo is None or tempo > _FASTEST_IN_HALVES_BPM or stored_meter_request(record) in ODD_EIGHTHS_REQUESTS:
        return None
    halves = beats_of_the_notes(_grid_notes(raw_transcription), 2.0 * tempo)
    metre = score_meter({"timing": beats}, raw_transcription, stored_meter_request(record))
    if halves is None:
        return None
    found = {
        **copy.deepcopy(dict(timing)), **halves, "tempoBpm": halves["tempoBpm"] / 2,
        "tempoSource": TEMPO_SOURCE_MUSICIAN, "dottedBeat": False, "halvesFollowed": metre,
    }
    return found if _free_bars(found, raw_transcription, metre[0]) is not None else None


def _followed_through_stops(
    job_id: str, settings: Settings, timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]
) -> dict[str, Any]:
    """The beats followed as if the song never stopped and kept its tempo.

    Its silences are fitted to whole bars first (:mod:`app.stops`), and what follows a change of tempo
    (:mod:`app.tempo_changes`) is stretched to the tempo before.
    """
    changes = ()
    if len(_grid_drum_hits(raw_transcription)[1]) >= MIN_DRUM_HITS:
        changes = tempo_changes([*_voices(raw_transcription), [note[0] for note in _grid_notes(raw_transcription)]])
    joined = _joined(timing, raw_transcription, changes=changes)
    found = None
    for _round in range(_STOP_ROUNDS if joined is not None else 0):
        joined = joined.with_bars(_LONGEST_GROOVE * _usual_beat(found or timing), full=False)
        known, events = joined.timing(timing), joined.raw(raw_transcription)
        known = {**known, **(timing_through_stops(job_id, settings, joined) or {}), "joinedBy": joined.made}
        followed = _followed_beats(job_id, settings, known, events, joined)
        found = joined.opened_timing(_on_the_likeliest_sixteenth(_at_written_speed(followed, events), events))
        # The tempo may be another one now, and with it how long the silences have to be.
        unjoined = {key: value for key, value in found.items() if key != "joinedBy"}
        again = _joined(unjoined, raw_transcription, beats_fit=False, changes=changes)
        if again is None or again.like(joined, _LONGEST_GROOVE * _usual_beat(found)):
            break
        joined = again
    if found is not None:
        whole = joined.with_bars(_LONGEST_GROOVE * _usual_beat(found), full=True)
        return {**found, "joinedBy": whole.made}
    followed = _at_written_speed(_followed_beats(job_id, settings, timing, raw_transcription), raw_transcription)
    return _on_the_likeliest_sixteenth(followed, raw_transcription)


#: The beats move by sixteenths when the bars are likely then, in log odds, and so much likelier than before.
_LIKELY_BARS, _ANOTHER_SIXTEENTH_LEAD = 0.5, 1.5
#: Swing that would put its beats this far beside a kick that plays once in every beat is none.
_KICK_MISSED = 0.15
#: A steady kick may also play on every other beat, or twice in each.
_SAME_KICK, _KICKS_PER_BEAT = 0.03, (0.5, 1, 2)


def _beats_of_a_steady_kick(beats: Sequence[float], kicks: Sequence[float], end: float) -> list[float] | None:
    """The beats of a kick that is as even as a machine, where those found go at another speed."""
    steady = steady_kick(kicks)
    if steady is None:
        return None
    beat, first = steady
    speed = statistics.median(b - a for a, b in zip(beats, beats[1:])) / beat
    slow = 60.0 / (speed * beat) < SLOWEST_SAMBA_BPM  # two kicks in each of such beats are the real beats
    if any(abs(speed / number - 1) <= _SAME_KICK for number in _KICKS_PER_BEAT if not (slow and number == 2)):
        return None
    first -= beat * int(first / beat)
    return [first + beat * number for number in range(int((end - first) / beat) + 1)]


def _at_written_speed(timing: dict[str, Any], raw_transcription: Mapping[str, Any]) -> dict[str, Any]:
    """The same timing with the beats of swing, and a word about beats that are surely not eighths."""
    onsets, drum_hits, end = _grid_drum_hits(raw_transcription)
    settled = settled_beats(timing.get("beatsSeconds"), onsets)
    if settled is None:
        return timing
    _beats_heard, grid = settled
    bpm = 60.0 / statistics.median(b - a for a, b in zip(grid, grid[1:]))
    kicked_beats = _beats_of_a_steady_kick(grid, [at for at, voice in drum_hits if voice == "low"], max(end, grid[-1]))
    if kicked_beats is not None:
        return _at_written_speed({
            **copy.deepcopy(timing), "beatsSeconds": kicked_beats, "tempoBpm": 60.0 / (kicked_beats[1] - kicked_beats[0]),
            "downbeatsSeconds": None, "meter": None, "meterConfidence": None, "steadyKickBpm": round(bpm, 1),
        }, raw_transcription)
    counted = lambda times: [at for at in (beat_position(grid, time) for time in times) if 0 <= at <= len(grid) - 1]  # noqa: E731
    strokes = counted(onsets)
    snares, kicks = (counted(at for at, voice in drum_hits if voice == kind) for kind in ("mid", "low"))
    swung = swung_beats(strokes, counted(_bass_onsets(raw_transcription)), len(grid) - 1, bpm)
    if swung is not None and swung.moved:
        alone = lone_kick(kicks, len(grid) - 1) if swung.for_each == 1 else None
        if kick_on_every_beat(kicks, len(grid) - 1) or alone is not None and abs((swung.places[0] - alone + 0.5) % 1 - 0.5) > _KICK_MISSED:
            swung = None  # dance music has its beats on the kick, whatever the hi-hats play
    if swung is None:
        backbeat, kicked = ([at for at, voice in drum_hits if voice == kind] for kind in ("mid", "low"))
        shuffled = slow_shuffle_beats(onsets, backbeat, kicked, _bass_onsets(raw_transcription), max(end, grid[-1]))
        if shuffled is not None:
            beats, swings = shuffled
            tempo = 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:]))
            first = timing.get("unplayedBpm") or bpm
            same = abs(tempo / first - 1) < _SAME_TEMPO
            return {
                **copy.deepcopy({key: value for key, value in timing.items() if key != "unplayedBpm"}),
                "beatsSeconds": list(beats), "tempoBpm": tempo, "downbeatsSeconds": None, "writtenSpeed": True,
                **({"swings": True} if swings else {}), **({} if same else {"backbeatBpm": round(first, 1)}),
            }
    if swung is None and snare_on_every_beat(snares, len(grid), bpm, kicks):
        return {
            **copy.deepcopy(timing), "beatsSeconds": [at for at in _with_halves(grid) if at >= 0], "tempoBpm": 2 * bpm, "downbeatsSeconds": None,
            "writtenSpeed": True, "halfSpeedBpm": round(bpm, 1),
        }
    kicked = beat_of_the_kick(kicks, len(grid) - 1) if swung is None else None
    beside = kick_beside(kicks, len(grid) - 1, snares) if swung is None and kicked is None else None
    by_the_drums = timing.get("unplayedBpm") or timing.get("slippingBeat")
    if beside is not None and not (by_the_drums and snare_outweighs(snares, kicks, beside, steady=bool(timing.get("slippingBeat")))):
        kicked = beside, 1
    if kicked is not None:
        (aside, every), slow = kicked, bpm < SLOWEST_SAMBA_BPM and beside is None
        if slow and every == 1:
            grid, aside, bpm = _with_halves(grid), 2 * aside, 2 * bpm
        if aside % 1 or slow and every == 1:
            moved = [_seconds_at(grid, beat + aside % 1) for beat in range(-1 if aside % 1 else 0, len(grid) - (1 if aside % 1 else 0))]
            return {
                **copy.deepcopy(timing), "beatsSeconds": [at for at in moved if at >= 0], "tempoBpm": bpm, "downbeatsSeconds": None,
                "writtenSpeed": True, "kickBesideBeats": True,
                # How loud the beats seemed was heard between the real ones, so it says nothing about the bar.
                **({"meter": None, "meterConfidence": None} if timing.get("meter") == 3 else {}),
            }
    if swung is None:
        played = [snares, kicks, counted(_bass_onsets(raw_transcription)), counted(note[0] for note in _grid_notes(raw_transcription))]
        groove = beats_in_the_groove(played, 0, len(grid) - 1)
        if groove is None:
            groove = beats_of_the_triplets(strokes, [*((at, "low") for at in kicks), *((at, "mid") for at in snares)], len(grid))
        mended = [at for at in (_seconds_at(grid, place) for place in groove or ()) if at >= 0]
        settled = settled_beats(mended, onsets) if mended else None
        if settled is not None:
            timing = {**copy.deepcopy(timing), "beatsSeconds": mended, "downbeatsSeconds": None, "slidOneSixteenth": True}
            strokes = [at for at in (beat_position(settled[1], time) for time in onsets) if 0 <= at <= len(settled[1]) - 1]
        return {**timing, "writtenSpeed": True} if running_sixteenths(strokes, bpm) else timing
    if swung.for_each == 1 and not swung.moved:
        return {**timing, "writtenSpeed": True, "swings": True}
    return {
        **copy.deepcopy(timing), "beatsSeconds": [at for at in (_seconds_at(grid, place) for place in swung.places) if at >= 0],
        "tempoBpm": swung.for_each * bpm, "downbeatsSeconds": None, "writtenSpeed": True, "swings": True,
        **({"swungBpm": round(bpm, 1)} if swung.for_each != 1 else {"shortStrokes": True}),
    }


def _seconds_at(grid: Sequence[float], place: float) -> float:
    beat = min(int(place), len(grid) - 2)
    return grid[beat] + (place - beat) * (grid[beat + 1] - grid[beat])


def _usual_beat(timing: Mapping[str, Any]) -> float:
    return statistics.median(b - a for a, b in zip(timing["beatsSeconds"], timing["beatsSeconds"][1:]))


def _followed_beats(
    job_id: str, settings: Settings, timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], joined: Joined | None = None
) -> dict[str, Any]:
    """The tracked beats, mended where the drums or their own unevenness contradict them."""
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    steady = steady_beats(timing.get("beatsSeconds") or (), onsets, drum_hits)
    if steady is not None:
        return {
            **copy.deepcopy(dict(timing)), "beatsSeconds": steady[0], "tempoBpm": steady[1], "tempoStable": True,
            "downbeatsSeconds": None, "slippingBeat": True,
        }
    starts = sorted({*onsets, *(note[0] for note in _grid_notes(raw_transcription))})
    played = beats_of_the_hits(timing.get("beatsSeconds") or (), onsets, drum_hits, [note[0] for note in _grid_notes(raw_transcription)])
    if played is not None:
        return {
            **copy.deepcopy(dict(timing)), "beatsSeconds": played[0], "tempoBpm": played[1], "downbeatsSeconds": None,
            "unplayedBpm": round(60.0 / statistics.median(b - a for a, b in zip(timing["beatsSeconds"], timing["beatsSeconds"][1:])), 1),
        }
    in_line = _beats_put_in_line(timing.get("beatsSeconds"), raw_transcription)
    if in_line is not None:
        timing = {**copy.deepcopy(dict(timing)), "beatsSeconds": in_line, "downbeatsSeconds": None, "slidBeat": True}
    supported = timing_the_drums_support(job_id, settings, timing, drum_hits=drum_hits, starts=starts, joined=joined)
    # The snare also says which attacks are beats, so it goes before evenness.
    return supported if supported.get("misheardBpm") else timing_that_runs_evenly(job_id, settings, timing, joined)


def _on_the_likeliest_sixteenth(timing: dict[str, Any], raw_transcription: Mapping[str, Any]) -> dict[str, Any]:
    """This timing, or its beats a quarter, a half or three quarters of a beat later where only those make likely bars.

    In funk with many ghost notes the kicks and the snares lie as often on another sixteenth as on the beat. In dense metal no
    bars may be likely at all; then the backbeat of its snare says where the beats are.
    """
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    beats = timing.get("beatsSeconds") or ()
    if len(drum_hits) < MIN_DRUM_HITS or timing.get("swings") or settled_beats(beats, onsets) is None:
        return timing
    grid, marked = settled_beats(beats, onsets)[1], timing.get("barLineSeconds")
    if marked is not None and abs((beat_position(grid, marked) + 0.5) % 1 - 0.5) < 0.125:
        return timing  # the musician set a bar line on one of these beats
    later = lambda part: [a + part * (b - a) for a, b in zip(beats, beats[1:])] if part else list(beats)  # noqa: E731
    offered, odds = (0.0, 0.25, 0.5, 0.75), []
    for part in offered:
        settled = settled_beats(later(part), onsets)
        found = None if settled is None else odds_of_beats(_heard(settled[1], raw_transcription))
        odds.append(-math.inf if found is None else found)
    best = max(range(len(odds)), key=odds.__getitem__)
    played = _heard(grid, raw_transcription)
    # Beats between these are found with the bars, unless the kick says that these are the beats.
    as_written = odds[0] if _on_the_kick(timing, played) else max(odds[0], odds[2])
    if odds[best] >= _LIKELY_BARS:
        moved = offered[best] if odds[best] - as_written >= _ANOTHER_SIXTEENTH_LEAD else None
    else:
        moved = 0.5 if backbeat_between(played.snares, played.kicks, played.pulses) else None
    if moved is None:
        return timing
    kept = {key: value for key, value in timing.items() if key != "kickBesideBeats"}
    return {**copy.deepcopy(kept), "beatsSeconds": later(moved), "downbeatsSeconds": None, "writtenSpeed": True, "besideTheBeat": True}


def _timing_of_the_tune(
    record: Mapping[str, Any], timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]
) -> dict[str, Any] | None:
    """The timing of a tune alone, from its own notes; ``None`` for any other recording.

    In 6/8 and 12/8 the sound still says it, since the notes would be counted in quarters.
    """
    if not written_as_one_line(raw_transcription.get("warnings") or ()) or stored_meter_request(record) in COMPOUND_METER_REQUESTS:
        return None
    if len(_grid_drum_hits(raw_transcription)[1]) >= MIN_DRUM_HITS:
        return None
    chosen, heard = quarter_tempo(record), timing.get("tempoBpm")
    beats = tune_beats(
        (note[0] for note in _grid_notes(raw_transcription)),
        heard_bpm=float(heard) if isinstance(heard, (int, float)) and not isinstance(heard, bool) and heard > 0 else None,
        chosen_bpm=chosen,
    )
    if beats is None:
        return None
    return {
        **timing,
        "beatsSeconds": beats,
        "tempoBpm": 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:])),
        "tempoSource": TEMPO_SOURCE_MUSICIAN if chosen is not None else TEMPO_SOURCE_NOTES,
        "downbeatsSeconds": [],
        "meterConfidence": None,
    }


def _tapped_timing(
    taps: Sequence[float], timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], request: str | None
) -> dict[str, Any]:
    """The timing of a recording whose every beat the musician tapped, the first on beat 1.

    In 6/8 and 12/8, as the time signature they chose, they tapped dotted quarters.
    """
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    attacks = [(start, weight) for start, _end, _midi, weight in _grid_notes(raw_transcription)]
    struck = {seconds for seconds, _voice in drum_hits}
    attacks += [(seconds, 1.0 if seconds in struck else _CYMBAL_WEIGHT) for seconds in onsets]
    placed = place_taps(taps, attacks, whole_bars=request not in ODD_EIGHTHS_REQUESTS)
    beats = quarters_from_dotted(placed) if request in COMPOUND_METER_REQUESTS else placed
    return {
        **timing,
        "beatsSeconds": beats,
        "tempoBpm": 60.0 / statistics.median(b - a for a, b in zip(beats, beats[1:])),
        "tempoSource": TEMPO_SOURCE_MUSICIAN,
        "tappedBeats": len(taps),
        "missedTaps": with_missed_taps(without_double_taps(taps), attacks)[1],
        "barLineSeconds": beats[0],
    }


def _free_bars(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int | None = None, half_bars: bool = False
) -> BarPath | None:
    """The bars the notes suggest, which may slip with the player; only for music without drums.

    ``beats_per_measure`` is the metre once it is decided, and ``half_bars`` also looks for bars of two beats in 4/4.
    """
    _onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    if len(drum_hits) >= MIN_DRUM_HITS:
        return None
    return _bars_of_the_notes(timing, raw_transcription, beats_per_measure, half_bars)


def _bars_of_the_notes(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int | None = None, half_bars: bool = False
) -> BarPath | None:
    pulses = timing.get("beatsSeconds") if timing.get("tappedBeats") else smooth_beats(timing.get("beatsSeconds"))
    if pulses is None:
        return None
    notes = [
        (beat_position(pulses, start), beat_position(pulses, end), midi, weight)
        for start, end, midi, weight in _grid_notes(raw_transcription)
    ]
    return find_bars(
        notes,
        pulses,
        beats=beats_per_measure,
        pulses_are_beats=timing.get("tempoSource") == TEMPO_SOURCE_MUSICIAN or bool(timing.get("swings")),
        pulses_are_halves=bool(timing.get("halvesFollowed")),
        bar_line_seconds=timing.get("barLineSeconds"),
        counted=timing.get("countedInSix"),
        half_bars=half_bars,
    )


def _bars_without_drums(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int, compound: str | None
) -> BarPath | None:
    """The bars a score without drums, or in a swinging 3/4, is written in, once its metre is decided."""
    if timing.get("tappedBeats") or timing.get("sections"):
        return None  # the musician counted the bars from their first tap, or every bar is known already
    if compound is None and beats_per_measure == 3 and timing.get("swings") and timing.get("shortBars") is None:
        # Cymbals and brushes sound alike on every beat of a jazz waltz. The harmony and the bass know where it starts.
        return _bars_of_the_notes(timing, raw_transcription, beats_per_measure)
    if compound is None:
        # The musician's own list says which bars are shorter. Still looking for half bars keeps the beats around one of
        # them from being taken for lost ones. An empty list says that every bar is whole.
        listed = timing.get("shortBars")
        return _free_bars(timing, raw_transcription, beats_per_measure, half_bars=listed is None or bool(listed))
    bars = _free_bars(timing, raw_transcription)
    return bars if bars is not None and bars.eighths_in_threes and compound == "eighth" else None


def _beats(timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]) -> tuple[Any, bool]:
    """The tracked beats, and whether every other one was dropped as an eighth."""
    if timing.get("tappedBeats") or timing.get("oddMetre"):
        return timing.get("beatsSeconds"), bool(timing.get("oddHalved"))
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    if timing.get("tempoSource") in (TEMPO_SOURCE_MUSICIAN, TEMPO_SOURCE_DRUMS):
        # The musician or the drums said how fast the beat is; only its place is checked. In
        # 6/8 the snare falls between two quarter notes by itself.
        if timing.get("dottedBeat"):
            return timing.get("beatsSeconds"), False
        return beats_on_the_snare(timing.get("beatsSeconds"), drum_hits=drum_hits) or timing.get("beatsSeconds"), False
    if timing.get("writtenSpeed"):
        return timing.get("beatsSeconds"), False
    halved = halved_beats(
        timing.get("beatsSeconds"), drum_hits=drum_hits, onsets=onsets, notes=_grid_notes(raw_transcription)
    )
    return (timing.get("beatsSeconds"), False) if halved is None else (halved, True)


def _on_the_kick(timing: Mapping[str, Any], played: Heard) -> bool:
    """Whether the kick makes these beats as good as sure, whatever the snare plays."""
    kicked = beat_of_the_kick(played.kicks, played.pulses)
    return bool(timing.get("kickBesideBeats")) or kicked is not None and not kicked[0] % 1


def _groove(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int, compound: str | None
) -> tuple[list[float], GrooveBars] | None:
    """The beats of a song in 4/4 with drums, and which of them starts a bar."""
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    counted = timing.get("tappedBeats") or timing.get("sections")
    if beats_per_measure != BEATS_PER_BAR or compound is not None or counted or len(drum_hits) < MIN_DRUM_HITS:
        return None
    chosen = timing.get("tempoSource") in (TEMPO_SOURCE_MUSICIAN, TEMPO_SOURCE_DRUMS)
    settled = settled_beats(_beats(timing, raw_transcription)[0] if chosen else timing.get("beatsSeconds"), onsets)
    if settled is None:
        return None
    beats, grid = settled
    heard = lambda pulses: _heard(pulses, raw_transcription)  # noqa: E731
    written = chosen or bool(timing.get("writtenSpeed"))
    played = heard(grid)
    on_the_kick = _on_the_kick(timing, played)
    found = find_groove_bars(played, pulses_are_beats=written, halves=None if on_the_kick else heard(_with_halves(grid)))
    if found is None:
        return None
    if found.between:
        bar_line = timing.get("barLineSeconds")
        if bar_line is None or abs((beat_position(grid, bar_line) + 0.5) % 1 - 0.5) > 0.25:
            return _with_halves(beats)[1::2], found
        # The musician set a bar line on a tracked beat, so the tracked beats are the beats.
        found = find_groove_bars(heard(grid), pulses_are_beats=True)
    step = found.pulses_per_beat
    return beats[found.first_pulse % step :: step], replace(found, first_pulse=found.first_pulse // step)


def _heard(pulses: Sequence[float], raw_transcription: Mapping[str, Any]) -> Heard:
    """What is heard of a song with drums, counted in these pulses."""
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    named = {seconds for seconds, _voice in drum_hits}
    place = lambda seconds: beat_position(pulses, seconds)  # noqa: E731
    # Hits outside these pulses belong to another stretch of the song.
    inside = lambda times: [at for at in map(place, times) if -0.5 < at < len(pulses) - 0.5]  # noqa: E731
    return Heard(
        pulses=len(pulses),
        pulse_seconds=statistics.median(b - a for a, b in zip(pulses, pulses[1:])),
        notes=[(place(start), place(end), midi, weight) for start, end, midi, weight in _grid_notes(raw_transcription)],
        bass=inside(_bass_onsets(raw_transcription)),
        kicks=inside(seconds for seconds, voice in drum_hits if voice == "low"),
        snares=inside(seconds for seconds, voice in drum_hits if voice == "mid"),
        others=inside(seconds for seconds in onsets if seconds not in named),
    )


def _beats_put_in_line(tracked: Any, raw_transcription: Mapping[str, Any]) -> list[float] | None:
    """The tracked beats without a slip to the side, or ``None`` where they never slip or the music likes them as they are."""
    onsets = _grid_drum_hits(raw_transcription)[0]
    settled = settled_beats(tracked, onsets)
    offered = [] if settled is None else [settled, *(settled_beats(line, onsets) for line in beats_in_line(settled[0]))]
    if len(offered) < 2 or None in offered:
        return None
    # Each even stretch is judged by itself: heard as a whole, a song hides a slip near one of its ends.
    leads = [0.0] * len(offered)
    for first, last in even_stretches(settled[0]):
        grids = [[time for time in grid if first - _EDGE_SECONDS <= time <= last + _EDGE_SECONDS] for _beats, grid in offered]
        moved = [index for index, grid in enumerate(grids) if lie_apart(grid, grids[0])]
        lead = lead_between(_heard(_with_halves(grids[0]), raw_transcription)) if moved else None
        for index in moved if lead is not None else ():
            leads[index] += lead
    best, *others = sorted(range(1, len(offered)), key=lambda index: -leads[index])
    surely = leads[best] > _IN_LINE_LEAD
    if others and tracker_wandered(settled[0]) and leads[best] > -_IN_LINE_LEAD:
        # A bar of 7/8 is followed at once. A tracker that wandered first has lost the beat, and the likelier side is enough.
        surely = surely or leads[best] - leads[others[0]] > _IN_LINE_LEAD
    return offered[best][0] if surely else None


def _with_halves(beats: Sequence[float]) -> list[float]:
    """The beats and the moments halfway between them."""
    return [time for a, b in zip(beats, beats[1:]) for time in (a, (a + b) / 2)] + [beats[-1]]


def _drummed_odds(raw_transcription: Mapping[str, Any]) -> Callable[[Sequence[float]], Any]:
    """How much each beat of a grid looks like the start of a bar, by the notes, the bass and the drums."""
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    named = {seconds for seconds, _voice in drum_hits}

    def odds(grid: Sequence[float]) -> Any:
        place = lambda seconds: beat_position(grid, seconds)  # noqa: E731
        return drummed_bar_odds(
            [(place(start), place(end), midi, weight) for start, end, midi, weight in _grid_notes(raw_transcription)],
            len(grid),
            statistics.median(b - a for a, b in zip(grid, grid[1:])),
            kicks=[place(seconds) for seconds, voice in drum_hits if voice == "low"],
            snares=[place(seconds) for seconds, voice in drum_hits if voice == "mid"],
            others=[place(seconds) for seconds in onsets if seconds not in named],
            bass=[place(seconds) for seconds in _bass_onsets(raw_transcription)],
        )

    return odds


def chord_grid_version(
    request: str | None,
    tempo: int | None = None,
    bar_line: float | None = None,
    shorter: Mapping[str, Any] | None = None,
    taps: Sequence[float] | None = None,
    *,
    tracked: bool = True,
) -> str | None:
    """The grid version saved with heard chords; the musician's choices for bars and beats are part of it.

    ``tracked`` is false when the chords used one constant tempo (no beat grid);
    then only a choice is recorded, as ``constant+m68`` and the like.
    """
    suffix = "" if request is None else f"+m{request.replace('/', '')}"
    if tempo is not None:
        suffix += f"+t{tempo}"
    if bar_line is not None:
        suffix += f"+b{bar_line:.3f}"
    if shorter:
        suffix += "+s" + hashlib.sha256(str(encode_short_bars_request(shorter)).encode()).hexdigest()[:12]
    if taps:
        suffix += "+p" + tapped_beats_identity(taps)["digest"]
    if tracked:
        return BEAT_GRID_VERSION + suffix
    return f"constant{suffix}" if suffix else None


def chord_grid_is_current(
    saved: str | None,
    request: str | None,
    tempo: int | None = None,
    bar_line: float | None = None,
    shorter: Mapping[str, Any] | None = None,
    taps: Sequence[float] | None = None,
) -> bool:
    """Whether chords heard with grid version ``saved`` fit the current grid and choices."""
    return saved in (
        chord_grid_version(request, tempo, bar_line, shorter, taps),
        chord_grid_version(request, tempo, bar_line, shorter, taps, tracked=False),
    )


#: How sure the notes must be of the beats per bar where the drums leave it open.
#: From 0.7 on they told three from four in all 71 drafts of songs with drums that were measured.
_MIN_NOTE_METER_CHANCE = 0.7
#: Below this, loudness alone called songs in four waltzes, and no waltz.
_MIN_THREE_CONFIDENCE = 0.25


def _voices(raw_transcription: Mapping[str, Any]) -> list[list[float]]:
    """When the kick, the snare, the other drums and the bass are played, each by itself."""
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    named = {seconds for seconds, _voice in drum_hits}
    voices = [[seconds for seconds, voice in drum_hits if voice == kind] for kind in ("low", "mid")]
    return [*voices, [seconds for seconds in onsets if seconds not in named], _bass_onsets(raw_transcription)]


def _joined(
    timing: Any, raw_transcription: Mapping[str, Any], *, beats_fit: bool = True, changes: Sequence[tuple[float, float]] = ()
) -> Joined | None:
    """The song at one tempo and without the odd part of a bar in its silences, unless the musician gave every beat.

    Without drums the bars follow the notes one by one (:mod:`app.bar_path`), so a stop does not bend them.
    """
    if not isinstance(timing, Mapping) or timing.get("tappedBeats") or "silencesJoined" in timing:
        return None
    if "joinedBy" in timing:
        return Joined(*timing["joinedBy"])
    even = Joined(changes=changes) if changes else None
    if even is not None:
        timing, raw_transcription = even.timing(timing), even.raw(raw_transcription)
    onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    notes = _grid_notes(raw_transcription)
    silent = silences(onsets, notes) if len(drum_hits) >= MIN_DRUM_HITS else []
    if not silent:
        return even
    voices = [*_voices(raw_transcription), [note[0] for note in notes]]
    joined = joined_at_stops(timing.get("beatsSeconds"), silent, voices, beats_fit=beats_fit)
    return even if joined is None else Joined(joined.spans, changes)


def score_meter(
    analysis: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
    request: str | None = None,
) -> tuple[int, str, float | None]:
    """Beats per bar, where they came from, and a confidence.

    Over a walking bass the chords decide where they clearly fit bars of three or four (:mod:`app.walking_bars`). Otherwise
    the drums and the bass line decide when they clearly repeat every three or
    four beats (``drums-and-bass``), or when the whole song clearly repeats every five or seven (:mod:`app.odd_metres`). Without drums, or when they do not repeat
    that way, as with a kick on every beat, the harmony, the lowest
    notes and the long notes decide (``notes``). Otherwise the analysis meter is
    used, and without a clear one the score falls back to 4/4. The harmony stage uses the same
    decision so chords and bars agree.
    """
    timing = analysis.get("timing") if isinstance(analysis.get("timing"), Mapping) else {}
    if timing.get("setParts"):
        return timing["oddMetre"][0], "musician", None
    if request is not None:
        # The musician's choice: 6/8 is written from bars of three quarter
        # beats, 12/8 from bars of six.
        beats = {"2/4": 2, "4/4": 4, "5/4": 5, "7/4": 7, "5/8": 3, "7/8": 4, "12/8": 6}.get(request, 3)
        if timing.get("eighthsPerBar") == ODD_EIGHTHS_REQUESTS.get(request, 0):
            beats = timing["oddMetre"][0]  # the musician may have marked a longer bar
        return beats, "musician", None
    if timing.get("metreInThrees") or timing.get("halvesFollowed"):
        return timing.get("metreInThrees") or timing["halvesFollowed"]
    if timing.get("oddMetre"):
        return timing["oddMetre"][0], "drums-and-bass", timing["oddMetre"][1]
    joined = _joined(timing, raw_transcription)
    if joined is not None:
        timing, raw_transcription = joined.timing(timing), joined.raw(raw_transcription)
    _onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    bars = _free_bars(timing, raw_transcription)
    told = _meter_by_chords(timing, raw_transcription) if timing.get("swings") or bars is None and drum_hits else None
    if told is not None:
        return told[0], "notes", told[1]
    if bars is not None:
        return bars.beats_per_bar, "notes", bars.chance
    bass_onsets = [
        float(event["startSeconds"])
        for event in raw_transcription.get("pitchedNoteEvents", ())
        if isinstance(event, Mapping)
        and event.get("sourceKind") in _BASS_SOURCE_KINDS
        and isinstance(event.get("startSeconds"), (int, float))
        and not isinstance(event.get("startSeconds"), bool)
    ]
    inferred = infer_meter(_beats(timing, raw_transcription)[0], drum_hits=drum_hits, bass_onsets=bass_onsets)
    if inferred is not None:
        return inferred[0], "drums-and-bass", inferred[1]
    if drum_hits:
        bars = _bars_of_the_notes(timing, raw_transcription)
        # A drummer who swings leaves the bars to the others, so what these suggest is the best there is.
        if bars is not None and (bars.chance >= _MIN_NOTE_METER_CHANCE or timing.get("swings")):
            # Bars of two beats are found in 4/4 as well; with drums, 4/4 is how they are counted.
            return 3 if bars.beats_per_bar == 3 else 4, "notes", bars.chance
    meter, confidence = timing.get("meter"), _optional_confidence(timing.get("meterConfidence"))
    if meter == 3 and drum_hits and confidence is not None and confidence < _MIN_THREE_CONFIDENCE:
        meter = None  # how loud the beats are says next to nothing here
    if type(meter) is int and 1 <= meter <= 12:
        return meter, "analysis", confidence
    return _METER_FALLBACK, "fallback-4/4", None


def _meter_by_chords(timing: Mapping[str, Any], raw_transcription: Mapping[str, Any]) -> tuple[int, float] | None:
    """Three or four beats in a bar by the chords over a walking bass, where they clearly tell."""
    from app.audio_chords_pipeline import heard_notes

    onsets, _drum_hits, _end = _grid_drum_hits(raw_transcription)
    settled = settled_beats(_beats(timing, raw_transcription)[0], onsets)
    return None if settled is None else three_or_four(heard_notes(raw_transcription), settled[1])


def _bass_notes(raw_transcription: Mapping[str, Any]) -> list[tuple[float, int]]:
    return [
        (float(event["startSeconds"]), int(event["midiNote"]))
        for event in raw_transcription.get("pitchedNoteEvents", ())
        if isinstance(event, Mapping)
        and event.get("sourceKind") in _BASS_SOURCE_KINDS
        and isinstance(event.get("startSeconds"), (int, float))
        and not isinstance(event.get("startSeconds"), bool)
        and isinstance(event.get("midiNote"), int)
        and not isinstance(event.get("midiNote"), bool)
    ]


def _bass_onsets(raw_transcription: Mapping[str, Any]) -> list[float]:
    return [seconds for seconds, _midi in _bass_notes(raw_transcription)]


def score_compound(
    analysis: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
    *,
    beats_per_measure: int,
    meter_source: str,
    request: str | None = None,
) -> str | None:
    """Which pulse was tracked when bars of three beats are really 6/8, or ``None``.

    Only a meter of three that the drums and bass or the notes decided is checked; see
    :func:`app.beat_grid.infer_compound`. A musician's 12/8 has the same pulse
    question, since a 12/8 bar is two bars of 6/8.
    """
    if request is not None and request not in ("6/8", "12/8"):
        return None
    if request is None and isinstance(analysis.get("timing"), Mapping) and analysis["timing"].get("barsInThrees"):
        return "quarter"
    if request is None and isinstance(analysis.get("timing"), Mapping) and analysis["timing"].get("inThreeQuarters"):
        return None
    if request is None and (beats_per_measure != 3 or meter_source not in ("drums-and-bass", "notes")):
        return None
    timing = analysis.get("timing") if isinstance(analysis.get("timing"), Mapping) else {}
    joined = _joined(timing, raw_transcription)
    if joined is not None:
        timing, raw_transcription = joined.timing(timing), joined.raw(raw_transcription)
    chosen_tempo = timing.get("tempoSource") == TEMPO_SOURCE_MUSICIAN
    if timing.get("tappedBeats") and request is not None:
        return "quarter"  # the dotted quarters they tapped are quarter notes by now
    if timing.get("countedInSix"):
        bars = _free_bars(timing, raw_transcription)
        if bars is not None:
            return "eighth"
    if chosen_tempo and request is None:
        return None  # the musician counted these beats, so they are not dotted quarters
    if request is None and meter_source == "notes":
        bars = _free_bars(timing, raw_transcription)
        if bars is not None and bars.eighths_in_threes:
            return "eighth"
    _onsets, drum_hits, _end = _grid_drum_hits(raw_transcription)
    beats, _halved = _beats(timing, raw_transcription)
    pulse = infer_compound(
        beats,
        drum_hits=drum_hits,
        bass_onsets=_bass_onsets(raw_transcription),
        bass_notes=_bass_notes(raw_transcription),
    )
    if chosen_tempo and pulse in (None, "eighth"):
        return "quarter"  # the tempo already says how long a quarter note is
    if pulse is not None or request is None:
        return pulse
    # The musician chose 6/8 but the evidence names no pulse: a fast tracked
    # beat is taken as the eighth note, a slower one as the quarter note.
    intervals = [
        b - a
        for a, b in zip(beats or (), (beats or ())[1:])
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b > a
    ]
    if not intervals:
        return "quarter"
    tempo = 60.0 / sorted(intervals)[len(intervals) // 2]
    return "eighth" if tempo >= COMPOUND_EIGHTH_PULSE_BPM else "quarter"


def score_beat_grid(
    analysis: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
    *,
    beats_per_measure: int,
    compound: str | None = None,
    chord_changes: Sequence[float] | None = None,
) -> BeatGrid | None:
    """Build the bar grid a score uses from saved analysis and transcription.

    Returns ``None`` when the analysis tracked too few usable beats; the score
    then falls back to one constant tempo and says so. See
    :func:`score_beat_grid_and_pairing` for 12/8.
    """
    return score_beat_grid_and_pairing(
        analysis,
        raw_transcription,
        beats_per_measure=beats_per_measure,
        compound=compound,
        chord_changes=chord_changes,
    )[0]


def score_beat_grid_and_pairing(
    analysis: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
    *,
    beats_per_measure: int,
    compound: str | None = None,
    chord_changes: Sequence[float] | None = None,
) -> tuple[BeatGrid | None, str | None]:
    """The bar grid and, for 12/8, how its bars were paired (``chords`` or ``none``).

    A 12/8 grid (compound bars of six quarter beats) is built as 6/8 and its
    bars paired, using ``chord_changes`` (seconds) to find which 6/8 bar
    starts a 12/8 bar; see :func:`app.beat_grid.pair_compound_bars`.
    """
    timing = analysis.get("timing")
    if compound is not None and isinstance(timing, Mapping) and timing.get("barsInThrees"):
        return timing["barsInThrees"], "beats" if beats_per_measure == 6 else None
    joined = _joined(timing, raw_transcription)
    if joined is not None:
        grid, pairing = score_beat_grid_and_pairing(
            {**analysis, "timing": {**joined.timing(timing), "silencesJoined": [end for _start, end in joined.silences]}},
            joined.raw(raw_transcription),
            beats_per_measure=beats_per_measure, compound=compound,
            chord_changes=None if chord_changes is None else [joined.closed(seconds) for seconds in chord_changes],
        )
        return (None if grid is None else joined.opened_grid(grid)), pairing
    paired = compound is not None and beats_per_measure == 6
    grid = _score_beat_grid(
        analysis, raw_transcription, beats_per_measure=3 if paired else beats_per_measure, compound=compound
    )
    if grid is None or compound is None:
        return grid, None
    bar_line = timing.get("barLineSeconds")
    if bar_line is not None and not timing.get("tappedBeats"):
        grid = compound_bars_from(grid, bar_line, None if paired else _first_sound(raw_transcription))
    return pair_compound_bars(grid, chord_changes, bar_line_seconds=bar_line) if paired else (grid, None)


def _score_beat_grid(
    analysis: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
    *,
    beats_per_measure: int,
    compound: str | None = None,
) -> BeatGrid | None:
    timing = analysis.get("timing")
    if not isinstance(timing, Mapping):
        return None
    onsets, drum_hits, end_seconds = _grid_drum_hits(raw_transcription)
    notes = _grid_notes(raw_transcription)
    end_seconds = max([end_seconds, *(end for _start, end, _midi, _weight in notes)])
    tapped = bool(timing.get("tappedBeats"))
    short_bars = (
        [(item["seconds"], item["beats"]) for item in timing["shortBars"]]
        if compound is None and timing.get("shortBars") is not None
        # Where no drums keep the beat, the harmony cannot find a bar of two beats.
        else [] if tapped and len(drum_hits) < MIN_DRUM_HITS else None
    )
    sections = timing.get("sections")
    if sections:
        short_bars = sections
    bars = _bars_without_drums(timing, raw_transcription, beats_per_measure, compound)
    groove = _groove(timing, raw_transcription, beats_per_measure, compound) if bars is None and not sections else None
    beats = bars.beats if bars is not None else groove[0] if groove is not None else _beats(timing, raw_transcription)[0]
    if bars is not None:
        pass  # these beats fill whole bars already
    elif compound == "eighth":
        # The tracker followed eighths of a 6/8 bar: the bar grid uses every
        # other one, so a bar of three quarter-note beats holds six eighths.
        beats = quarter_beats_from_eighths(beats, drum_hits=drum_hits)
    elif compound == "quarter-offbeat":
        # Its quarter notes fell between the kick's eighths: move them onto them.
        beats = quarter_beats_on_the_kick(beats)
    built = lambda start, short_bars: build_beat_grid(  # noqa: E731
        beats,
        meter=beats_per_measure,
        end_seconds=end_seconds,
        onsets=onsets,
        drum_hits=drum_hits,
        notes=notes,
        analysis_downbeats=(
            timing.get("downbeatsSeconds")
            if isinstance(timing.get("downbeatsSeconds"), list)
            else None
        ),
        analysis_meter_confidence=_optional_confidence(timing.get("meterConfidence")),
        bar_line_seconds=sections[0][0] if sections else timing.get("barLineSeconds") if compound is None or tapped else None,
        sections=timing["oddMetre"][1] if sections else None,
        whole_bars=None if bars is None else start,
        half_bars=() if bars is None or start != (bars.first_bar, bars.place_chance) else bars.half_bars,
        groove_start=None if groove is None else start,
        drummed_odds=(
            _drummed_odds(raw_transcription)
            if groove is not None or beats_per_measure in ODD_METRES and len(drum_hits) >= MIN_DRUM_HITS
            else None
        ),
        short_bars=short_bars,
        exact=tapped,
        music_start=_first_sound(raw_transcription),
        resumed=timing.get("silencesJoined") or (),
    )
    start = (bars.first_bar, bars.place_chance) if bars is not None else None if groove is None else (groove[1].first_pulse, groove[1].chance)
    grid = built(start, short_bars)
    swung = bars is not None and beats_per_measure == BEATS_PER_BAR and timing.get("swings")
    if grid is None or not (groove or swung) or short_bars or timing.get("barLineSeconds") is not None:
        return grid
    told = _bars_by_chords(grid, settled_beats(beats, onsets), raw_transcription)
    if told is None or told[2] and (grid.bar_phase_confidence or 0.0) >= told[1]:
        return grid
    return built(told[:2], []) or grid


def _bars_by_chords(
    grid: BeatGrid, settled: tuple[list[float], list[float]] | None, raw_transcription: Mapping[str, Any]
) -> tuple[int, float, bool] | None:
    """The first tracked beat that starts a bar by the chords over a walking bass, how likely that is, and whether ``grid`` has the same bars."""
    from app.audio_chords_pipeline import heard_notes

    if settled is None:
        return None
    pulses, (times, places) = settled[1], grid.real_beats()
    found = []
    for pulse in pulses:
        after = bisect.bisect_left(times, pulse)
        beat = min(range(max(0, after - 1), min(len(times), after + 1)), key=lambda beat: abs(times[beat] - pulse))
        found.append(places[beat])
    # The score may begin after the first tracked beats.
    step = (pulses[-1] - pulses[0]) / (len(pulses) - 1)
    first = next((at for at, pulse in enumerate(pulses) if pulse > times[0] - step / 2), 0)
    for at in range(first - 1, -1, -1):
        found[at] = (found[at + 1] - 1) % BEATS_PER_BAR
    told = bars_by_chords(heard_notes(raw_transcription), pulses, found)
    return None if told is None else (*told, all((beat - told[0]) % BEATS_PER_BAR == place for beat, place in enumerate(found)))


def _first_sound(raw_transcription: Mapping[str, Any]) -> float | None:
    """When the first note that is written or the first drum hit starts."""
    onsets, _drum_hits, _end = _grid_drum_hits(raw_transcription)
    written = [
        event for event in raw_transcription.get("pitchedNoteEvents", ())
        if isinstance(event, Mapping) and not {ECHO_WARNING, STRAY_WARNING} & set(event.get("warnings") or ())
    ]
    return min([*onsets, *(note[0] for note in _grid_notes({"pitchedNoteEvents": written}))], default=None)


def collect_score_evidence(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
) -> dict[str, Any]:
    """Load and cross-check the raw transcription and analysis a score uses.

    Returns detached evidence: the validated raw transcription, analysis, the
    builder's pitched-note inputs, and explicit timing evidence. Raises
    :class:`ScorePreviewUnavailableError` for missing evidence and
    :class:`ScorePreviewError` for invalid or mismatched evidence.
    """
    _record_pointer(record)
    try:
        raw_transcription = load_raw_transcription(job_id, settings)
    except RawTranscriptionError as exc:
        raise ScorePreviewError(
            "Published raw transcription could not be validated."
        ) from exc
    if raw_transcription is None:
        raise ScorePreviewUnavailableError(
            "Published raw transcription is unavailable."
        )
    source_analysis = raw_transcription.get("sourceAnalysis")
    if (
        not isinstance(source_analysis, Mapping)
        or raw_transcription.get("transcriptionVersion")
        != record.get("transcription_version")
        or raw_transcription.get("createdAt") != record.get("transcribed_at")
        or source_analysis.get("fileName") != ANALYSIS_JSON_RELATIVE_PATH
        or source_analysis.get("analysisVersion") != record.get("analysis_version")
    ):
        raise ScorePreviewError(
            "Published raw transcription does not match the job's current evidence."
        )
    aligned_count = sum(
        1
        for candidate in raw_transcription.get("alignmentCandidates", ())
        if isinstance(candidate, Mapping) and "alignedTimeSeconds" in candidate
    )
    expected_counts = (
        ("pitched_event_count", len(raw_transcription.get("pitchedNoteEvents", ()))),
        ("percussion_event_count", len(raw_transcription.get("percussionEvents", ()))),
        ("aligned_event_count", aligned_count),
    )
    if any(
        isinstance(record.get(field), bool)
        or not isinstance(record.get(field), int)
        or record.get(field) != count
        for field, count in expected_counts
    ):
        raise ScorePreviewError(
            "Published raw transcription counts do not match the job record."
        )
    analysis = _load_score_analysis(job_id, settings)
    if analysis is None:
        raise ScorePreviewUnavailableError(
            "Saved audio analysis is unavailable; tempo evidence is required."
        )
    if not isinstance(analysis, Mapping):
        raise ScorePreviewError("Saved audio analysis is invalid.")
    if (
        analysis.get("analysisVersion") != record.get("analysis_version")
        or analysis.get("createdAt") != record.get("analyzed_at")
        or analysis.get("sourceAsset") != "analysis.wav"
    ):
        raise ScorePreviewError(
            "Saved audio analysis does not match the job's current evidence."
        )
    timing = analysis.get("timing")
    if not isinstance(timing, Mapping):
        raise ScorePreviewError("Saved audio analysis timing is invalid.")
    try:
        timing = score_timing(job_id, settings, record, timing, raw_transcription)
    except ChosenTempoError as exc:
        raise ScorePreviewUnavailableError(str(exc)) from exc
    analysis = {**analysis, "timing": timing}
    tempo = timing.get("tempoBpm")
    if isinstance(tempo, bool) or not isinstance(tempo, (int, float)):
        raise ScorePreviewUnavailableError(
            "No music was found in this recording to build bars on. Check that the file is complete, or add another copy of it."
        )
    tempo_stable = timing.get("tempoStable")
    meter_request = stored_meter_request(record)
    beats_per_measure, meter_source, meter_confidence = score_meter(
        analysis, raw_transcription, meter_request
    )
    compound = score_compound(
        analysis,
        raw_transcription,
        beats_per_measure=beats_per_measure,
        meter_source=meter_source,
        request=meter_request,
    )
    bars = _bars_without_drums(timing, raw_transcription, beats_per_measure, compound)
    beat_grid, pairing = score_beat_grid_and_pairing(
        analysis,
        raw_transcription,
        beats_per_measure=beats_per_measure,
        compound=compound,
        chord_changes=(
            _heard_chord_changes(job_id, settings, record)
            if compound is not None and beats_per_measure == 6
            else None
        ),
    )

    pitched_inputs = [
        {
            "id": event["id"],
            "sourceKind": event["sourceKind"],
            "startSeconds": event["startSeconds"],
            "endSeconds": event["endSeconds"],
            "midiNote": event["midiNote"],
            "midiPitch": event["midiPitch"],
            "confidence": event["confidence"],
            "warnings": [
                *(text for text in event.get("warnings", ()) if text != DOUBT_WARNING),
                *([DOUBT_WARNING] if is_doubtful(event) else []),
            ],
        }
        for event in raw_transcription.get("pitchedNoteEvents", ())
        if not {ECHO_WARNING, STRAY_WARNING} & set(event.get("warnings", ()))
    ]
    return {
        "rawTranscription": raw_transcription,
        "analysis": analysis,
        "pitchedInputs": pitched_inputs,
        "echoNotes": sum(ECHO_WARNING in event.get("warnings", ()) for event in raw_transcription.get("pitchedNoteEvents", ())),
        "strayNotes": sum(STRAY_WARNING in event.get("warnings", ()) for event in raw_transcription.get("pitchedNoteEvents", ())),
        "tempoBpm": float(tempo),
        "beatsPerMeasure": beats_per_measure,
        "meterSource": meter_source,
        "tempoConfidence": _optional_confidence(timing.get("tempoConfidence")),
        "meterConfidence": meter_confidence,
        "tempoStable": tempo_stable if isinstance(tempo_stable, bool) else None,
        "percussionEventCount": len(raw_transcription.get("percussionEvents", ())),
        "compound": compound is not None,
        "beatsHalved": beat_grid is not None
        and _was_halved(timing, raw_transcription, beats_per_measure, compound, bars),
        "perhapsHalved": bars is not None and beat_grid is not None and bars.perhaps_halved and compound is None,
        "threeOrSix": beat_grid is not None and (
            timing.get("threeOrSix", False) or (bars is not None and meter_source == "notes" and bars.three_or_six)
        ),
        "offBeat": bars is not None and beat_grid is not None and bars.moved_half,
        "slippedBars": bars.slips if bars is not None and beat_grid is not None else 0,
        "tempoRequest": stored_tempo_request(record),
        "tappedBeats": timing.get("tappedBeats"),
        "missedTaps": timing.get("missedTaps") or [],
        "untappedSeconds": max(0.0, _music_end(raw_transcription) - timing["beatsSeconds"][-1])
        if timing.get("tappedBeats") else 0.0,
        "misheardBpm": timing.get("misheardBpm"),
        "stumblingBpm": timing.get("stumblingBpm"),
        "unplayedBpm": timing.get("unplayedBpm"),
        "swungBpm": timing.get("swungBpm"),
        "backbeatBpm": timing.get("backbeatBpm"),
        "swings": bool(timing.get("swings")),
        "halfSpeedBpm": timing.get("halfSpeedBpm"),
        "shortStrokes": bool(timing.get("shortStrokes")),
        "slippingBeat": bool(timing.get("slippingBeat")),
        "slidBeat": bool(timing.get("slidBeat")),
        "slidOneSixteenth": bool(timing.get("slidOneSixteenth")),
        "besideTheBeat": bool(timing.get("besideTheBeat")),
        "stopsAt": Joined(*timing["joinedBy"]).goes_on_at if "joinedBy" in timing else [],
        "tempoChangesAt": _tempo_changes_at(timing),
        "sections": bool(timing.get("sections")),
        "setParts": bool(timing.get("setParts")),
        "eighthsPerBar": timing.get("eighthsPerBar"),
        "eighthsNotWritten": meter_request if meter_request in ODD_EIGHTHS_REQUESTS and not timing.get("eighthsPerBar") else None,
        "beatsBetween": bars is None and beat_grid is not None
        and _was_between(timing, raw_transcription, beats_per_measure, compound),
        "beatFromNotes": timing.get("tempoSource") == TEMPO_SOURCE_NOTES,
        "beatGrid": beat_grid,
        "barPairing": pairing,
        "beatsInThrees": bool(timing.get("beatsInThrees")),
        "dottedBeatsTracked": bool(timing.get("dottedBeatsTracked")),
    }


#: How the warning about a song whose parts have different time signatures begins. The page looks for it as well.
PARTS_WARNING = "The time signature changes:"


def _sections_named(measures: Sequence[Mapping[str, Any]], meter: int) -> str:
    """Each time signature with the bar it starts at."""
    found: list[tuple[float, int]] = []
    for number, measure in enumerate(measures, start=1):
        beats = measure_beats(measure, meter)
        if not found or found[-1][0] != beats:
            found.append((beats, number))
    named = ["{}/{} from bar {}".format(*signature_of(beats), number) for beats, number in found]
    return ", ".join(named[:8]) + (f" and {len(named) - 8} more" if len(named) > 8 else "")


def _tempo_changes_at(timing: Mapping[str, Any]) -> list[float]:
    """When each change of tempo starts."""
    places = [place for place, _speed in timing["joinedBy"][1]] if "joinedBy" in timing else []
    return [place for before, place in zip([-math.inf, *places], places) if place - before > SAME_CHANGE_SECONDS]


def _was_halved(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int, compound: str | None, bars: BarPath | None
) -> bool:
    """Whether the tracker counted eighths and every other one was dropped."""
    if bars is not None:
        return bars.halved and compound is None and not timing.get("halvesFollowed")
    groove = _groove(timing, raw_transcription, beats_per_measure, compound)
    return _beats(timing, raw_transcription)[1] if groove is None else groove[1].pulses_per_beat == 2


def _was_between(
    timing: Mapping[str, Any], raw_transcription: Mapping[str, Any], beats_per_measure: int, compound: str | None
) -> bool:
    """Whether the tracker followed what plays halfway between the beats."""
    groove = _groove(timing, raw_transcription, beats_per_measure, compound)
    return groove is not None and groove[1].between


def _music_end(raw_transcription: Mapping[str, Any]) -> float:
    """When the last note or drum hit starts."""
    onsets, _drum_hits, _end = _grid_drum_hits(raw_transcription)
    return max([0.0, *onsets, *(note[0] for note in _grid_notes(raw_transcription))])


def _heard_chord_changes(job_id: str, settings: Settings, record: Mapping[str, Any]) -> list[float] | None:
    """Times where the chords heard in the audio change from one named chord to another."""
    from app.audio_chords import AudioChordsError, load_audio_chords_artifact

    created_at = record.get("harmonized_at")
    if record.get("harmony_status") != "completed" or not isinstance(created_at, str):
        return None
    try:
        artifact = load_audio_chords_artifact(settings, job_id, created_at)
    except AudioChordsError:
        return None
    if artifact is None:
        return None
    changes = []
    previous = None
    for segment in artifact["segments"]:
        symbol = segment["symbol"]
        if symbol is None:
            continue
        if previous is not None and symbol != previous:
            changes.append(float(segment["startSeconds"]))
        previous = symbol
    return changes


# A musician's 6/8 with no detected pulse: a tracked beat this fast is the eighth.
COMPOUND_EIGHTH_PULSE_BPM = 110.0
# Three tracked beats per bar this fast may be eighths of 6/8 that the drums
# could not settle (see :func:`app.beat_grid.infer_compound`).
FAST_THREE_BEAT_BPM = 130.0
# 6/8 this slow (dotted quarters per minute) is often counted, and written, in 12/8.
SLOW_COMPOUND_DOTTED_BPM = 66.0


# Untapped music at the end longer than this is worth a word.
_UNTAPPED_SECONDS = 8.0


def _followed_tempo(evidence: Mapping[str, Any]) -> float | None:
    """The beats per minute the bars follow, counted the way the musician chose them."""
    grid = evidence.get("beatGrid")
    tempo = grid.tempo_bpm if grid is not None else evidence.get("tempoBpm")
    if not tempo:
        return None
    # A chosen 6/8 or 12/8 is counted in dotted quarters.
    dotted = evidence.get("beatsInThrees") or evidence.get("compound") and evidence.get("meterSource") == "musician"
    return tempo / 1.5 if dotted else tempo


def score_evidence_warnings(
    document: Mapping[str, Any],
    evidence: Mapping[str, Any],
    *,
    single_draft_part_warning: bool = True,
    percussion_notated: bool = False,
) -> list[str]:
    """Return builder warnings plus explicit timing and omitted-layer warnings."""
    warnings = list(document["warnings"])
    if single_draft_part_warning:
        warnings.append(
            "Pitched events are shown as one draft part; instrument-specific part "
            "assignment is not included."
        )
    tempo_confidence = evidence["tempoConfidence"]
    meter_confidence = evidence["meterConfidence"]
    if evidence.get("misheardBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['misheardBpm'])} per minute, where the snare never repeats; "
            f"at {round(evidence['beatGrid'].tempo_bpm)} it does, so the bars follow that. Set the tempo if you count it differently."
        )
    elif evidence.get("stumblingBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['stumblingBpm'])} per minute, where it stumbled from bar to bar. "
            f"It runs evenly at another tempo, so the score is written at {round(evidence['beatGrid'].tempo_bpm)}. Set the tempo "
            "if you count it differently."
        )
    if evidence.get("unplayedBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['unplayedBpm'])} per minute, where the drums play nothing together. "
            f"Their own hits keep {round(evidence['beatGrid'].tempo_bpm)}, so the bars follow those. Set the tempo if you count it differently."
        )
    if evidence.get("swungBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['swungBpm'])} per minute. The cymbals swing and the bass plays at "
            f"{round(evidence['beatGrid'].tempo_bpm)}, so the bars follow those. Set the tempo if you count it differently."
        )
    if evidence.get("backbeatBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['backbeatBpm'])} per minute. Kick and snare take turns on the beats of a slow "
            f"{round(evidence['beatGrid'].tempo_bpm)}, so the bars follow those. Set the tempo if you count it differently."
        )
    if evidence.get("halfSpeedBpm") is not None and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat was first followed at {round(evidence['halfSpeedBpm'])} per minute, with a snare on every beat. It is written at "
            f"{round(evidence['beatGrid'].tempo_bpm)}, with the snare on every other beat. Set the tempo if you count it differently."
        )
    if evidence.get("shortStrokes"):
        warnings.append(
            "The beat was first followed on the short strokes of the swing for some of the song. "
            "The bars follow the walking bass. Check where the bars start."
        )
    if evidence.get("slippingBeat") and evidence.get("beatGrid") is not None:
        warnings.append(
            f"The beat slipped every few bars when it was followed by ear alone. The drums keep a steady "
            f"{round(evidence['beatGrid'].tempo_bpm)} per minute, so the bars follow the drums."
        )
    if evidence.get("slidBeat") and evidence.get("beatGrid") is not None:
        warnings.append(
            "The beat slid to the side in the middle of the song when it was followed by ear alone. It is put in line with the "
            "side that the drums, the bass and the chords fit best. If the bar lines are half a beat off, tap the beat."
        )
    if evidence.get("slidOneSixteenth") and evidence.get("beatGrid") is not None:
        warnings.append(
            "The beat slid onto a stroke beside it for some bars when it was followed by ear alone. It is put back where "
            "the groove of the other bars lies. If bar lines are a little off there, tap the beat."
        )
    if evidence.get("besideTheBeat") and evidence.get("beatGrid") is not None:
        warnings.append(
            "The beat was first followed on strokes beside it. It is put where the drums, the bass and the chords make "
            "likely bars. If the bar lines are a little off, tap the beat."
        )
    if evidence.get("stopsAt") and evidence.get("beatGrid") is not None:
        times = ", ".join(f"{int(seconds) // 60}:{int(seconds) % 60:02d}" for seconds in evidence["stopsAt"])
        warnings.append(
            f"The song is silent before {times}. The bars after it are counted so that the rhythm goes on as before it. "
            "Check the first bar there."
        )
    if evidence.get("tempoChangesAt") and evidence.get("beatGrid") is not None:
        times = ", ".join(f"{int(seconds) // 60}:{int(seconds) % 60:02d}" for seconds in evidence["tempoChangesAt"])
        warnings.append(f"The song changes its tempo near {times}, and the bars follow it. Check the first bar there.")
    if evidence.get("beatsBetween"):
        warnings.append(
            "The beat was first followed half a beat off, on what plays between the beats. The drums, bass and chords "
            "fit better half a beat later, so the score is written there. If you count it differently, set the bar "
            "line under How the song is counted."
        )
    if evidence.get("tempoRequest") is not None:
        chosen, followed = evidence["tempoRequest"], _followed_tempo(evidence)
        if followed is None or abs(followed / chosen - 1) <= _SAME_TEMPO:
            warnings.append(f"The beat was followed at the tempo you chose ({chosen} per minute); bars and chords follow it.")
        else:
            warnings.append(
                f"You chose {chosen} beats per minute, but no steady beat was found there; the bars and chords follow "
                f"{round(followed)} per minute instead. Tap the tempo while you listen to find the tempo of this recording."
            )
    tapped, left = evidence.get("tappedBeats"), evidence.get("untappedSeconds") or 0.0
    if tapped:
        warnings.append(f"The bars and chords follow the {tapped} beats you tapped.")
        if evidence.get("missedTaps"):
            times = ", ".join(dict.fromkeys(f"{int(seconds) // 60}:{int(seconds) % 60:02d}" for seconds in evidence["missedTaps"]))
            warnings.append(f"A tap seems to be missing near {times}, where the music goes on. That beat was filled in. Check the bars there.")
        if left > _UNTAPPED_SECONDS:
            warnings.append(
                f"You did not tap the last {round(left)} seconds; the bars there keep the tempo of your last beats "
                "and may drift from the music."
            )
    meter_source = evidence["meterSource"]
    if tapped:
        pass
    elif tempo_confidence is None:
        warnings.append(
            "PopEx cannot tell how sure the tempo is; check that the bar lines follow the music."
        )
    elif tempo_confidence < 0.50:
        warnings.append(
            "The tempo is uncertain; check that the bar lines follow the music."
        )
    grid = evidence.get("beatGrid")
    if grid is None:
        warnings.append(
            "Too few beats were found to follow the recording, so the bars keep one "
            "constant tempo and may drift from the music. To give the beats yourself, use Tap every beat "
            "under How the song is counted."
        )
        if evidence["tempoStable"] is False:
            warnings.append(
                "The tempo is unsteady in this recording; check that the bar lines follow the music."
            )
    else:
        if grid.mode == "following" and not tapped and not evidence.get("tempoChangesAt"):
            warnings.append(
                "The tempo moves in this recording and the bars move with it; "
                "check the bar lines where the beat is unclear."
            )
        if evidence.get("beatsHalved"):
            warnings.append(
                f"The beat was first counted twice as fast ({round(grid.tempo_bpm * 2)} per minute). The music fits "
                f"{round(grid.tempo_bpm)} better, so the faster beats are written as eighths; set the tempo if you count "
                "them as beats."
            )
        if evidence.get("perhapsHalved"):
            warnings.append(
                f"You may count this song half as fast: the notes fit {round(grid.tempo_bpm / 2)} beats per minute nearly as well as "
                f"{round(grid.tempo_bpm)}. If the clicks are too fast, choose Half as fast under Tempo in How the song is counted."
            )
        shorter = [
            f"bar {index + 1} has {counted(measure[SHORT_BAR_KEY], 'beat', 'beats')}"
            for index, measure in enumerate(document.get("measures") or ())
            if SHORT_BAR_KEY in measure
        ]
        eighths = evidence.get("eighthsPerBar")
        if eighths:
            # Every bar between the first and the last is known, so one of another length is one that the musician marked.
            lengths = [measure_beats(measure, int(evidence["beatsPerMeasure"])) for measure in document.get("measures") or ()]
            others = [f"bar {bar} has {counted(beats, 'beat', 'beats')}" for bar, beats in enumerate(lengths[1:-1], 2) if beats != eighths / 2]
            if others:
                warnings.append(
                    f"Bars are counted from the {'bar' if len(others) == 1 else 'bars'} of another length you marked: "
                    f"{', '.join(others[:8])}{f' and {len(others) - 8} more' if len(others) > 8 else ''}."
                )
            if meter_source != "musician":
                warnings.append(
                    f"The song repeats every {eighths} eighths, so its bars are in {eighths}/8. "
                    "If you count it in another time signature, choose it under Time signature."
                )
        elif evidence.get("sections"):
            named = _sections_named(document.get("measures") or (), int(evidence["beatsPerMeasure"]))
            warnings.append(
                f"{PARTS_WARNING} {named}, as you set it." if evidence.get("setParts") else f"{PARTS_WARNING} {named}. Check the "
                "bars around each change. If you count the whole song in one, choose it under Time signature."
            )
        elif shorter and getattr(grid, "short_found", False):
            several = len(shorter) > 1
            warnings.append(
                f"{', '.join(shorter[:8])[:1].upper()}{', '.join(shorter[:8])[1:]}"
                f"{f' and {len(shorter) - 8} more bars are shorter' if len(shorter) > 8 else ''}: "
                f"after {'each of them' if several else 'it'}, the harmony and the bass start their next bar "
                f"sooner than after four beats. The place can be a bar or two off. To move or remove {'one of them' if several else 'it'}, "
                "see A shorter bar under How the song is counted."
            )
        elif shorter:
            warnings.append(
                f"Bars are counted from the shorter {'bar' if len(shorter) == 1 else 'bars'} you marked: {', '.join(shorter[:8])}"
                f"{f' and {len(shorter) - 8} more' if len(shorter) > 8 else ''}."
            )
        if grid.bar_phase_source == "none":
            warnings.append(
                "The first beat of the bar could not be confirmed; bars start on the "
                "likeliest beat and may be shifted by a beat or more. "
                "If beat 1 is in the wrong place, move the bar lines and draft again."
            )
        elif grid.bar_phase_source == "musician" and not (shorter or tapped or evidence.get("barPairing") == "musician"):
            warnings.append("Bars start where you set the bar line; the beats still come from the recording.")
        elif grid.bar_phase_source == "harmony":
            warnings.append(
                "The first beat of the bar comes from where the harmony changes; "
                "check that bar lines fall where you count 1."
            )
        elif grid.bar_phase_source == "analysis":
            warnings.append(
                "The first beat of the bar comes from the audio analysis alone; "
                "check that bar lines fall where you count 1."
            )
    if meter_source == "analysis" and (
        meter_confidence is None or meter_confidence < 0.50
    ):
        warnings.append(
            "The number of beats in a bar is uncertain; check that bars group the beats the way you count them."
        )
    if evidence["percussionEventCount"] and not percussion_notated:
        warnings.append(
            "Percussion events are present but are not rendered in this pitched-note draft."
        )
    grid = evidence.get("beatGrid")
    tempo = grid.tempo_bpm if grid is not None else evidence.get("tempoBpm")
    if (
        evidence.get("beatsPerMeasure") == 3
        and meter_source != "musician"
        and not evidence.get("compound")
        and isinstance(tempo, (int, float))
        and (tempo >= FAST_THREE_BEAT_BPM or evidence.get("threeOrSix"))
    ):
        warnings.append(
            f"Bars of three {'quick ' if tempo >= FAST_THREE_BEAT_BPM else ''}beats ({round(tempo)} per minute) could also be half "
            "of a 6/8 bar (two beats of three eighths); count along with the recording to check which fits, and choose 6/8 under "
            "Time signature if that does."
        )
    if evidence.get("beatsInThrees"):
        warnings.append(
            "The notes divide each beat in three, so it is written as three eighths: "
            + ("12/8, four beats in a bar." if evidence.get("beatsPerMeasure") == 6 else "6/8, two beats in a bar.")
            + " If you would rather read triplets, choose 4/4 under Time signature."
        )
    elif evidence.get("compound") and evidence.get("beatsPerMeasure") == 6:
        warnings.append(
            "Each bar holds four beats of three eighths, written in 12/8. "
            + (
                "Bars start where the chords change; check that bar lines fall where you count 1."
                if evidence.get("barPairing") == "chords"
                else "Bars start where you began to tap."
                if evidence.get("barPairing") == "musician" and tapped
                else "Bars start where you set the bar line."
                if evidence.get("barPairing") == "musician"
                else "No chord changes settled which beat starts the bar, so bars may be shifted by half a bar."
            )
        )
    elif evidence.get("compound") and not tapped and meter_source != "musician":
        warnings.append(
            "The low accents and bass notes group each bar in two beats of three eighths, so it is "
            "written in 6/8; check that bars group the beats the way you count them."
            + (
                " Its beats divide in three; choose 4/4 under Time signature if you count four beats with triplets or a swing."
                if evidence.get("dottedBeatsTracked")
                else " It may also be in 3/4: choose that under Time signature if you count to three."
                if evidence.get("threeOrSix")
                else ""
            )
        )
        if (
            isinstance(tempo, (int, float))
            and tempo / 1.5 <= SLOW_COMPOUND_DOTTED_BPM
        ):
            warnings.append(
                f"At this slow tempo ({round(tempo / 1.5)} dotted quarters per minute) the song may be "
                "counted in four, as 12/8 with two of these bars in each; choose 12/8 under Time "
                "signature if that is how you count it."
            )
    if evidence.get("offBeat"):
        warnings.append(
            "The beat was first followed between the notes; the bars were moved by half a beat to where the harmony changes "
            "and low notes begin. Move the bar lines if you hear the beat elsewhere."
        )
    slipped = evidence.get("slippedBars") or 0
    if slipped:
        warnings.append(
            f"The beat was lost or counted twice in {slipped} bar{'s' if slipped != 1 else ''}, as when a player "
            "stretches time; those bars were divided evenly, so check their rhythm. If more bars are wrong, use Tap every beat "
            "under How the song is counted."
        )
    if meter_source == "notes":
        warnings.append(
            ("The drums do not say how many beats a bar has, so the bars" if evidence["percussionEventCount"] else "Without drums, the bars")
            + " come from where the harmony changes and where low and long notes begin; "
            "check that bars group the beats the way you count them."
            + (
                " If you count two beats in a bar, choose 2/4 under Time signature."
                if evidence.get("beatsPerMeasure") == 4
                else " If you count four beats in a bar, choose 4/4 under Time signature."
                if evidence.get("beatsPerMeasure") == 2
                else ""
            )
        )
    elif evidence.get("setParts") or evidence.get("sections") and meter_source != "musician":
        pass  # the note on the time signatures says it
    elif meter_source == "drums-and-bass":
        warnings.append(
            "The bar length comes from where kick drum, snare and bass notes repeat; "
            "check that bars group the beats the way you count them."
        )
    elif evidence.get("eighthsNotWritten"):
        warnings.append(
            f"You chose {evidence['eighthsNotWritten']}, but too few beats were found to write it, so this draft is in "
            f"{evidence['beatsPerMeasure']}/4. Use Tap every beat under How the song is counted, then draft again."
        )
    elif meter_source == "musician":
        warnings.append(
            "The time signature is the one you chose for this recording; bars and chords follow it, "
            "and the first beat of the bar still comes from the recording."
        )
        eighths = round(2 * float(evidence.get("tempoBpm") or 0))
        if evidence.get("beatsPerMeasure") == 7 and 0 < eighths <= MAX_TEMPO_REQUEST:
            warnings.append(
                "If you count 7/8, each of these bars holds two of yours. "
                "For one bar each, choose 7/8 under Time signature and draft again."
            )
    elif meter_source != "analysis":
        warnings.append(
            "The number of beats in a bar could not be heard, so 4/4 is assumed; "
            "choose the time signature if you count it differently."
        )
    if not tapped and written_as_one_line((evidence.get("rawTranscription") or {}).get("warnings") or ()):
        # A tune alone has no harmony that changes, and one note says what several do for a band.
        harmony = [warning for warning in warnings if "where the harmony changes" in warning]
        warnings = [warning for warning in warnings if warning not in harmony]
        if evidence.get("beatFromNotes"):
            warnings.append(
                "The beat and the bars come from where the notes start and how long they last. A tune alone leaves them open more "
                "often than a band does: if you count it twice or half as fast, or from another beat, say so under How the song is counted."
            )
        elif harmony:
            warnings.append(
                "The bars come from where low and long notes begin. A tune alone leaves them open more often than a band does: "
                "if you count from another beat, say so under How the song is counted."
            )
    return warnings


def build_score_preview(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    *,
    include_measures: bool = False,
) -> dict[str, Any]:
    """Build a detached score-preview payload from published artifacts."""
    evidence = collect_score_evidence(job_id, settings, record)
    raw_transcription = evidence["rawTranscription"]
    analysis = evidence["analysis"]
    try:
        document = build_score_document(
            evidence["pitchedInputs"],
            tempo_bpm=evidence["tempoBpm"],
            beats_per_measure=evidence["beatsPerMeasure"],
            beat_grid=evidence["beatGrid"],
        )
    except ScoreConstructionError as exc:
        raise ScorePreviewError(
            "Score preview could not be constructed from saved evidence."
        ) from exc

    warnings = score_evidence_warnings(document, evidence)
    harmony_pointer = record.get("harmony_artifact_file_name")
    if (
        record.get("harmony_status") == "completed"
        and isinstance(harmony_pointer, str)
    ):
        warnings.append(
            "Harmonic context is available but chord-symbol measure mapping "
            "is deferred to a later slice; this draft carries no chord symbols."
        )
    warnings = warnings[:16]

    source_analysis = raw_transcription.get("sourceAnalysis", {})
    payload: dict[str, Any] = {
        "available": True,
        "schemaVersion": SCORE_SCHEMA_VERSION,
        "builderVersion": SCORE_BUILDER_VERSION,
        "tempoBpm": document["tempoBpm"],
        "beatsPerMeasure": document["beatsPerMeasure"],
        "divisions": document["divisions"],
        "meterSource": evidence["meterSource"],
        "measureCount": document["measureCount"],
        "noteCount": document["noteCount"],
        "percussionEventCount": evidence["percussionEventCount"],
        "warnings": warnings,
        "timingEvidence": {
            "tempoConfidence": evidence["tempoConfidence"],
            "tempoStable": evidence["tempoStable"],
            "meterConfidence": evidence["meterConfidence"],
        },
        "provenance": {
            "transcriptionVersion": raw_transcription.get("transcriptionVersion"),
            "transcribedAt": raw_transcription.get("createdAt"),
            "analysisVersion": analysis.get("analysisVersion"),
            "analysisCreatedAt": analysis.get("createdAt"),
            "sourceAnalysisFile": source_analysis.get("fileName")
            if isinstance(source_analysis, Mapping)
            else None,
        },
        "downloadUrls": {
            "midi": f"/api/jobs/{job_id}/score/download?format=midi",
            "musicxml": f"/api/jobs/{job_id}/score/download?format=musicxml",
        },
    }
    if include_measures:
        payload["measures"] = document["measures"]
    return copy.deepcopy(payload)


def render_score_download(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    *,
    format: str,
) -> tuple[bytes, str, str]:
    """Render score bytes for an explicit ``midi`` or ``musicxml`` format."""
    if format not in ("midi", "musicxml"):
        raise ScorePreviewUnavailableError("Unsupported score format.")
    preview = build_score_preview(
        job_id, settings, record, include_measures=True
    )
    document = {
        "schemaVersion": preview["schemaVersion"],
        "tempoBpm": preview["tempoBpm"],
        "beatsPerMeasure": preview["beatsPerMeasure"],
        "divisions": preview["divisions"],
        "measureCount": preview["measureCount"],
        "measures": preview["measures"],
    }
    try:
        if format == "midi":
            return (
                score_to_midi_bytes(document),
                "draft-score.mid",
                "audio/midi",
            )
        text = score_to_musicxml_text(document)
    except ScoreConstructionError as exc:
        raise ScorePreviewError(
            "Score download could not be rendered from saved evidence."
        ) from exc
    return (
        text.encode("utf-8"),
        "draft-score.musicxml",
        "application/vnd.recordare.musicxml+xml",
    )


__all__ = [
    "ScorePreviewError",
    "ScorePreviewUnavailableError",
    "build_score_preview",
    "collect_score_evidence",
    "score_evidence_warnings",
    "render_score_download",
]
