"""Build and publish one persisted draft-score document for a score attempt.

The pipeline reuses the reviewed score builder and exporters from
:mod:`app.score_construction` and the evidence checks from
:mod:`app.score_api`. It adds two optional, honestly labelled layers:

- chord symbols from a completed, matching harmonic context: a measure gets a
  symbol only when one resolved candidate covers at least half the measure and
  no competing candidate covers a quarter of it; every overlapping window,
  including unresolved ones, is kept as per-measure review evidence;
- part labels from a completed, matching editable interpretation: a note is
  labelled only when its raw event maps to exactly one interpretation part;
- a separate percussion part of broad drum voices built from the raw
  percussion events: voices come from a completed, matching interpretation,
  otherwise from the documented raw hit-kind table; unresolved hits stay in an
  explicit unresolved lane and are never assigned to a specific drum;
- guitar and bass tablature as a separate fingering layer on already
  quantized notes: bass fingers the separated bass-stem line by default (the
  full mix's lowest line when there is no bass stem) and guitar only fingers
  a line the musician chose; pitches are never changed.

Raw events and interpretation drafts are read, never modified. Exports are
dry-run before publication so a saved score is always downloadable.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.applause import applause_note_of
from app.audio_chords import AudioChordsError, load_audio_chords_artifact
from app.beat_grid import MIN_DRUM_HITS, MIN_HALVED_BPM
from app.config import Settings
from app.harmony_artifacts import (
    HARMONY_ARTIFACT_RELATIVE_PATH,
    HarmonyArtifactError,
    harmony_raw_evidence,
    harmony_raw_evidence_matches,
    load_harmony_artifact,
)
from app.score_api import (
    ScorePreviewError,
    ScorePreviewUnavailableError,
    collect_score_evidence,
    score_evidence_warnings,
)
from app.score_artifacts import (
    SCORE_ARTIFACT_SCHEMA_VERSION,
    SCORE_ARTIFACT_TYPE,
    ScoreArtifactError,
    score_attempt_artifact_file_name,
    write_score_artifact,
)
from app.jazz_kit import without_unplayed
from app.percussion_interpretation import broad_voice_for_hit
from app.percussion_transcription import drums_note
from app.key_changes import signature_keys, signature_words
from app.recording_tuning import recording_tuning, tuning_note
from app.review_notes import counted, share
from app.score_construction import (
    ACCOMPANIMENT_SOURCE_KINDS,
    READING_REDUCTION_MAX_PER_STAFF,
    faint_overtones,
    likely_drum_sound,
    reading_reduction,
    HEARD_PERCUSSION,
    PERCUSSION_NOTATION,
    SCORE_BUILDER_VERSION,
    SCORE_SCHEMA_VERSION,
    ScoreConstructionError,
    build_score_document,
    is_triplet_position,
    part_of_source,
    percussion_hit_counts,
    plan_score_parts,
    score_to_midi_bytes,
    score_to_musicxml_text,
)
from app.score_sources import (
    COMPOUND_METER_REQUESTS,
    effective_tablature_request,
    request_tab_instruments,
    score_source_fingerprint,
    stored_meter_request,
    stored_short_bars_request,
    stored_tapped_beats_request,
    stored_tempo_request,
    tablature_line,
    score_source_identity,
)
from app.short_bars import measure_beats, shared_length, signature_of
from app.single_line import SINGLE_LINE_NOTE, written_as_one_line
from app.slash_chords import name_basses
from app.song_sections import MIN_BARS_FOR_SECTIONS, find_sections, section_note
from app.written_for import BASS_TAB, WRITABLE_PARTS, WrittenForError, write_for
from app.note_beats import MIN_NOTES
from app.pulse_level import FEWEST_FOR_STRETCHES, SLOWEST_EIGHTHS_BPM
from app.tonal_context import (
    build_tonal_context,
)
from app.tablature import (
    TAB_INSTRUMENT_ORDER,
    TAB_INSTRUMENTS,
    TABLATURE_VERSION,
    TabInstrument,
    TablatureError,
    assign_tablature,
    tuning_that_reaches,
)
from app.transcription_draft import TranscriptionDraftError, load_transcription_draft

SCORE_PIPELINE_VERSION = "score-pipeline-v76"
# So many notes without a place on the strings before another tuning is named.
_MIN_NOTES_FOR_A_TUNING = 3
PRE_DRUM_PIPELINE_VERSIONS = frozenset({"score-pipeline-v1"})
PRE_TABLATURE_PIPELINE_VERSIONS = frozenset({"score-pipeline-v1", "score-pipeline-v2"})
PRE_TONAL_CONTEXT_PIPELINE_VERSIONS = frozenset(
    {"score-pipeline-v1", "score-pipeline-v2", "score-pipeline-v3"}
)
PRE_PARTS_PIPELINE_VERSIONS = PRE_TONAL_CONTEXT_PIPELINE_VERSIONS | {"score-pipeline-v4"}
PRE_BEAT_GRID_PIPELINE_VERSIONS = PRE_PARTS_PIPELINE_VERSIONS | {"score-pipeline-v5"}
PRE_SECTIONS_PIPELINE_VERSIONS = PRE_BEAT_GRID_PIPELINE_VERSIONS | {"score-pipeline-v6"}
PRE_RHYTHM_GRID_PIPELINE_VERSIONS = PRE_SECTIONS_PIPELINE_VERSIONS | {"score-pipeline-v7"}
PRE_HALF_BAR_CHORD_PIPELINE_VERSIONS = PRE_RHYTHM_GRID_PIPELINE_VERSIONS | {"score-pipeline-v8"}
PRE_METER_PIPELINE_VERSIONS = PRE_HALF_BAR_CHORD_PIPELINE_VERSIONS | {"score-pipeline-v9"}
PRE_SIGNATURE_PIPELINE_VERSIONS = PRE_METER_PIPELINE_VERSIONS | {"score-pipeline-v10"}
PRE_SEVENTH_PIPELINE_VERSIONS = PRE_SIGNATURE_PIPELINE_VERSIONS | {"score-pipeline-v11"}
PRE_BASS_FIFTH_PIPELINE_VERSIONS = PRE_SEVENTH_PIPELINE_VERSIONS | {"score-pipeline-v12"}
# 6/8 scores (from v16) could not split a bar on its second dotted quarter before v20.
PRE_COMPOUND_CHORD_PIPELINE_VERSIONS = PRE_BASS_FIFTH_PIPELINE_VERSIONS | {
    f"score-pipeline-v{number}" for number in range(13, 20)
}
# Before v22 a bar changed chord only on its middle, never on another beat.
PRE_BEAT_CHORD_PIPELINE_VERSIONS = PRE_COMPOUND_CHORD_PIPELINE_VERSIONS | {
    "score-pipeline-v20",
    "score-pipeline-v21",
}
# Before v23 a clearly heard note could lose to the usual mode's key signature.
PRE_HEARD_NOTE_SIGNATURE_PIPELINE_VERSIONS = PRE_BEAT_CHORD_PIPELINE_VERSIONS | {"score-pipeline-v22"}
# Before v24 a held note the note model split in two was written as a unison pair.
PRE_JOINED_NOTE_PIPELINE_VERSIONS = PRE_HEARD_NOTE_SIGNATURE_PIPELINE_VERSIONS | {"score-pipeline-v23"}
# Before v25 a kick on beats 1 and 3 alike left beat 1 to chance.
PRE_BAR_START_PIPELINE_VERSIONS = PRE_JOINED_NOTE_PIPELINE_VERSIONS | {"score-pipeline-v24"}
# Before v26 drums were written on eighths only.
PRE_DRUM_SIXTEENTH_PIPELINE_VERSIONS = PRE_BAR_START_PIPELINE_VERSIONS | {"score-pipeline-v25"}
# Before v27 a slow song whose eighths were tracked as beats was written twice as fast.
PRE_BEAT_LEVEL_PIPELINE_VERSIONS = PRE_DRUM_SIXTEENTH_PIPELINE_VERSIONS | {"score-pipeline-v26"}
# Before v32 music without drums had its bar length guessed from the audio alone.
PRE_NOTE_METRE_PIPELINE_VERSIONS = PRE_BEAT_LEVEL_PIPELINE_VERSIONS | {
    f"score-pipeline-v{number}" for number in range(27, 32)
}
# Before v33 a line with only a few sixteenths was written on eighths.
PRE_FEW_SIXTEENTH_PIPELINE_VERSIONS = PRE_NOTE_METRE_PIPELINE_VERSIONS | {"score-pipeline-v32"}
# Before v34 the key signature followed the best-ranked mode, not the notes themselves.
PRE_SIGNATURE_SHARE_PIPELINE_VERSIONS = PRE_FEW_SIXTEENTH_PIPELINE_VERSIONS | {"score-pipeline-v33"}
# Before v35 music without drums was counted straight through, whatever the player did.
# Before v36 a beat that was followed between the notes stayed there.
PRE_FREE_BAR_PIPELINE_VERSIONS = PRE_SIGNATURE_SHARE_PIPELINE_VERSIONS | {"score-pipeline-v34", "score-pipeline-v35"}
# Before v42 the home note came from how long each chord sounds, not from their order.
PRE_HOME_NOTE_PIPELINE_VERSIONS = PRE_FREE_BAR_PIPELINE_VERSIONS | {f"score-pipeline-v{number}" for number in range(36, 42)}
# Before v43 bars around a bar line the musician moved could go back, or change their length.
PRE_MOVED_BAR_PIPELINE_VERSIONS = PRE_HOME_NOTE_PIPELINE_VERSIONS | {"score-pipeline-v42"}
# Before v44 bars of 4/4 with drums were found by rules for a plain beat.
PRE_GROOVE_BAR_PIPELINE_VERSIONS = PRE_MOVED_BAR_PIPELINE_VERSIONS | {"score-pipeline-v43"}
# Before v45 silence before the music could get a bar of its own.
PRE_FIRST_BAR_PIPELINE_VERSIONS = PRE_GROOVE_BAR_PIPELINE_VERSIONS | {"score-pipeline-v44"}
# Before v46 drums that do not mark the bar left its length to how loud the beats are.
PRE_OPEN_METER_PIPELINE_VERSIONS = PRE_FIRST_BAR_PIPELINE_VERSIONS | {"score-pipeline-v45"}
# Before v47 the chords had no say in a key signature that the notes leave open.
PRE_CHORD_SIGNATURE_PIPELINE_VERSIONS = PRE_OPEN_METER_PIPELINE_VERSIONS | {"score-pipeline-v46"}
# Before v48 the tiny gap a player leaves before the next note was written as a rest.
PRE_SHORT_REST_PIPELINE_VERSIONS = PRE_CHORD_SIGNATURE_PIPELINE_VERSIONS | {"score-pipeline-v47"}
# Before the bass under a chord was named after a slash.
PRE_SLASH_CHORD_PIPELINE_VERSIONS = PRE_SHORT_REST_PIPELINE_VERSIONS | {"score-pipeline-v48"}
# Before v54 a note that was heard to end up to a beat before the next one was followed by a rest.
PRE_HELD_NOTE_PIPELINE_VERSIONS = PRE_SLASH_CHORD_PIPELINE_VERSIONS | {f"score-pipeline-v{number}" for number in range(49, 54)}
# Before v55 guitar tablature gave every note a fret, however little time the hand had to get there.
PRE_GUITAR_REACH_PIPELINE_VERSIONS = PRE_HELD_NOTE_PIPELINE_VERSIONS | {"score-pipeline-" + "v54"}
# Before v56 a seventh was named by thresholds set on synthetic tones.
PRE_LEARNED_SEVENTH_PIPELINE_VERSIONS = PRE_GUITAR_REACH_PIPELINE_VERSIONS | {"score-pipeline-" + "v55"}
# Before v57 a note was marked by how loud it was heard, not by how likely it was played.
PRE_DOUBT_PIPELINE_VERSIONS = PRE_LEARNED_SEVENTH_PIPELINE_VERSIONS | {"score-pipeline-" + "v56"}
# Before v58 no chord was called doubtful.
PRE_DOUBTFUL_CHORD_PIPELINE_VERSIONS = PRE_DOUBT_PIPELINE_VERSIONS | {"score-pipeline-" + "v57"}
# Scores from before a voice or a bass was written in sixteenths to keep its quick notes.
PRE_QUICK_NOTES_PIPELINE_VERSIONS = PRE_DOUBTFUL_CHORD_PIPELINE_VERSIONS | {"score-pipeline-" + "v58"}
# Scores from before songs faster than 166 beats per minute could have sixteenths; the tempo leaves room for rounding.
_OLD_FASTEST_SIXTEENTHS_TEMPO = 160
PRE_FAST_SIXTEENTHS_PIPELINE_VERSIONS = PRE_QUICK_NOTES_PIPELINE_VERSIONS | {"score-pipeline-" + "v59"}
# Scores from before every beat was divided as it was played.
PRE_BEAT_RHYTHM_PIPELINE_VERSIONS = PRE_FAST_SIXTEENTHS_PIPELINE_VERSIONS | {"score-pipeline-" + "v60"}
# Scores from before the notes alone could say that the tracker had counted eighths.
PRE_PULSE_LEVEL_PIPELINE_VERSIONS = PRE_BEAT_RHYTHM_PIPELINE_VERSIONS | {"score-pipeline-" + "v61"}
# Before v64 slow songs in four without drums were often written in two.
PRE_BARS_OF_FOUR_PIPELINE_VERSIONS = PRE_PULSE_LEVEL_PIPELINE_VERSIONS | {"score-pipeline-" + "v62", "score-pipeline-" + "v63"}
# Before v65 many slow songs without drums were still written twice as fast, above all with a singer.
PRE_HEARD_PULSES_PIPELINE_VERSIONS = PRE_BARS_OF_FOUR_PIPELINE_VERSIONS | {"score-pipeline-" + "v64"}
# Before v66 the beat of music without drums was followed in the sound, where a singer can lead it astray.
PRE_NOTE_BEATS_PIPELINE_VERSIONS = PRE_HEARD_PULSES_PIPELINE_VERSIONS | {"score-pipeline-" + "v65"}
# Before v67, 6/8 without drums was mostly written in 3/4, and the eighths of a chosen 6/8 were guessed.
PRE_THREE_OR_SIX_PIPELINE_VERSIONS = PRE_NOTE_BEATS_PIPELINE_VERSIONS | {"score-pipeline-" + "v66"}
# Scores in which the quarters of a flowing 6/8 were mostly written in 3/4.
PRE_FLOWING_SIX_PIPELINE_VERSIONS = PRE_THREE_OR_SIX_PIPELINE_VERSIONS | {"score-pipeline-" + "v67", "score-pipeline-" + "v68"}
# Before v70 guitar tablature could put a note on the string on which another one still sounds.
PRE_RINGING_PIPELINE_VERSIONS = PRE_FLOWING_SIX_PIPELINE_VERSIONS | {"score-pipeline-" + "v69"}
# Before v71 a song in 4/4 without drums could not have half a bar, and was off by two beats after one.
PRE_HALF_BARS_PIPELINE_VERSIONS = PRE_RINGING_PIPELINE_VERSIONS | {"score-pipeline-" + "v70"}
# Before v73 a beat that slid to the side in the middle of a song stayed there. That is rare, so older scores are not flagged.
# Before v72 a whole song was laid over one bar to tell beats from eighths, so half a bar in it could hide a slow tempo.
PRE_STRETCHES_PIPELINE_VERSIONS = PRE_HALF_BARS_PIPELINE_VERSIONS | {"score-pipeline-" + "v71"}
_LEAST_BARS_AROUND_A_HALF = 11
# Transcriptions from before each drum was heard on its own (hi-hats under a kick).
PRE_DRUM_VOICES_TRANSCRIPTION_VERSIONS = frozenset(
    {"baseline-pyin-onset-v1", "stem-notes-onset-v2", "stem-notes-onset-v3"}
)
# Transcriptions of stems from before overlapping notes of a legato line were kept.
PRE_LEGATO_TRANSCRIPTION_VERSIONS = PRE_DRUM_VOICES_TRANSCRIPTION_VERSIONS | {
    "stem-notes-onset-v4",
    "stem-notes-onset-v5",
}
# Transcriptions from before a note started where its pitch is struck.
PRE_ATTACK_TRANSCRIPTION_VERSIONS = PRE_LEGATO_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v6"}
# Transcriptions from before a held, wavering note was kept whole.
PRE_HELD_TRANSCRIPTION_VERSIONS = PRE_ATTACK_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v7"}
# Transcriptions of stems from before notes leaking from other instruments were left out.
PRE_LEAK_TRANSCRIPTION_VERSIONS = PRE_HELD_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v8"}
# Transcriptions from before a loud piano or guitar playing alone stopped passing for drums.
PRE_SOLO_DRUM_TRANSCRIPTION_VERSIONS = PRE_LEAK_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v9"}
# Transcriptions of a full mix from before its melody was picked, not taken as the highest note.
PRE_MIX_MELODY_TRANSCRIPTION_VERSIONS = PRE_SOLO_DRUM_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v10"}
# Transcriptions of a full mix from before overtones and echoes were told from played notes.
PRE_ECHO_TRANSCRIPTION_VERSIONS = PRE_MIX_MELODY_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v11"}
# The same for the accompaniment stem.
PRE_STEM_ECHO_TRANSCRIPTION_VERSIONS = PRE_ECHO_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v12"}
# Transcriptions of a full mix from before the tone of a note helped to find the melody.
PRE_TONE_TRANSCRIPTION_VERSIONS = PRE_STEM_ECHO_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v13", "stem-notes-onset-v14"}
# Transcriptions of a full mix from before a repeated bass note was heard as often as it is struck.
PRE_BASS_STRIKE_TRANSCRIPTION_VERSIONS = PRE_TONE_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v15"}
# Transcriptions of a full mix from before covered drums were known by the hits around them.
PRE_DRUM_RHYTHM_TRANSCRIPTION_VERSIONS = PRE_BASS_STRIKE_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v16"}
# Transcriptions from before soft chord notes, all of the tune, the likeliest bass and chords struck in rhythm were heard.
PRE_FULL_LINE_TRANSCRIPTION_VERSIONS = PRE_DRUM_RHYTHM_TRANSCRIPTION_VERSIONS | {
    f"stem-notes-onset-v{number}" for number in range(17, 31)
}
# Transcriptions from before a line could hold more than 2400 notes. Some notes of a score may
# be joined ones, so a line that reached the limit shows a little less.
PRE_ROOM_TRANSCRIPTION_VERSIONS = PRE_FULL_LINE_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v31"}
_OLD_NOTE_LIMIT_SEEN = 2200
# Transcriptions from before a low voice alone was told from a bass.
PRE_LOW_VOICE_TRANSCRIPTION_VERSIONS = PRE_ROOM_TRANSCRIPTION_VERSIONS | {"stem-notes-onset-v32", "stem-notes-onset-v33"}
# Transcriptions from before a band of which little is heard was told from one instrument alone.
PRE_THIN_BAND_TRANSCRIPTION_VERSIONS = PRE_LOW_VOICE_TRANSCRIPTION_VERSIONS | {f"stem-notes-onset-v{number}" for number in range(34, 38)}
_SOURCE_LABELS = {
    "vocals": "vocal-stem line",
    "bass": "bass-stem line",
    "other": "accompaniment-stem line",
    "full_mix": "full-mix melody line",
    "mix_melody": "melody of the full mix",
    "mix_bass": "full-mix lowest line",
    "mix_chords": "rest of the full mix",
}
SCORE_MIDI_EXPORT_VERSION = "smf-type1-parts-v3"
SCORE_MUSICXML_EXPORT_VERSION = "musicxml-3.1-partwise-v5"

_MAX_WARNINGS = 32
_MAX_WARNING_TEXT = 500  # as much as a saved score takes
_KEY_CHANGES_NAMED = 8
_MAX_MEASURE_HARMONY = 16
_MAX_SYMBOL_LENGTH = 64
_DOMINANT_COVERAGE = 0.5
_COMPETING_COVERAGE = 0.25
# A bar with no whole-bar chord may still show two half-bar chords, but each half
# needs a clearer winner than a whole bar does.
_HALF_DOMINANT_COVERAGE = 0.6
_HALF_COMPETING_COVERAGE = 0.2
# Bars of up to this many beats may change chord on any beat; each beat needs
# a clear winner, as each half does.
_MAX_BEAT_CHANGES = 6

ProgressCallback = Callable[[str, str, float], None]


class ScorePipelineError(RuntimeError):
    """Score construction failed with a musician-safe message."""


@dataclass(frozen=True, slots=True)
class ScorePipelineResult:
    artifact_file_name: str
    created_at: str
    source_fingerprint: str
    pipeline_version: str
    measure_count: int
    note_count: int
    chord_symbol_count: int
    warning_count: int
    payload: dict[str, Any]


_LOGGER = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check_notes_on_their_grids(
    measures: Sequence[Mapping[str, Any]], grids: Sequence[Mapping[str, Any]]
) -> None:
    """Refuse to save a prediction whose notes are off their line's grid."""
    unit_for_kind = {grid["sourceKind"]: grid["unitBeats"] for grid in grids}
    triplets_for_kind = {grid["sourceKind"]: grid.get("tripletBeats", 0) for grid in grids}
    for measure in measures:
        for note in measure["notes"]:
            kind = note.get("sourceKind", "unassigned")
            unit = unit_for_kind.get(kind)
            if unit is None:
                raise ScorePipelineError("A note's source line has no rhythm grid.")
            for key in ("quantizedBeat", "quantizedEndBeat"):
                # A line with triplet beats may also place notes on thirds.
                if triplets_for_kind[kind] and is_triplet_position(float(note[key])):
                    continue
                steps = float(note[key]) / unit
                if abs(steps - round(steps)) > 1e-9:
                    raise ScorePipelineError("A note does not sit on its line's rhythm grid.")


def rhythm_grid_note(grids: Sequence[Mapping[str, Any]]) -> str:
    """Describe each line's quantization grid in musician-facing words."""
    if not grids:
        return "Quantized from raw pitched events; no notes were available."
    sixteenth = [
        _SOURCE_LABELS.get(grid["sourceKind"], "unlabelled line")
        for grid in grids
        if grid["unit"] == "sixteenth"
    ]
    if not sixteenth:
        return "Quantized from raw pitched events to an eighth-note grid."
    if len(sixteenth) == len(grids):
        return (
            "Quantized from raw pitched events to a sixteenth-note grid, "
            "which the note onsets support."
        )
    return (
        "Quantized from raw pitched events to a sixteenth-note grid for the "
        + ", ".join(sorted(sixteenth))
        + ", where the note onsets support it, and an eighth-note grid elsewhere."
    )


def score_outdated_reason(record: Mapping[str, Any]) -> str | None:
    """Return why a saved score predates a layer this recording would get.

    ``drum-notation``: a ``score-pipeline-v1`` score of a recording whose
    transcription holds percussion events. ``tablature``: a score from before
    tablature for a recording with separated stems, where the default bass
    tablature applies. ``tonal-context``: a score with notes from before the
    modal tonal context. ``parts``: a score with notes from before instrument
    parts by source line. ``beat-grid``: bars from before beat-following bar
    lines. ``sections``: a score from before song sections. ``rhythm-grid``: a
    score with notes from before evidence-gated sixteenth-note grids.
    ``half-bar-chords``: a score of a recording with completed harmony from
    before half-bar chord changes. ``meter``: bars from before the drums and
    bass could set the meter. ``key-signature``: a score with notes from before
    a key signature could be written when only the tonal centre was uncertain.
    ``seventh-chords``: a score with chord symbols from before seventh chords
    could be heard. ``bass-fifth``: a score with chord symbols from before a
    bass line moving to the chord's fifth stopped reading as a chord change.
    ``compound-chords``: a 6/8 score of a recording with completed harmony from
    before a 6/8 bar could change chord on its second dotted quarter.
    ``beat-chords``: a score of a recording with completed harmony from before
    a bar could change chord on any beat. ``key-signature-notes``: a score
    with notes from before the key signature followed a clearly heard note
    that the usual mode lacks. ``joined-notes``: a score with notes from before
    a held note split in two by the note model was written as one note.
    ``bar-start``: a score with notes from before harmony changes helped find
    beat 1.
    ``drum-voices``: a score of a transcription with drum hits from before each
    drum was heard on its own. ``drum-sixteenths``: a score with drum hits from
    before drums could be written on sixteenths. ``beat-level``: a score with
    notes whose tracked tempo may have counted eighths as beats, with drums or, until later, without. ``legato-lines``: a
    score with notes of separated stems from before a note could be lost when
    the one before it still rang. ``note-attacks``: a score with notes from
    before each started where its pitch is struck. ``held-notes``: a score with
    notes from before a held, wavering note was kept whole. ``leaked-notes``: a
    score of separated stems from before notes leaking from other instruments
    were left out. ``note-metre``: a score with notes of a recording without
    drums from before the notes could set the beats per bar and the beat. ``few-sixteenths``: a score with notes from
    before a line with only a few sixteenths could show them.
    ``signature-share``: a score with notes from before the key signature that holds
    most of the notes was written. ``struck-notes``: a score with drum hits from before
    loud piano and guitar notes stopped being heard as drums. ``mix-melody``: a score with notes of a full mix from
    before its melody was picked and not always its highest note.
    ``free-bars``: a score with notes of a recording without drums from before its
    bars could follow a player who stretches time or move off the off-beats, its beat was followed on its notes, or half
    a bar could be found in 4/4.
    ``echo-notes``: a score with chord notes from before overtones and echoes of other
    notes were left out, first of a full mix, then of the accompaniment stem.
    ``melody-tone``: a score with notes of a full mix from before the tone of its notes
    helped to find the melody. ``bass-strikes``: the same from before a repeated bass
    note was written as often as it is struck. ``home-note``: a score with chord symbols
    from before the order of the chords said which note of the key is home. ``drum-rhythm``:
    a score with drum hits of a full mix from before kicks and hi-hats that other
    instruments cover were known by the hits around them. ``moved-bars``: a score
    of a recording without drums whose bar lines the musician moved, from before all bars
    moved with them. ``groove-bars``: a score in 4/4 with drums from before its tempo and
    bars held when the drums play more than a plain beat. ``first-bar``: a score of more
    than one bar from before silence at the start stopped getting a bar. ``open-meter``: a score
    with drums from before the notes could say how many beats a bar has where the drums do
    not. ``chord-signature``: a score with chord symbols from before the chords could choose
    between key signatures that the notes leave open. ``short-rests``: a score with notes from
    before a short gap between two notes of a line stopped being written as a rest.
    ``guitar-reach``: a score with guitar tablature from before the time the hand has for a leap counted.
    ``learned-sevenths``: a score with chord symbols from before their sevenths were learned from songs.
    ``slash-chords``: a score with chord symbols from before they named a bass that is not the root.
    ``full-lines``: a score with notes from before soft chord notes, more of the melody, a truer bass and
    chords struck in rhythm were heard. ``note-limit``: a score with thousands of notes from before
    a line could hold more than 2400. ``doubtful-notes``: a score with notes from before the marked ones were
    those that may not have been played, and not all that were heard faintly. ``doubtful-chords``: a score with
    chord symbols from before the unsure ones were marked and came with what else they could be.
    ``quick-notes``: a score with notes from before a line in eighths went over to sixteenths rather than leave out
    notes played quicker than that. ``fast-sixteenths``: a score of a song at more than 160 beats
    per minute from before such songs could have sixteenths. ``beat-rhythm``: a score with notes from
    before every beat was divided as it was played. ``low-voice``: a score with notes only,
    neither drums nor chord symbols, from before a low voice alone was told from a bass.
    ``band-as-line``: a score with notes and drums but no chord symbols, from before a band
    of which little is heard was told from one instrument alone. ``ringing-notes``: a score with guitar
    tablature from before it kept a string free on which a note still sounds.
    Such scores stay readable and downloadable.
    """
    version = record.get("score_version")
    count = record.get("percussion_event_count")
    if (
        version in PRE_DRUM_PIPELINE_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count > 0
    ):
        return "drum-notation"
    if version in PRE_TABLATURE_PIPELINE_VERSIONS and record.get("separation_status") == "completed":
        return "tablature"
    notes = record.get("score_note_count")
    if (
        version in PRE_TONAL_CONTEXT_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "tonal-context"
    if (
        version in PRE_PARTS_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "parts"
    measures = record.get("score_measure_count")
    if (
        version in PRE_BEAT_GRID_PIPELINE_VERSIONS
        and isinstance(measures, int)
        and not isinstance(measures, bool)
        and measures > 1
    ):
        return "beat-grid"
    if (
        version in PRE_SECTIONS_PIPELINE_VERSIONS
        and isinstance(measures, int)
        and not isinstance(measures, bool)
        and measures >= MIN_BARS_FOR_SECTIONS
    ):
        return "sections"
    if (
        version in PRE_RHYTHM_GRID_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "rhythm-grid"
    if version in PRE_HALF_BAR_CHORD_PIPELINE_VERSIONS and record.get("harmony_status") == "completed":
        return "half-bar-chords"
    if (
        version in PRE_METER_PIPELINE_VERSIONS
        and isinstance(measures, int)
        and not isinstance(measures, bool)
        and measures > 1
    ):
        return "meter"
    if version in PRE_SIGNATURE_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "key-signature"
    chords = record.get("score_chord_symbol_count")
    if (
        version in PRE_SEVENTH_PIPELINE_VERSIONS
        and isinstance(chords, int)
        and not isinstance(chords, bool)
        and chords > 0
    ):
        return "seventh-chords"
    if (
        version in PRE_BASS_FIFTH_PIPELINE_VERSIONS
        and isinstance(chords, int)
        and not isinstance(chords, bool)
        and chords > 0
    ):
        return "bass-fifth"
    if (
        version in PRE_COMPOUND_CHORD_PIPELINE_VERSIONS
        and record.get("score_time_signature") == "6/8"
        and record.get("harmony_status") == "completed"
    ):
        return "compound-chords"
    if version in PRE_BEAT_CHORD_PIPELINE_VERSIONS and record.get("harmony_status") == "completed":
        return "beat-chords"
    if (
        version in PRE_HEARD_NOTE_SIGNATURE_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "key-signature-notes"
    if (
        version in PRE_JOINED_NOTE_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "joined-notes"
    if (
        version in PRE_BAR_START_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "bar-start"
    if (
        record.get("transcription_version") in PRE_DRUM_VOICES_TRANSCRIPTION_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count > 0
    ):
        return "drum-voices"
    if (
        version in PRE_DRUM_SIXTEENTH_PIPELINE_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count > 0
    ):
        return "drum-sixteenths"
    tempo = record.get("tempo_bpm")
    # A tempo the musician set or tapped stays as it is.
    tempo_is_chosen = stored_tempo_request(record) is not None or stored_tapped_beats_request(record) is not None
    if (
        version in PRE_BEAT_LEVEL_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
        and isinstance(tempo, (int, float))
        and tempo >= MIN_HALVED_BPM
        and not tempo_is_chosen
    ):
        return "beat-level"
    if (
        record.get("transcription_version") in PRE_LEGATO_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") == "completed"
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "legato-lines"
    if (
        record.get("transcription_version") in PRE_ATTACK_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "note-attacks"
    if (
        record.get("transcription_version") in PRE_HELD_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "held-notes"
    if (
        record.get("transcription_version") in PRE_LEAK_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") == "completed"
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "leaked-notes"
    if (
        record.get("transcription_version") in PRE_SOLO_DRUM_TRANSCRIPTION_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count > 0
    ):
        return "struck-notes"
    if (
        record.get("transcription_version") in PRE_MIX_MELODY_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") != "completed"
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "mix-melody"
    if (
        version in PRE_NOTE_METRE_PIPELINE_VERSIONS
        and stored_meter_request(record) is None
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count < MIN_DRUM_HITS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
        and isinstance(measures, int)
        and not isinstance(measures, bool)
        and measures > 1
    ):
        return "note-metre"
    if (
        version in PRE_FREE_BAR_PIPELINE_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count < MIN_DRUM_HITS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
        and isinstance(measures, int)
        and not isinstance(measures, bool)
        and measures > 1
    ):
        return "free-bars"
    if (
        version in PRE_FEW_SIXTEENTH_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "few-sixteenths"
    if (
        version in PRE_SIGNATURE_SHARE_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "signature-share"
    if (
        record.get("transcription_version")
        in (PRE_STEM_ECHO_TRANSCRIPTION_VERSIONS if record.get("separation_status") == "completed" else PRE_ECHO_TRANSCRIPTION_VERSIONS)
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "echo-notes"
    if (
        record.get("transcription_version") in PRE_TONE_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") != "completed"
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "melody-tone"
    if (
        record.get("transcription_version") in PRE_BASS_STRIKE_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") != "completed"
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "bass-strikes"
    chords = record.get("score_chord_symbol_count")
    if version in PRE_HOME_NOTE_PIPELINE_VERSIONS and isinstance(chords, int) and not isinstance(chords, bool) and chords > 0:
        return "home-note"
    if (
        record.get("transcription_version") in PRE_DRUM_RHYTHM_TRANSCRIPTION_VERSIONS
        and record.get("separation_status") != "completed"
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count > 0
    ):
        return "drum-rhythm"
    if (
        record.get("transcription_version") in PRE_FULL_LINE_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes > 0
    ):
        return "full-lines"
    if (
        version in PRE_MOVED_BAR_PIPELINE_VERSIONS
        and record.get("score_bar_line_request") is not None
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count < MIN_DRUM_HITS
    ):
        return "moved-bars"
    if (
        version in PRE_GROOVE_BAR_PIPELINE_VERSIONS
        and record.get("score_time_signature") == "4/4"
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count >= MIN_DRUM_HITS
    ):
        return "groove-bars"
    if version in PRE_FIRST_BAR_PIPELINE_VERSIONS and isinstance(measures, int) and not isinstance(measures, bool) and measures > 1:
        return "first-bar"
    if (
        version in PRE_OPEN_METER_PIPELINE_VERSIONS
        and isinstance(count, int)
        and not isinstance(count, bool)
        and count >= MIN_DRUM_HITS
    ):
        return "open-meter"
    if version in PRE_CHORD_SIGNATURE_PIPELINE_VERSIONS and isinstance(chords, int) and not isinstance(chords, bool) and chords > 0:
        return "chord-signature"
    if version in PRE_SHORT_REST_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "short-rests"
    if version in PRE_SLASH_CHORD_PIPELINE_VERSIONS and isinstance(chords, int) and not isinstance(chords, bool) and chords > 0:
        return "slash-chords"
    if version in PRE_HELD_NOTE_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "short-rests"
    if version in PRE_GUITAR_REACH_PIPELINE_VERSIONS and effective_tablature_request(record)[0]["guitar"]:
        return "guitar-reach"
    if version in PRE_LEARNED_SEVENTH_PIPELINE_VERSIONS and isinstance(chords, int) and not isinstance(chords, bool) and chords > 0:
        return "learned-sevenths"
    if (
        record.get("transcription_version") in PRE_ROOM_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and not isinstance(notes, bool)
        and notes >= _OLD_NOTE_LIMIT_SEEN
    ):
        return "note-limit"
    if version in PRE_DOUBT_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "doubtful-notes"
    if version in PRE_DOUBTFUL_CHORD_PIPELINE_VERSIONS and isinstance(chords, int) and not isinstance(chords, bool) and chords > 0:
        return "doubtful-chords"
    if version in PRE_QUICK_NOTES_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "quick-notes"
    if (
        version in PRE_FAST_SIXTEENTHS_PIPELINE_VERSIONS
        and isinstance(tempo, (int, float))
        and tempo > _OLD_FASTEST_SIXTEENTHS_TEMPO
        and any(isinstance(number, int) and not isinstance(number, bool) and number > 0 for number in (notes, count))
    ):
        return "fast-sixteenths"
    if version in PRE_BEAT_RHYTHM_PIPELINE_VERSIONS and isinstance(notes, int) and not isinstance(notes, bool) and notes > 0:
        return "beat-rhythm"
    if (
        # A voice alone has notes, but neither drums nor chord symbols.
        record.get("transcription_version") in PRE_LOW_VOICE_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and notes > 0
        and count == 0
        and chords == 0
        and record.get("separation_status") != "completed"
    ):
        return "low-voice"
    if (
        # A band taken for one instrument has drums, but no chord symbols.
        record.get("transcription_version") in PRE_THIN_BAND_TRANSCRIPTION_VERSIONS
        and isinstance(notes, int)
        and notes > 0
        and isinstance(count, int)
        and count > 0
        and chords == 0
        and record.get("separation_status") != "completed"
    ):
        return "band-as-line"
    if (
        version in PRE_HEARD_PULSES_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and notes > 0
        and count == 0
        and isinstance(tempo, (int, float))
        and tempo >= SLOWEST_EIGHTHS_BPM
        and not tempo_is_chosen
    ):
        return "beat-level"
    if (
        version in PRE_BARS_OF_FOUR_PIPELINE_VERSIONS
        and record.get("score_time_signature") == "2/4"
        and stored_meter_request(record) is None
        and isinstance(notes, int)
        and notes > 0
        and count == 0
    ):
        return "note-metre"
    if (
        version in PRE_NOTE_BEATS_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and notes >= MIN_NOTES
        and isinstance(count, int)
        and count < MIN_DRUM_HITS
        and stored_tapped_beats_request(record) is None
        and stored_meter_request(record) not in COMPOUND_METER_REQUESTS
        # A tune alone, without chords, had its beat from its notes before.
        and isinstance(chords, int)
        and chords > 0
    ):
        return "free-bars"
    asked = stored_meter_request(record)
    if (
        version in PRE_FLOWING_SIX_PIPELINE_VERSIONS
        and isinstance(notes, int)
        and notes >= MIN_NOTES
        and isinstance(count, int)
        and count < MIN_DRUM_HITS
        and stored_tapped_beats_request(record) is None
        and (
            asked is None and record.get("score_time_signature") == "3/4"
            or version in PRE_THREE_OR_SIX_PIPELINE_VERSIONS
            and (asked in COMPOUND_METER_REQUESTS or asked is None and record.get("score_time_signature") == "6/8")
        )
        and isinstance(chords, int)
        and chords > 0
    ):
        return "note-metre"
    if version in PRE_RINGING_PIPELINE_VERSIONS and effective_tablature_request(record)[0]["guitar"]:
        return "ringing-notes"
    if (
        version in PRE_HALF_BARS_PIPELINE_VERSIONS
        and record.get("score_time_signature") == "4/4"
        and isinstance(notes, int)
        and notes >= MIN_NOTES
        and isinstance(measures, int)
        and measures >= _LEAST_BARS_AROUND_A_HALF
        and isinstance(count, int)
        and count < MIN_DRUM_HITS
        and stored_tapped_beats_request(record) is None
        and stored_short_bars_request(record) is None
    ):
        return "free-bars"
    if (
        version in PRE_STRETCHES_PIPELINE_VERSIONS
        and record.get("score_time_signature") in {"4/4", "2/4"}
        and isinstance(notes, int)
        and notes >= MIN_NOTES
        and isinstance(measures, int)
        and measures * int(record["score_time_signature"][0]) >= FEWEST_FOR_STRETCHES
        and isinstance(tempo, (int, float))
        and tempo >= SLOWEST_EIGHTHS_BPM
        and not tempo_is_chosen
    ):
        return "beat-level"
    return None


def score_time_signature(document: Mapping[str, Any]) -> str | None:
    """The time signature a score document is written in, such as ``"6/8"``, or ``None``."""
    timing = document.get("timing") if isinstance(document, Mapping) else None
    if not isinstance(timing, Mapping):
        return None
    meter = timing.get("beatsPerMeasure")
    if isinstance(meter, bool) or not isinstance(meter, int) or not 1 <= meter <= 12:
        return None
    if timing.get("compound") is True and meter in (3, 6):
        return f"{meter * 2}/8"
    try:
        shorter = shared_length(document.get("measures") or (), meter)
    except (AttributeError, TypeError, ValueError):
        return None
    return f"{meter}/4" if shorter is None else "{}/{}".format(*signature_of(shorter))


def score_beat_tempo(document: Mapping[str, Any]) -> float | None:
    """How many beats per minute a score asks a musician to count, or ``None``.

    In 6/8 and 12/8 the beat is a dotted quarter. The value is not rounded to what a page shows: rounded
    twice, 62.48 became 62.5 and then 63 beside a score that says 62.
    """
    timing = document.get("timing") if isinstance(document, Mapping) else None
    tempo = timing.get("tempoBpm") if isinstance(timing, Mapping) else None
    if isinstance(tempo, bool) or not isinstance(tempo, (int, float)) or not 1 <= tempo <= 1000:
        return None
    dotted = timing.get("compound") is True and timing.get("beatsPerMeasure") in (3, 6)
    return round(tempo / 1.5 if dotted else float(tempo), 6)


def score_export_document(document: Mapping[str, Any]) -> dict[str, Any]:
    """Return the builder-shaped document the MIDI/MusicXML exporters accept."""
    timing = document["timing"]
    return {
        "schemaVersion": SCORE_SCHEMA_VERSION,
        "tempoBpm": timing["tempoBpm"],
        "beatsPerMeasure": timing["beatsPerMeasure"],
        "divisions": timing["divisions"],
        "measureCount": len(document["measures"]),
        "measures": document["measures"],
        "keySignature": (document.get("tonality") or {}).get("keySignature"),
        **({"keyChanges": changes} if (changes := (document.get("tonality") or {}).get("keyChanges")) else {}),
        **({"scoreParts": document["scoreParts"]} if "scoreParts" in document else {}),
        **({"sections": document["sections"]} if document.get("sections") else {}),
        **({"swing": timing["swing"]} if timing.get("swing") else {}),
        **({"compound": True} if timing.get("compound") else {}),
        **({"tabTunings": tunings} if (tunings := _saved_tab_tunings(document)) else {}),
        **({"tabCapo": capo} if (capo := _saved_tab_request_part(document, "capo")) else {}),
    }


def part_for_instrument(document: Mapping[str, Any], part_id: str, instrument_id: str) -> dict[str, Any]:
    """A saved score's export document with one line, written for an instrument; see :mod:`app.written_for`."""
    if part_id not in WRITABLE_PARTS or "scoreParts" not in document:
        raise WrittenForError("That line cannot be written for that instrument.")
    notes = [
        note for measure in document["measures"] for note in measure["notes"]
        if ((note.get("tab") or {}).get("instrument") == "bass" if part_id == BASS_TAB
            else note.get("tab") is None and part_of_source(note.get("sourceKind")) == part_id)
    ]
    return write_for(score_export_document(document), notes, instrument_id, part_id=BASS_TAB if part_id == BASS_TAB else None)


def better_tuning(
    measures: Sequence[Mapping[str, Any]], item: Mapping[str, Any], instrument: TabInstrument
) -> tuple[str, int] | None:
    """The tuning in which notes without a place would have one, by name, and how many still would not.

    A stray note or two is more likely misheard than a sign of another tuning,
    and a tuning that leaves most of them without a place is no help.
    """
    played = [
        note["midiNote"]
        for measure in measures
        for note in measure["notes"]
        if note["tab"] and note["tab"]["instrument"] == item["instrument"]
    ]
    found = tuning_that_reaches(played, instrument)
    if found is None:
        return None
    name, reached = found
    left = len(played) - reached
    if item["outOfRangeCount"] - left < max(_MIN_NOTES_FOR_A_TUNING, item["outOfRangeCount"] / 2):
        return None
    return name, left


def _other_tuning_note(measures: Sequence[Mapping[str, Any]], item: Mapping[str, Any], instrument: TabInstrument) -> str:
    """Names that tuning in a sentence, or says nothing."""
    found = better_tuning(measures, item, instrument)
    if found is None:
        return ""
    name, left = found
    no_capo = " and no capo" if instrument.capo else ""
    outcome = "all of them would have one" if not left else f"only {left} would have none"
    yours = "has these strings" if "-string" in name and not name.startswith("Standard") else "is tuned that way"
    return f" In {name}{no_capo} {outcome}; choose it under Tablature if your {item['label'].lower()} {yours}."


def _tuning_phrase(tab_instruments: Sequence[Mapping[str, Any]]) -> str:
    """"standard tuning", or each instrument's chosen tuning by name."""
    names = [
        f"{item['label'].lower()} {item['tuningName']}"
        for item in tab_instruments
        if not item["tuningName"].startswith("Standard") or ", capo " in item["tuningName"]
    ]
    return "standard tuning" if not names else " and ".join(names)


def _saved_tab_tunings(document: Mapping[str, Any]) -> dict[str, str] | None:
    """The non-standard tunings a saved score's tablature was fingered in."""
    return _saved_tab_request_part(document, "tunings")


def _saved_tab_request_part(document: Mapping[str, Any], key: str) -> dict[str, Any] | None:
    """One optional part (``tunings`` or ``capo``) of a saved score's tablature request."""
    tablature = document.get("tablature")
    request = tablature.get("request") if isinstance(tablature, Mapping) else None
    part = request.get(key) if isinstance(request, Mapping) else None
    return dict(part) if isinstance(part, Mapping) and part else None


def _load_matching_harmony(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    identity: Mapping[str, Any],
    raw_transcription: Mapping[str, Any],
) -> tuple[list[dict[str, Any]] | None, str]:
    """Return harmony segments that match current evidence, or an omission note."""
    layer = identity.get("harmony")
    if layer is None:
        return None, (
            "The chords were not finished when this score was written, so it has no chord symbols; "
            "draft it again to add them."
        )
    try:
        artifact = load_harmony_artifact(
            job_id, settings, artifact_file_name=layer["fileName"]
        )
    except HarmonyArtifactError:
        return None, (
            "The saved chords could not be read, so this score has no chord symbols; draft it again."
        )
    if artifact is None:
        return None, "The saved chords are missing, so this score has no chord symbols; draft it again."
    source_transcription = artifact.get("sourceTranscription") or {}
    source_analysis = artifact.get("sourceAnalysis") or {}
    if (
        artifact.get("harmonyVersion") != layer["version"]
        or artifact.get("createdAt") != layer["createdAt"]
        or source_transcription.get("transcriptionVersion")
        != record.get("transcription_version")
        or record.get("harmony_source_transcription_version")
        != record.get("transcription_version")
        or record.get("harmony_source_transcribed_at") != record.get("transcribed_at")
        or source_analysis.get("analysisVersion") != record.get("analysis_version")
        or not harmony_raw_evidence_matches(
            artifact.get("rawEvidence"),
            harmony_raw_evidence(raw_transcription),
            allow_legacy_missing_warnings=layer["fileName"] == HARMONY_ARTIFACT_RELATIVE_PATH,
        )
    ):
        return None, (
            "The saved chords belong to an earlier transcription, so this score has no chord symbols; "
            "draft it again to hear them anew."
        )
    return list(artifact.get("segments") or []), "Chord symbols come from the notes of the transcription."


def _load_audio_chord_segments(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    identity: Mapping[str, Any],
) -> tuple[list[dict[str, Any]] | None, str | None]:
    """Chords heard in the audio for the identity's harmony result, if any.

    Returns segments in the shape :func:`_map_harmony` reads, plus the layer
    note, or ``(None, None)`` when no matching audio chords were saved.
    """
    layer = identity.get("harmony")
    if layer is None:
        return None, None
    try:
        artifact = load_audio_chords_artifact(settings, job_id, layer["createdAt"])
    except AudioChordsError:
        return None, None
    if artifact is None or artifact["analysisVersion"] != record.get("analysis_version"):
        return None, None
    segments = [
        {
            "id": segment["id"],
            "rawStartSeconds": segment["startSeconds"],
            "rawEndSeconds": segment["endSeconds"],
            "unresolved": segment["symbol"] is None,
            "primaryCandidate": (
                None
                if segment["symbol"] is None
                else {"symbol": segment["symbol"], "confidence": segment["confidence"]}
            ),
            "others": [other["symbol"] for other in segment.get("others", ())],
        }
        for segment in artifact["segments"]
    ]
    heard_from = {
        "stems+mix": "the separated accompaniment and bass, with the full mix where they fall quiet",
        "stems": "the separated accompaniment and bass",
        "mix": "the full mix",
    }[artifact["source"]]
    return segments, (
        f"Chord symbols were heard in the audio ({heard_from}) on each beat: major, "
        "minor, or no chord, with a 7, maj7 or m7 only where the separated accompaniment "
        "clearly sounds the seventh. A bass after a slash is the one written in the bass line. "
        "Suspensions and extensions are not claimed, and chords in passages without accompaniment "
        "are implied and less certain."
    )


def _load_interpretation(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    identity: Mapping[str, Any],
) -> tuple[Mapping[str, Any] | None, str | None]:
    """Load the identity's interpretation draft once, or return why it is absent.

    The reason is one of ``incomplete``, ``invalid``, ``unavailable`` or
    ``mismatch``; layer-specific notes are worded by the caller.
    """
    layer = identity.get("interpretation")
    if layer is None:
        return None, "incomplete"
    try:
        draft = load_transcription_draft(job_id, settings)
    except (TranscriptionDraftError, OSError, RuntimeError):
        return None, "invalid"
    if draft is None:
        return None, "unavailable"
    source = draft.get("sourceTranscription") or {}
    if (
        draft.get("draftVersion") != layer["version"]
        or draft.get("createdAt") != layer["createdAt"]
        or source.get("transcriptionVersion") != record.get("transcription_version")
    ):
        return None, "mismatch"
    return draft, None


def _load_matching_parts(
    draft: Mapping[str, Any] | None,
    reason: str | None,
    raw_events: Mapping[str, Mapping[str, Any]],
) -> tuple[dict[str, Any] | None, str]:
    """Return interpretation parts and raw-event assignments, or an omission note."""
    if reason == "incomplete":
        return None, (
            "The parts were not named when this score was written, so its notes carry no part names."
        )
    if reason == "invalid":
        return None, (
            "The saved part names could not be read, so the notes carry none."
        )
    if reason == "unavailable":
        return None, "The saved part names are missing, so the notes carry none."
    mismatch_note = (
        "The saved part names belong to an earlier transcription, so the notes carry none; "
        "draft the score again to name them."
    )
    if draft is None:
        return None, mismatch_note
    source = draft.get("sourceTranscription") or {}
    indexed = {
        item["id"]: item
        for item in source.get("sourceEventIndex", ())
        if item.get("eventType") == "pitched"
    }
    if any(
        event_id not in raw_events
        or not math.isclose(
            float(item["rawStartSeconds"]),
            float(raw_events[event_id]["startSeconds"]),
            abs_tol=1e-6,
        )
        for event_id, item in indexed.items()
    ):
        return None, mismatch_note
    parts = {part["id"]: part for part in draft.get("parts", ())}
    assignments: dict[str, set[str]] = {}
    for item in draft.get("pitchedItems", ()):
        part_id = item.get("partId")
        if item.get("interpretationType") != "note" or part_id not in parts:
            continue
        for event_id in item.get("sourceEventIds", ()):
            assignments.setdefault(event_id, set()).add(part_id)
    return {"parts": parts, "assignments": assignments}, (
        "Part labels come from the editable interpretation; MIDI and MusicXML "
        "parts follow the source lines the notes were transcribed from, not these labels."
    )


def _raw_percussion_hits(raw_percussion: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Map raw hits through the documented broad-voice table."""
    hits = []
    for event in raw_percussion:
        for hit_index, hit in enumerate(event["hits"]):
            voice, resolved = broad_voice_for_hit(hit["kind"], float(hit["confidence"]))
            hits.append(
                {
                    "eventId": event["id"],
                    "hitIndex": hit_index,
                    "sourceKind": event["sourceKind"],
                    "rawKind": hit["kind"],
                    "broadVoice": voice,
                    "resolved": resolved,
                    "timeSeconds": event["timeSeconds"],
                    "strength": event["strength"],
                    "confidence": hit["confidence"],
                }
            )
    return hits


def _interpreted_percussion_hits(
    draft: Mapping[str, Any],
    raw_percussion: list[Mapping[str, Any]],
) -> list[dict[str, Any]] | None:
    """Return hits voiced by the interpretation, or ``None`` on any mismatch.

    Every raw hit must appear exactly once with the same kind and confidence,
    and every interpreted voice must be a known broad voice. Partial matches
    are rejected instead of being combined with raw evidence.
    """
    raw_by_id = {event["id"]: event for event in raw_percussion}
    source = draft.get("sourceTranscription") or {}
    indexed = {
        item["id"]: item
        for item in source.get("sourceEventIndex", ())
        if item.get("eventType") == "percussion"
    }
    if set(indexed) != set(raw_by_id) or any(
        not math.isclose(
            float(item["rawStartSeconds"]),
            float(raw_by_id[event_id]["timeSeconds"]),
            abs_tol=1e-6,
        )
        for event_id, item in indexed.items()
    ):
        return None
    hits: dict[tuple[str, int], dict[str, Any]] = {}
    for item in draft.get("percussionItems", ()):
        event_ids = item.get("sourceEventIds") or []
        if len(event_ids) != 1 or event_ids[0] not in raw_by_id:
            return None
        event = raw_by_id[event_ids[0]]
        placement = item.get("placementStatus")
        for hit in item.get("hits", ()):
            hit_index = hit.get("sourceHitIndex")
            if (
                not isinstance(hit_index, int)
                or not 0 <= hit_index < len(event["hits"])
                or (event["id"], hit_index) in hits
            ):
                return None
            raw_hit = event["hits"][hit_index]
            voice = hit.get("broadVoice")
            if (
                voice not in HEARD_PERCUSSION
                or hit.get("rawKind") != raw_hit["kind"]
                or not math.isclose(
                    float(hit.get("confidence", -1.0)),
                    float(raw_hit["confidence"]),
                    abs_tol=1e-6,
                )
            ):
                return None
            hits[(event["id"], hit_index)] = {
                "eventId": event["id"],
                "hitIndex": hit_index,
                "sourceKind": event["sourceKind"],
                "rawKind": raw_hit["kind"],
                "broadVoice": voice,
                "resolved": voice != "unresolved_percussion",
                "timeSeconds": event["timeSeconds"],
                "strength": event["strength"],
                "confidence": raw_hit["confidence"],
                "interpretationPlacement": (
                    placement if placement in {"placed", "unassigned"} else None
                ),
            }
    expected = {
        (event["id"], index)
        for event in raw_percussion
        for index in range(len(event["hits"]))
    }
    if set(hits) != expected:
        return None
    return [hits[key] for key in sorted(hits)]


def _percussion_inputs(
    draft: Mapping[str, Any] | None,
    reason: str | None,
    raw_percussion: list[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], str, str]:
    """Return ``(hits, voice source, layer note)`` for the percussion part."""
    if not raw_percussion:
        return [], "none", "No percussion events were transcribed, so no drum part is written."
    table_note = (
        "Drum voices use the documented raw hit-kind table: broad voices only, "
        "with unresolved hits kept in their own lane."
    )
    if draft is None:
        if reason == "mismatch":
            table_note = (
                "Saved editable interpretation does not match the current transcription, "
                "so it was not used. " + table_note
            )
        return _raw_percussion_hits(raw_percussion), "raw-hit-kinds", table_note
    interpreted = _interpreted_percussion_hits(draft, raw_percussion)
    if interpreted is None:
        return _raw_percussion_hits(raw_percussion), "raw-hit-kinds", (
            "Saved editable interpretation does not match the current percussion "
            "evidence, so it was not used. " + table_note
            + " Re-run interpretation, then rebuild the score."
        )
    return interpreted, "interpretation", (
        "Drum voices come from the editable interpretation's broad voices; "
        "specific kit pieces are not claimed."
    )


def _map_harmony(
    measures: list[dict[str, Any]],
    segments: list[dict[str, Any]],
    *,
    seconds_per_beat: float,
    beats_per_measure: int,
    compound: bool = False,
) -> dict[str, int]:
    stats = {"windows": 0, "unresolved": 0, "ambiguous": 0, "beyond": 0, "truncated": 0, "split": 0}
    # Bars may follow tracked beats, so each bar has its own length;
    # ``seconds_per_beat`` is only the fallback for a bar without a duration.
    notated_end = measures[-1]["endSeconds"] if measures else 0.0
    ordered = sorted(
        segments,
        key=lambda item: (float(item["rawStartSeconds"]), str(item["id"])),
    )
    for segment in ordered:
        if float(segment["rawStartSeconds"]) >= notated_end:
            stats["beyond"] += 1
            continue
        stats["windows"] += 1
        if segment.get("unresolved") or _segment_symbol(segment) is None:
            stats["unresolved"] += 1
    # Sweep measures in time order, keeping only windows that can still
    # overlap, so the work is proportional to measures plus overlaps.
    active: list[dict[str, Any]] = []
    next_index = 0
    for measure in measures:
        measure_start = measure["startSeconds"]
        measure_end = measure["endSeconds"]
        while (
            next_index < len(ordered)
            and float(ordered[next_index]["rawStartSeconds"]) < measure_end
        ):
            active.append(ordered[next_index])
            next_index += 1
        active = [
            segment for segment in active
            if float(segment["rawEndSeconds"]) > measure_start
        ]
        coverage: dict[str, float] = {}
        entries = []
        bar_beats = measure_beats(measure, beats_per_measure)
        bar_beat_seconds = (measure_end - measure_start) / bar_beats
        if bar_beat_seconds <= 0:
            bar_beat_seconds = seconds_per_beat
        for segment in active:
            start = max(measure_start, float(segment["rawStartSeconds"]))
            end = min(measure_end, float(segment["rawEndSeconds"]))
            if end <= start:
                continue
            symbol = _segment_symbol(segment)
            if symbol is not None:
                coverage[symbol] = coverage.get(symbol, 0.0) + (end - start)
            entries.append(
                {
                    "segmentId": str(segment["id"]),
                    "startBeat": round((start - measure_start) / bar_beat_seconds, 3),
                    "endBeat": round(
                        min(float(bar_beats), (end - measure_start) / bar_beat_seconds), 3
                    ),
                    "symbol": symbol,
                    "confidence": (
                        None
                        if symbol is None
                        else float(segment["primaryCandidate"]["confidence"])
                    ),
                    "unresolved": symbol is None,
                    "others": list(segment.get("others", ())),
                }
            )
        entries.sort(key=lambda item: (item["startBeat"], item["endBeat"], item["segmentId"]))
        entries = [entry for entry in entries if entry["endBeat"] > entry["startBeat"]]
        if len(entries) > _MAX_MEASURE_HARMONY:
            stats["truncated"] += 1
            entries = entries[:_MAX_MEASURE_HARMONY]
        measure["harmony"] = entries
        measure_seconds = measure_end - measure_start
        ranked = sorted(coverage.items(), key=lambda item: (-item[1], item[0]))
        chosen = None
        if ranked and ranked[0][1] >= _DOMINANT_COVERAGE * measure_seconds and not any(
            share >= _COMPETING_COVERAGE * measure_seconds for _, share in ranked[1:]
        ):
            chosen = ranked[0][0]
        measure["chordSymbol"] = chosen
        measure["chordChanges"] = []
        # An even bar splits on its middle beat; a 6/8 bar of three quarter
        # beats splits on its second dotted quarter, halfway through beat 2.
        if chosen is None and coverage and (bar_beats % 2 == 0 or (compound and bar_beats == 3)):
            half_beats = bar_beats / 2
            middle = measure_start + half_beats * bar_beat_seconds
            first = _window_symbol(
                active, measure_start, middle, _HALF_DOMINANT_COVERAGE, _HALF_COMPETING_COVERAGE
            )
            second = _window_symbol(
                active, middle, measure_end, _HALF_DOMINANT_COVERAGE, _HALF_COMPETING_COVERAGE
            )
            if first is not None and second is not None and first != second:
                measure["chordChanges"] = [
                    {"beat": 0.0, "symbol": first},
                    {"beat": float(half_beats), "symbol": second},
                ]
        # Otherwise a bar of up to six beats may change chord on any beat
        # (a push on beat 4, one chord per beat) when every beat has one
        # clear chord. The four beats of a 12/8 bar are dotted quarters.
        step = 1.5 if compound else 1.0
        if (
            chosen is None
            and coverage
            and not measure["chordChanges"]
            and (bar_beats == 6 if compound else 2 <= bar_beats <= _MAX_BEAT_CHANGES)
        ):
            per_beat = [
                _window_symbol(
                    active,
                    measure_start + beat * step * bar_beat_seconds,
                    min(measure_end, measure_start + (beat + 1) * step * bar_beat_seconds),
                    _HALF_DOMINANT_COVERAGE,
                    _HALF_COMPETING_COVERAGE,
                )
                for beat in range(math.ceil(bar_beats / step))
            ]
            if all(symbol is not None for symbol in per_beat):
                runs = [
                    {"beat": beat * step, "symbol": symbol}
                    for beat, symbol in enumerate(per_beat)
                    if beat == 0 or symbol != per_beat[beat - 1]
                ]
                if len(runs) >= 2:
                    measure["chordChanges"] = runs
        if measure["chordChanges"]:
            stats["split"] += 1
        if chosen is None and coverage and not measure["chordChanges"]:
            stats["ambiguous"] += 1
    return stats


def _window_symbol(
    segments: Sequence[Mapping[str, Any]],
    start: float,
    end: float,
    dominant: float,
    competing: float,
) -> str | None:
    """Return the one resolved symbol that clearly covers ``[start, end)``, or ``None``."""
    coverage: dict[str, float] = {}
    for segment in segments:
        overlap = min(end, float(segment["rawEndSeconds"])) - max(start, float(segment["rawStartSeconds"]))
        symbol = _segment_symbol(segment)
        if overlap > 0 and symbol is not None:
            coverage[symbol] = coverage.get(symbol, 0.0) + overlap
    ranked = sorted(coverage.items(), key=lambda item: (-item[1], item[0]))
    window = end - start
    if ranked and ranked[0][1] >= dominant * window and not any(
        share >= competing * window for _, share in ranked[1:]
    ):
        return ranked[0][0]
    return None


def _segment_symbol(segment: Mapping[str, Any]) -> str | None:
    """Return a resolved, displayable chord symbol, or ``None``.

    A symbol longer than the score's text bound is treated as unresolved for
    placement rather than failing the whole score.
    """
    candidate = segment.get("primaryCandidate")
    if segment.get("unresolved") or not isinstance(candidate, Mapping):
        return None
    symbol = candidate.get("symbol")
    if not isinstance(symbol, str) or not symbol or len(symbol) > _MAX_SYMBOL_LENGTH:
        return None
    return symbol


def find_score_sections(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    measures: list[dict[str, Any]],
) -> dict[str, Any]:
    """Find song sections on the score's bar grid; never fails the score.

    Uses the analysis audio, plus the separated stems when this recording has
    them. When the audio cannot be read the score carries a note instead.
    """
    if len(measures) < MIN_BARS_FOR_SECTIONS:
        return section_note(
            f"Sections need at least {MIN_BARS_FOR_SECTIONS} bars; this score is shorter."
        )
    try:
        from app.audio_chords import ANALYSIS_SAMPLE_RATE, load_audio
        from app.separation import STEM_MANIFEST_RELATIVE_PATH, load_stem_manifest
        from app.separation_artifacts import resolve_stem_artifact
        from app.song_sections import STEM_ORDER, bar_features

        mix_path = Path(settings.exports_dir) / job_id / "analysis.wav"
        if not mix_path.is_file():
            return section_note("The analysis audio is unavailable, so sections were not measured.")
        mix = load_audio(mix_path)
        stems = None
        if (
            record.get("separation_status") == "completed"
            and record.get("stem_manifest_file_name") == STEM_MANIFEST_RELATIVE_PATH
        ):
            try:
                if load_stem_manifest(job_id, settings) is not None:
                    stems = {
                        name: load_audio(resolve_stem_artifact(job_id, name, settings, record).path)
                        for name in STEM_ORDER
                    }
            except Exception:  # stems are optional evidence
                _LOGGER.warning("Stems were not usable for song sections.", exc_info=True)
                stems = None
        spans = [(measure["startSeconds"], measure["endSeconds"]) for measure in measures]
        features, levels = bar_features(
            spans, mix=mix, stems=stems, sample_rate=ANALYSIS_SAMPLE_RATE
        )
        return find_sections(features, levels)
    except Exception:  # sections are best effort
        _LOGGER.warning("Song sections could not be measured.", exc_info=True)
        return section_note("Sections could not be measured from this recording's audio.")


def _key_change_warning(changes: Sequence[Mapping[str, Any]]) -> str:
    moves = ", ".join(
        f"in bar {change['startMeasure'] + 1} to {signature_words(change['keySignature']['fifths'])}"
        for change in changes[:_KEY_CHANGES_NAMED]
    )
    more = len(changes) - _KEY_CHANGES_NAMED
    if more > 0:
        moves += f" and {more} more {'time' if more == 1 else 'times'}"
    return (
        f"The key signature changes {moves}, because the notes stay in another key from there. "
        "The change can be a bar or two off."
    )


def _fitting_warnings(warnings: list[str]) -> list[str]:
    """No more and no longer than a saved score takes: a score is never lost over what is said about it."""
    fitting = [
        text if len(text) <= _MAX_WARNING_TEXT else text[: _MAX_WARNING_TEXT - 1].rsplit(" ", 1)[0] + "…"
        for text in warnings
    ]
    if len(fitting) > _MAX_WARNINGS:
        fitting = fitting[: _MAX_WARNINGS - 1] + ["Additional warnings were truncated; review the score carefully."]
    return fitting


def construct_score(
    job_id: str,
    settings: Settings,
    record: Mapping[str, Any],
    progress: ProgressCallback,
    *,
    attempt_id: str,
    expected_fingerprint: str,
) -> ScorePipelineResult:
    """Build, verify and publish one attempt-scoped draft-score document."""
    identity = score_source_identity(record)
    if identity is None:
        raise ScorePipelineError(
            "Completed audio analysis and raw transcription are required before building a score."
        )
    fingerprint = score_source_fingerprint(identity)
    if fingerprint != expected_fingerprint:
        raise ScorePipelineError(
            "Score evidence changed before construction started; build the score again."
        )
    try:
        artifact_file_name = score_attempt_artifact_file_name(attempt_id)
    except ScoreArtifactError as exc:
        raise ScorePipelineError("The score attempt identity is invalid.") from exc

    progress("loading_evidence", "Checking saved analysis and transcription evidence.", 10)
    try:
        evidence = collect_score_evidence(job_id, settings, record)
    except ScorePreviewUnavailableError as exc:
        raise ScorePipelineError(str(exc)) from exc
    except ScorePreviewError as exc:
        raise ScorePipelineError(str(exc)) from exc

    raw_events = {
        event["id"]: event
        for event in evidence["rawTranscription"].get("pitchedNoteEvents", ())
    }
    raw_percussion = list(evidence["rawTranscription"].get("percussionEvents", ()))
    draft, draft_reason = _load_interpretation(job_id, settings, record, identity)
    percussion_inputs, voice_source, percussion_note = _percussion_inputs(
        draft, draft_reason, raw_percussion
    )
    percussion_inputs, unplayed = without_unplayed(percussion_inputs) if evidence["swings"] else (percussion_inputs, {})
    if unplayed and not percussion_inputs:
        voice_source, percussion_note = "none", "All drum strokes were heard too weakly for swing, so no drum part is written."

    progress("building_measures", "Placing notes and drum hits into measures.", 30)
    try:
        built = build_score_document(
            evidence["pitchedInputs"],
            tempo_bpm=evidence["tempoBpm"],
            beats_per_measure=evidence["beatsPerMeasure"],
            percussion_hits=percussion_inputs,
            beat_grid=evidence["beatGrid"],
        )
    except ScoreConstructionError as exc:
        raise ScorePipelineError(
            "The saved evidence could not be placed into measures safely."
        ) from exc
    measures = built["measures"]
    _check_notes_on_their_grids(measures, built["rhythmGrids"])
    for measure in measures:
        measure["harmony"] = []
        measure["chordChanges"] = []
    seconds_per_beat = 60.0 / built["tempoBpm"]

    progress("mapping_harmony", "Mapping harmonic candidates to measures.", 50)
    segments, harmony_note = _load_matching_harmony(
        job_id, settings, record, identity, evidence["rawTranscription"]
    )
    harmony_stats = {"windows": 0, "unresolved": 0, "ambiguous": 0, "beyond": 0, "truncated": 0, "split": 0}
    if segments is not None:
        # Chords heard in the audio are far more complete than chords named
        # from transcribed notes, so they are used whenever they were saved
        # for this harmony result.
        heard, heard_note = _load_audio_chord_segments(job_id, settings, record, identity)
        if heard is not None:
            segments, harmony_note = heard, heard_note
    if written_as_one_line(evidence["rawTranscription"].get("warnings") or ()):
        # A tune alone fits many chords; naming one would be a guess.
        segments, harmony_note = None, SINGLE_LINE_NOTE
    if segments is not None:
        harmony_stats = _map_harmony(
            measures,
            segments,
            seconds_per_beat=seconds_per_beat,
            beats_per_measure=built["beatsPerMeasure"],
            compound=bool(evidence.get("compound")),
        )

    progress("labelling_parts", "Applying editable-interpretation part labels.", 65)
    part_data, parts_note = _load_matching_parts(draft, draft_reason, raw_events)
    part_note_counts: dict[str, int] = {}
    multiply_assigned = 0
    for measure in measures:
        for note in measure["notes"]:
            part_id = None
            if part_data is not None:
                candidates = part_data["assignments"].get(note["id"], set())
                if len(candidates) == 1:
                    part_id = next(iter(candidates))
                    part_note_counts[part_id] = part_note_counts.get(part_id, 0) + 1
                elif len(candidates) > 1:
                    multiply_assigned += 1
            note["partId"] = part_id
    parts = []
    if part_data is not None:
        # List only parts that label pitched notes; percussion-only parts are
        # not part of this pitched-note draft.
        pitched_part_ids = set().union(*part_data["assignments"].values())
        for part_id in sorted(pitched_part_ids):
            part = part_data["parts"][part_id]
            parts.append(
                {
                    "id": part_id,
                    "role": part["role"],
                    "instrumentKind": part["instrumentKind"],
                    "sourceKind": part["sourceKind"],
                    "noteCount": part_note_counts.get(part_id, 0),
                }
            )

    progress("fingering_tablature", "Suggesting guitar and bass fingerings.", 72)
    tab_request, tab_origin = effective_tablature_request(record)
    strung = request_tab_instruments(tab_request)
    tab_instruments = []
    present_kinds = set()
    for measure in measures:
        for note in measure["notes"]:
            note["tab"] = None
            present_kinds.add(note["sourceKind"])
    for instrument_id in TAB_INSTRUMENT_ORDER:
        source_kind = tablature_line(instrument_id, tab_request, present_kinds)
        if source_kind is None:
            continue
        selected = [
            note
            for measure in measures
            for note in measure["notes"]
            if note["sourceKind"] == source_kind
        ]
        try:
            positions = assign_tablature(selected, strung[instrument_id], seconds_per_beat=60.0 / built["tempoBpm"])
        except TablatureError as exc:
            raise ScorePipelineError("Tablature positions could not be suggested safely.") from exc
        statuses = {"assigned": 0, "out_of_range": 0, "unplayable": 0}
        for note in selected:
            note["tab"] = {"instrument": instrument_id, **positions[note["id"]]}
            statuses[note["tab"]["status"]] += 1
        instrument = strung[instrument_id]
        tab_instruments.append(
            {
                "instrument": instrument_id,
                "label": instrument.label,
                "sourceKind": source_kind,
                "tuningName": instrument.tuning_name,
                "strings": list(instrument.strings),
                "frets": instrument.frets,
                "noteCount": len(selected),
                "assignedCount": statuses["assigned"],
                "outOfRangeCount": statuses["out_of_range"],
                "unplayableCount": statuses["unplayable"],
            }
        )
    fingered_count = sum(item["assignedCount"] for item in tab_instruments)
    tab_note_count = sum(item["noteCount"] for item in tab_instruments)

    progress("tonal_context", "Ranking scale and mode candidates.", 76)
    analysis_tonality = evidence["analysis"].get("tonality")
    chroma = analysis_tonality.get("chromaMean") if isinstance(analysis_tonality, Mapping) else None
    tonality = build_tonal_context(
        measures, chroma_mean=chroma if isinstance(chroma, list) else None
    )

    progress("finding_sections", "Finding the song's sections.", 78)
    sections = find_score_sections(job_id, settings, record, measures)
    # Last, so that key and sections are still told by the chords alone.
    name_basses(measures, built["beatsPerMeasure"])

    progress("checking_exports", "Checking MIDI and MusicXML exports.", 80)
    timing = {
        "tempoBpm": built["tempoBpm"],
        "beatsPerMeasure": built["beatsPerMeasure"],
        "divisions": built["divisions"],
        "meterSource": evidence["meterSource"],
        "tempoConfidence": evidence["tempoConfidence"],
        "tempoStable": evidence["tempoStable"],
        "meterConfidence": evidence["meterConfidence"],
        # How the bar lines were placed; ``None`` means one constant tempo.
        "beatGrid": built.get("beatGrid"),
        # Swung eighths, written straight under a Swing marking; ``None`` when straight.
        "swing": built.get("swing"),
        # Bars of three (or six) quarter-note beats written as 6/8 (or 12/8).
        "compound": bool(evidence.get("compound")),
        # The other tempo a musician may well count, half of this one; ``None`` when there is no such doubt.
        "slowerTempoBpm": round(built["tempoBpm"] / 2, 1) if evidence.get("perhapsHalved") else None,
    }
    score_parts = plan_score_parts(
        [note for measure in measures for note in measure["notes"] if note["tab"] is None]
    )
    export_document = score_export_document(
        {
            "timing": timing,
            "measures": measures,
            "tonality": tonality,
            "scoreParts": score_parts,
            "sections": sections,
            "tablature": {"request": tab_request},
        }
    )
    try:
        score_to_midi_bytes(export_document)
        score_to_musicxml_text(export_document)
    except ScoreConstructionError as exc:
        raise ScorePipelineError(
            "The score could not be exported to MIDI and MusicXML safely."
        ) from exc

    warnings = score_evidence_warnings(
        built,
        evidence,
        single_draft_part_warning=part_data is None,
        percussion_notated=True,
    )
    tuned = tuning_note(recording_tuning(settings.exports_dir / job_id / "analysis.wav"))
    if tuned is not None:
        warnings.insert(0, tuned)
    applause = applause_note_of(evidence["rawTranscription"].get("warnings") or ())
    if applause is not None:
        warnings.insert(0, applause)
    drums = drums_note(evidence["rawTranscription"].get("warnings") or (), len(percussion_inputs), record.get("sample_rate"))
    if drums is not None:
        warnings.insert(0, drums)
    notes_with_part = sum(part_note_counts.values())
    if part_data is not None:
        if multiply_assigned:
            warnings.append(
                f"{counted(multiply_assigned, 'note fits', 'notes fit')} more than one part and "
                f"{'has' if multiply_assigned == 1 else 'have'} no part name in the bar-by-bar review."
            )
    else:
        warnings.append(parts_note)
    if segments is None:
        warnings.append(harmony_note)
    else:
        chord_count = sum(1 for measure in measures if measure["chordSymbol"] is not None)
        warnings.append(
            "Chord symbols are suggestions to check by ear; "
            f"{share(chord_count, len(measures), 'bar')} one chord for the whole bar."
        )
        if harmony_stats["split"]:
            warnings.append(
                f"The chord changes inside {counted(harmony_stats['split'], 'bar')}; "
                "a change is only written where the new chord is clear."
            )
        if harmony_stats["ambiguous"]:
            warnings.append(
                f"In {counted(harmony_stats['ambiguous'], 'bar')} more than one chord would fit, so no symbol is written."
            )
        if harmony_stats["unresolved"]:
            warnings.append(
                f"In {counted(harmony_stats['unresolved'], 'place')} no chord was clear enough to name."
            )
        if harmony_stats["beyond"]:
            warnings.append(
                "Chords heard after the last written bar are not shown."
            )
        if harmony_stats["truncated"]:
            warnings.append(
                f"{counted(harmony_stats['truncated'], 'bar lists', 'bars list')} only the first "
                f"{_MAX_MEASURE_HARMONY} chords that were considered."
            )
    if unplayed:
        strokes = " and ".join(f"{count} for the {drum}" for drum, count in unplayed.items())
        warnings.append(
            f"Some drum strokes were heard so weakly all through the song that they are left out: {strokes}. "
            "In swing such sounds mostly come from the bass or the brushes."
        )
    if percussion_inputs:
        warnings.append(
            f"Drums are written as low, mid and high voices in {'sixteenths' if built.get('percussionGrid') == 'sixteenth' else 'eighths'}; "
            "exact drums and cymbals, sticking, ghost notes and accents are not told apart."
        )
    for item in tab_instruments:
        line = _SOURCE_LABELS.get(item["sourceKind"], "selected line")
        if not item["noteCount"]:
            if tab_origin == "default":
                continue
            warnings.append(
                f"{item['label']} tablature found no notes on the {line}; choose another line."
            )
            continue
        if item["sourceKind"] != tab_request[item["instrument"]]:
            warnings.append(
                f"The {item['label'].lower()} tablature follows the lowest line of the full mix, because there is no "
                "separated bass; a low chord note can slip in."
            )
        if item["instrument"] == "guitar":
            warnings.append(
                f"Guitar tablature is a fingering suggestion for the {line}; "
                "PopEx does not detect which part is played on guitar."
            )
        if item["outOfRangeCount"]:
            warnings.append(
                f"{counted(item['outOfRangeCount'], item['label'].lower() + ' note lies', item['label'].lower() + ' notes lie')} "
                f"outside the range of {item['tuningName']} tuning and {'has' if item['outOfRangeCount'] == 1 else 'have'} no tablature position."
                + _other_tuning_note(measures, item, strung[item["instrument"]])
            )
        if item["unplayableCount"]:
            warnings.append(
                f"{counted(item['unplayableCount'], item['label'].lower() + ' note does', item['label'].lower() + ' notes do')} "
                f"not fit a chord shape the hand can play and reach in time, and {'has' if item['unplayableCount'] == 1 else 'have'} no position."
            )
    if strays := evidence["strayNotes"]:
        warnings.append(
            f"{counted(strays, 'note')} far below the voice {'is' if strays == 1 else 'are'} probably another instrument "
            f"and {'is' if strays == 1 else 'are'} left out of the vocal line."
        )
    alone = written_as_one_line(evidence["rawTranscription"].get("warnings") or ())
    if (echoes := evidence["echoNotes"]) and not alone:
        warnings.append(
            f"{counted(echoes, 'sound')} in the accompaniment {'is' if echoes == 1 else 'are'} probably "
            f"{'an overtone or an echo' if echoes == 1 else 'overtones or echoes'} of other notes, and "
            f"{'is' if echoes == 1 else 'are'} left out of the score. If a chord note is missing, add it while editing."
        )
    if any(item["id"] == "accompaniment" for item in score_parts):
        accompaniment = [
            note
            for measure in measures
            for note in measure["notes"]
            if note["tab"] is None and note["sourceKind"] in ACCOMPANIMENT_SOURCE_KINDS
        ]
        drum_slots = frozenset(
            float(hit["quantizedBeat"]) for measure in measures for hit in measure.get("percussionHits", ())
        )
        overtones = faint_overtones([note for measure in measures for note in measure["notes"]])
        accompaniment = [note for note in accompaniment if note["id"] not in overtones]
        _reduced, left_out = reading_reduction(accompaniment, drum_slots=drum_slots)
        drum_sounds = sum(1 for note in accompaniment if likely_drum_sound(note, drum_slots))
        kinds = {note["sourceKind"] for note in accompaniment}
        if kinds == {"mix_chords"}:
            collected = "every note of the full mix that is neither melody nor lowest line"
        elif "mix_chords" in kinds:
            collected = "the separated accompaniment and the rest of the full mix"
        else:
            collected = "the separated accompaniment"
        warnings.append(
            f"The accompaniment holds {collected}, not split into instruments. For reading, it is written as "
            f"chords of up to {READING_REDUCTION_MAX_PER_STAFF} notes per staff, held until the next chord"
            + (
                f"; {counted(left_out - drum_sounds, 'quieter or repeated note is', 'quieter or repeated notes are')} "
                f"left out of the notation but {'stays' if left_out - drum_sounds == 1 else 'stay'} in the MIDI."
                if left_out - drum_sounds
                else "."
            )
        )
        if drum_sounds:
            warnings.append(
                f"{counted(drum_sounds, 'faint, short note')} in the accompaniment "
                f"{'starts with a drum hit and is' if drum_sounds == 1 else 'start with drum hits and are'} probably the drum itself; "
                "the notation leaves such notes out, the MIDI keeps them."
            )
        if overtones:
            warnings.append(
                f"{counted(len(overtones), 'faint, very high note')} in the accompaniment "
                f"{'is probably an overtone' if len(overtones) == 1 else 'are probably overtones'} of other notes; "
                "the notation leaves such notes out, the MIDI keeps them."
            )
    if fingered_count:
        warnings.append(
            f"Tablature positions are suggestions in {_tuning_phrase(tab_instruments)}; check held notes, "
            "techniques and other fingerings."
        )
    primary_tonality = tonality["primaryCandidate"]
    if primary_tonality is not None:
        signature = tonality["keySignature"]
        if signature is None:
            warnings.append("No key is clear enough for a key signature, so every sharp and flat is written out.")
        elif signature["mode"] == "none":
            warnings.append(
                f"The notes clearly fit a key signature of {signature_words(signature['fifths'])}, as in "
                f"{signature_keys(signature['fifths'])}; which note is home is uncertain."
            )
        else:
            warnings.append(
                f"The key is probably {primary_tonality['displayName']} "
                f"({round(primary_tonality['confidence'] * 100)}% sure); "
                "the key signature follows it, so check it by ear."
            )
    if tonality["keyChanges"]:
        warnings.append(_key_change_warning(tonality["keyChanges"]))
    warnings = _fitting_warnings(warnings)

    chord_symbol_count = sum(1 for measure in measures if measure["chordSymbol"] is not None)
    if segments is not None and chord_symbol_count == 0:
        harmony_note = (
            "No bar had one chord that was clear enough to name, so no chord symbols are shown."
        )
    if fingered_count:
        tablature_note = (
            f"{share(fingered_count, tab_note_count, 'note')} a suggested string and fret "
            f"in {_tuning_phrase(tab_instruments)}; pitches are unchanged."
        )
    elif tab_instruments and tab_note_count:
        tablature_note = "No selected note fits a playable position, so no tablature is written."
    elif tab_instruments:
        tablature_note = (
            "No notes were transcribed on the selected line"
            + (" (the separated bass stem)" if tab_origin == "default" else "")
            + "; choose a line for bass or guitar tablature, then rebuild."
        )
    else:
        tablature_note = "No line was chosen for bass or guitar tablature."
    percussion_count = evidence["percussionEventCount"]
    placed_hits = [hit for measure in measures for hit in measure["percussionHits"]]
    hit_counts = percussion_hit_counts(placed_hits)
    percussion_summary = {
        "voiceSource": voice_source,
        "gridUnit": built.get("percussionGrid", "eighth"),
        "voices": [
            {
                "broadVoice": voice,
                "label": PERCUSSION_NOTATION[voice][4],
                "displayStep": PERCUSSION_NOTATION[voice][0],
                "displayOctave": PERCUSSION_NOTATION[voice][1],
                "notehead": PERCUSSION_NOTATION[voice][2],
                "gmNote": PERCUSSION_NOTATION[voice][3],
                "hitCount": hit_counts["byVoice"][voice],
            }
            for voice in PERCUSSION_NOTATION
            if voice in hit_counts["byVoice"]
        ],
    }
    payload = {
        "schemaVersion": SCORE_ARTIFACT_SCHEMA_VERSION,
        "artifactType": SCORE_ARTIFACT_TYPE,
        "jobId": job_id,
        "pipelineVersion": SCORE_PIPELINE_VERSION,
        "builderVersion": SCORE_BUILDER_VERSION,
        "createdAt": _utc_now(),
        "sourceFingerprint": fingerprint,
        "sources": identity,
        "layers": {
            "pitchedNotes": {
                "status": "included",
                "note": rhythm_grid_note(built["rhythmGrids"]),
            },
            "chordSymbols": {
                "status": "included" if segments is not None else "omitted",
                "note": harmony_note,
            },
            "partLabels": {
                "status": "included" if part_data is not None else "omitted",
                "note": parts_note,
            },
            "percussion": {
                "status": "included" if placed_hits else "omitted",
                "note": percussion_note,
            },
            "tablature": {
                "status": "included" if fingered_count else "omitted",
                "note": tablature_note,
            },
        },
        "timing": timing,
        "parts": parts,
        "percussion": percussion_summary,
        "tonality": tonality,
        "scoreParts": score_parts,
        "sections": sections,
        "rhythmGrids": built["rhythmGrids"],
        "tablature": {
            "version": TABLATURE_VERSION,
            "origin": tab_origin,
            "request": tab_request,
            "instruments": tab_instruments,
        },
        "measures": measures,
        "counts": {
            "measures": len(measures),
            "notes": built["noteCount"],
            "chordSymbols": chord_symbol_count,
            "harmonyWindows": harmony_stats["windows"],
            "unresolvedHarmonyWindows": harmony_stats["unresolved"],
            "ambiguousHarmonyMeasures": harmony_stats["ambiguous"],
            "percussionEvents": percussion_count,
            "notesWithPart": notes_with_part,
            "percussionHits": hit_counts["hits"],
            "notatedPercussionHits": hit_counts["notated"],
            "collapsedPercussionHits": hit_counts["collapsed"],
            "unresolvedPercussionHits": hit_counts["unresolved"],
            "offGridPercussionHits": hit_counts["offGrid"],
            "unplacedPercussionHits": hit_counts["unplaced"],
            "tabNotes": tab_note_count,
            "fingeredTabNotes": fingered_count,
        },
        "warnings": warnings,
        "exports": {
            "midi": SCORE_MIDI_EXPORT_VERSION,
            "musicxml": SCORE_MUSICXML_EXPORT_VERSION,
        },
    }

    progress("saving_score", "Saving the draft score.", 90)
    try:
        write_score_artifact(
            job_id, settings, payload, artifact_file_name=artifact_file_name
        )
    except ScoreArtifactError as exc:
        raise ScorePipelineError("The draft score could not be saved safely.") from exc
    return ScorePipelineResult(
        artifact_file_name=artifact_file_name,
        created_at=payload["createdAt"],
        source_fingerprint=fingerprint,
        pipeline_version=SCORE_PIPELINE_VERSION,
        measure_count=len(measures),
        note_count=built["noteCount"],
        chord_symbol_count=chord_symbol_count,
        warning_count=len(warnings),
        payload=payload,
    )


__all__ = [
    "SCORE_PIPELINE_VERSION",
    "ScorePipelineError",
    "ScorePipelineResult",
    "construct_score",
    "score_export_document",
    "score_outdated_reason",
]
