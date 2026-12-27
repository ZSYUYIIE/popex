"""A hi-hat that plays alone belongs to the drums of a song that has some (Cycle 291)."""

from __future__ import annotations

from app.percussion_transcription import events_in_drum_part


def event(time: float, *kinds: str, confidence: float = 0.9) -> dict:
    return {"timeSeconds": time, "hits": [{"kind": kind, "confidence": confidence} for kind in kinds]}


def hats(start: float, end: float, step: float = 0.25, confidence: float = 0.9) -> list[dict]:
    return [event(start + index * step, "closed_hihat", confidence=confidence) for index in range(round((end - start) / step))]


def groove(start: float, bars: int) -> list[dict]:
    """Eighths at 120 a minute: kick on one and three, snare on two and four, hats between."""
    bar = [("kick", "closed_hihat"), ("closed_hihat",), ("snare", "closed_hihat"), ("closed_hihat",)] * 2
    return [event(start + (8 * number + place) * 0.25, *kinds) for number in range(bars) for place, kinds in enumerate(bar)]


def test_a_song_that_begins_with_a_hi_hat_keeps_it() -> None:
    intro = hats(0.0, 32.0)
    assert all(events_in_drum_part([*intro, *groove(32.0, 8)]))


def test_a_verse_with_only_a_hi_hat_keeps_it() -> None:
    assert all(events_in_drum_part([*groove(0.0, 8), *hats(16.0, 56.0), *groove(56.0, 8)]))


def test_a_hi_hat_alone_is_no_drum_part() -> None:
    assert not any(events_in_drum_part(hats(0.0, 60.0)))  # a singer's s, a shaker, a ticking clock


def test_a_few_noises_before_the_drums_are_left_out() -> None:
    noises = [event(time, "closed_hihat") for time in (1.0, 4.0, 7.5, 11.0, 13.0)]
    unclear = hats(20.0, 30.0, confidence=0.4)
    kept = events_in_drum_part([*noises, *unclear, *groove(60.0, 8)])
    assert not any(kept[: len(noises) + len(unclear)]) and all(kept[len(noises) + len(unclear):])


def test_a_short_stretch_that_sounds_like_drums_does_not_let_the_rest_in() -> None:
    assert not any(events_in_drum_part([*hats(0.0, 20.0), *groove(60.0, 2)])[:80])
