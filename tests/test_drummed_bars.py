"""With drums, bars of two and three beats and single extra beats are found by the drummer and the bass too (Cycle 194)."""

from __future__ import annotations

import json
from pathlib import Path
import random
import sys

import numpy as np
import pytest

from app import drummed_bars
from app.beat_grid import build_beat_grid
from app.drummed_bars import DRUMMED_BARS_VERSION, FEATURE_COUNT, beat_signs, drummed_bar_odds
from app.half_bars import find_bars_of_four
from app.small_trees import load_trees
from test_half_bars import _bar_starts, song, starts

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

BEAT, FIRST = 0.5, 0.1


def band(lengths: list[int]) -> tuple[list, int, dict[str, list[float]]]:
    """A song whose drummer and bass start their pattern anew with every bar."""
    notes, beats = song(lengths)
    hits: dict[str, list[float]] = {"kicks": [], "snares": [], "others": [], "bass": []}
    for start, length in zip(starts(lengths), lengths):
        hits["kicks"] += [start + at for at in (0, 1.5, 2.5) if at < length]
        hits["snares"] += [start + at for at in (1, 3) if at < length]
        hits["others"] += [start + step / 2 for step in range(2 * length)]
        hits["bass"] += [start + at for at in (0, 1.5) if at < length]
    return notes, beats, hits


def found(lengths: list[int], **options):
    notes, beats, hits = band(lengths)
    odds = drummed_bar_odds(notes, beats, BEAT, **hits)
    assert odds.shape == (beats,) and np.isfinite(odds).all()
    return find_bars_of_four(notes, beats, drummed_odds=odds, **options)


@pytest.mark.parametrize("length", [2, 3])
@pytest.mark.parametrize("bar", [8, 17, 24])
def test_a_shorter_bar_is_found_where_the_band_starts_anew(length: int, bar: int) -> None:
    lengths = [4] * bar + [length] + [4] * (34 - bar)
    assert found(lengths).short_bars == ((starts(lengths)[bar], length),)


def test_an_extra_beat_is_a_bar_of_its_own() -> None:
    lengths = [4] * 15 + [5] + [4] * 18
    bars = found(lengths)
    assert bars.short_bars == ((starts(lengths)[15] + 4, 1),) and bars.first_beat == 0


def test_whole_bars_stay_whole() -> None:
    assert found([4] * 40).short_bars == ()


def test_a_shorter_bar_near_the_start_moves_the_bars_and_is_not_written() -> None:
    lengths = [4, 2] + [4] * 14 + [2] + [4] * 18
    bars = found(lengths)
    assert bars.short_bars == ((starts(lengths)[16], 2),)
    assert bars.first_beat % 4 == 2  # counted back from the bars after it


def test_the_notes_alone_find_only_bars_of_two() -> None:
    lengths = [4] * 17 + [3] + [4] * 17
    notes, beats, _hits = band(lengths)
    assert all(length == 2 for _beat, length in find_bars_of_four(notes, beats).short_bars)


def test_the_grid_follows_the_band() -> None:
    lengths = [4] * 12 + [3] + [4] * 22
    notes, beats, hits = band(lengths)
    at = lambda beat: FIRST + beat * BEAT  # noqa: E731
    grid = build_beat_grid(
        [at(beat) for beat in range(beats)], meter=4, end_seconds=at(beats), groove_start=(2, 0.9),
        notes=[(max(0.0, at(a)), at(b), midi, weight) for a, b, midi, weight in notes],
        drum_hits=[(at(hit), "low") for hit in hits["kicks"]] + [(at(hit), "mid") for hit in hits["snares"]],
        drummed_odds=lambda grid: drummed_bar_odds(notes, len(grid), BEAT, **hits),
    )
    # What the band says of every bar counts more than one way to count the whole song.
    assert grid.short == {12: 3} and grid.short_found and _bar_starts(grid, 34) == starts(lengths)[:34]
    assert grid.bar_phase_source == "drums-and-harmony"


def test_every_beat_is_described_and_hits_outside_do_not_matter() -> None:
    notes, beats, hits = band([4] * 10)
    signs = beat_signs(notes, beats, BEAT, **hits)
    assert signs.shape == (beats, FEATURE_COUNT)
    outside = {voice: [*places, -3.0, beats + 5.0] for voice, places in hits.items()}
    assert np.array_equal(beat_signs(notes, beats, BEAT, **outside), signs)
    nothing = {voice: [] for voice in hits}
    assert np.isfinite(beat_signs(notes, beats, BEAT, **nothing)).all()


def test_the_model_matches_the_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = json.loads(drummed_bars._MODEL_PATH.read_text())
    assert saved["version"] == DRUMMED_BARS_VERSION and saved["signs"] == FEATURE_COUNT
    assert max(int(tree[0].max()) for tree in load_trees(saved)[1]) < FEATURE_COUNT
    other = tmp_path / "old.json"
    other.write_text(json.dumps({**saved, "signs": 3}))
    monkeypatch.setattr(drummed_bars, "_MODEL_PATH", other)
    drummed_bars._model.cache_clear()
    with pytest.raises(RuntimeError, match="does not match"):
        drummed_bars._model()
    drummed_bars._model.cache_clear()


def test_a_free_drummer_shows_where_the_band_starts_anew() -> None:
    """Soft strokes, other bars and fills are no new start; most real ones are found within a bar (Cycle 355)."""
    from train_groove_bars import lively_drummer

    chords, half = ((48, 52, 55), (55, 59, 62), (57, 60, 64), (53, 57, 60)), 68
    placed = invented = 0
    for seed in range(60):
        pick, notes = random.Random(seed), []
        for start in range(0, 160, 2):
            chord = chords[start // 2 % 4]
            notes += [(start + pick.gauss(0, 0.02), start + 1.8, midi, 0.7) for midi in chord if pick.random() < 0.6]
            if pick.random() < 0.7:
                notes.append((start + pick.gauss(0, 0.02), start + 1.5, chord[0] - 12, 0.7))
            tune = [start + step / 2 for step in range(4) if pick.random() < 0.4]
            notes += [(at + pick.gauss(0, 0.02), at + 0.4, chord[pick.randrange(3)] + 12, 0.6) for at in tune]
        hits = lively_drummer(pick, 40)
        hits["bass"] = [note[0] for note in notes if note[2] < 46]
        whole = find_bars_of_four(notes, 160, drummed_odds=drummed_bar_odds(notes, 160, BEAT, **hits))
        invented += bool(whole.short_bars)
        # The same without the second half of one bar.
        cut = lambda at: at if at < half + 1.9 else at - 2  # noqa: E731
        kept = lambda at: not half + 1.9 <= at < half + 3.9  # noqa: E731
        notes = [(cut(start), cut(end), midi, weight) for start, end, midi, weight in notes if kept(start)]
        hits = {voice: [cut(at) for at in places if kept(at)] for voice, places in hits.items()}
        short = find_bars_of_four(notes, 158, drummed_odds=drummed_bar_odds(notes, 158, BEAT, **hits)).short_bars
        placed += len(short) == 1 and abs(short[0][0] - half) <= 4
    assert placed >= 43 and invented <= 1
