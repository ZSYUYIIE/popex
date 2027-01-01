"""Low notes of the accompaniment are no bass while the bass rests (Cycle 394)."""

from __future__ import annotations

import pytest

from app import transcription_pipeline as pipeline
from app.bass_rests import not_the_bass

HITS = [20 + step / 2 for step in range(80)]
BASS = [(20 + step, 33 + step % 5) for step in range(40)]
INTRO = [(float(step), 45 + step % 7) for step in range(20)]


def test_low_notes_before_the_band_enters_are_not_the_bass() -> None:
    assert not_the_bass([*INTRO, *BASS], HITS) == [True] * 20 + [False] * 40


def test_the_same_after_the_band_has_stopped() -> None:
    after = [(61.0 + step, 47) for step in range(12)]
    assert not_the_bass([*BASS, *after], HITS) == [False] * 40 + [True] * 12


@pytest.mark.parametrize("bass, hits", [
    ([*((at, midi - 12) for at, midi in INTRO), *BASS], HITS),  # a bass that plays alone first, as low as later
    ([*INTRO, *BASS], [step / 2 for step in range(120)]),  # a high bass solo over the drums
    ([*INTRO, *BASS], []),  # no drums: nothing says when the band plays
    ([*INTRO, *BASS[:10]], HITS),  # too little bass to compare with
    ([], HITS),
])
def test_everything_else_stays_the_bass(bass, hits) -> None:
    assert not any(not_the_bass(bass, hits))


def output(kind, events, origin="full_mix"):
    return pipeline._DetectorOutput(kind, "v", tuple(events), (), origin)


def notes(kind, played):
    return [{"id": f"p{at}", "sourceKind": kind, "startSeconds": at, "endSeconds": at + 0.4, "midiNote": midi} for at, midi in played]


def test_they_go_to_the_accompaniment_and_none_is_lost() -> None:
    chords = [(0.5, 64), (30.5, 64)]
    drums = [output("full_mix", [{"timeSeconds": at} for at in HITS])]
    pitched = [output("mix_bass", notes("mix_bass", [*INTRO, *BASS])), output("mix_chords", notes("mix_chords", chords))]
    bass, accompaniment = pipeline._without_bass_rests(pitched, drums)
    assert [event["startSeconds"] for event in bass.events] == [at for at, _midi in BASS]
    assert [(event["startSeconds"], event["midiNote"]) for event in accompaniment.events] == sorted([*INTRO, *chords])
    assert {event["sourceKind"] for event in accompaniment.events} == {"mix_chords"}
    assert len(pitched[0].events) == 60  # the detector's own answer is not changed


def test_a_bass_stem_is_left_alone() -> None:
    stem = [output("bass", notes("bass", [*INTRO, *BASS]), "stem")]
    assert pipeline._without_bass_rests(stem, [output("drums", [{"timeSeconds": at} for at in HITS], "stem")]) == stem
