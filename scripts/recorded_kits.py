"""Play drum parts on recorded drum kits, for training and measuring the drum recogniser. Contributor tool.

The kits are seven sample libraries from https://github.com/sfzinstruments, cloned beside each other into one folder
under the names in ``_FOLDERS``. Five are under CC0 1.0 (no rights reserved). The Muldjord Kit and the DRS Kit are by
the DrumGizmo team, under CC BY 4.0. See THIRD_PARTY_NOTICES.md.

Every drum was struck softly to loudly and heard by near and distant microphones. A clip chooses its own balance of
these, tuning, tone and damping, so that one kit is many. PopEx itself needs none of this, and no sample is kept.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
import re

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

import studio

RATE = 44_100
SECONDS = 2.5
KITS = ("rusty", "unruly", "swirly", "virtuosity", "gogodze", "muldjord", "drs")
_FOLDERS = {
    "rusty": "karoryfer.big-rusty-drums",
    "unruly": "karoryfer.unruly-drums",
    "swirly": "karoryfer.swirly-drums",
    "virtuosity": "virtuosity_drums",
    "gogodze": "karoryfer.gogodze-phu-vol-ii",
    "muldjord": "drumgizmo.muldjordkit",
    "drs": "drumgizmo.drskit",
}
# General MIDI note -> the samples as the distant microphone names them.
_STROKES = {
    "rusty": {
        36: r"kick_24/kick/oh/", 38: r"snare_14/center/oh/", 37: r"snare_14/sidestick/oh/", 50: r"tom_14/center/oh/",
        47: r"tom_15/center/oh/", 45: r"tom_18/center/oh/", 41: r"tom_22/center/oh/", 42: r"hihat_14/(cl|tc)/oh/",
        44: r"hihat_14/chik/oh/", 46: r"hihat_14/(open|ho)/oh/", 49: r"crash_17/cr/oh/", 57: r"crash_sizzle_17/cr/oh/",
        51: r"ride_22/rd/oh/", 53: r"ride_22/bl/oh/",
    },
    "unruly": {
        36: r"k20/oh/.*kick_clean", 38: r"s14/ohl/.*s14_center", 40: r"s14/ohl/.*s14_rimshot", 37: r"s14/ohl/.*s14_sstick",
        45: r"s14/ohl/.*s14_tom_clean", 41: r"s14/ohl/.*s14_tom_dirty", 42: r"h14/ohl/.*hh_(closed|tight)_(tip|shank)",
        44: r"h14/ohl/.*hh_footchik", 46: r"h14/ohl/.*hh_(open|half)_(tip|shank)", 49: r"c16/oh/.*cr_edge",
        51: r"r20/oh/.*ride_bow", 53: r"r20/oh/.*ride_bell",
    },
    "swirly": {
        36: r"wet/kick_buzz/", 38: r"wet/snare_main/.*_top", 50: r"wet/tom_vhi/", 48: r"wet/tom_mhi/", 47: r"wet/tom_mlow/",
        41: r"wet/tom_floor/", 42: r"wet/hat_(closed|tight)/", 44: r"wet/hat_foot/", 46: r"wet/hat_(open|half)/",
        49: r"wet/crash/", 51: r"wet/ride/",
    },
    "virtuosity": {
        36: r"/oh/kick/", 38: r"/oh/snare/.*snare_(center|offcenter)", 37: r"/oh/snare/.*crossstick", 40: r"/oh/snare/.*rimshot",
        50: r"/oh/htom/.*_(center|offcenter)", 45: r"/oh/ltom/.*_(center|offcenter)", 42: r"/oh/hh/.*hh_closed",
        44: r"/oh/hh/.*hh_pedal", 46: r"/oh/hh/.*hh_(open|half)", 49: r"/oh/crash/.*crash_crash", 57: r"/oh/crash/.*sizzle",
        51: r"/oh/ride/.*ride_ride", 53: r"/oh/ride/.*ride_bell",
    },
    "gogodze": {
        36: r"oh_mic/ks_", 38: r"oh_mic/s[ce]_", 37: r"oh_mic/ss_", 50: r"oh_mic/th_", 47: r"oh_mic/tm_", 41: r"oh_mic/tl_",
        42: r"oh_mic/h[ct]_", 44: r"oh_mic/hf_", 46: r"oh_mic/h[oh]_",
    },
    "muldjord": {
        36: r"/Kdrum[LR]/.*-OHL", 38: r"/Snare/.*-OHL", 50: r"/Tom1/.*-OHL", 48: r"/Tom2/.*-OHL", 45: r"/Tom3/.*-OHL",
        41: r"/Tom4/.*-OHL", 42: r"/HihatClosed/.*-OHL", 46: r"/HihatOpen/.*-OHL", 49: r"/CrashL/.*-OHL", 57: r"/CrashR/.*-OHL",
        51: r"/Ride[LR]/.*-OHL", 53: r"/Ride[LR]Bell/.*-OHL",
    },
    "drs": {
        36: r"/Kdrum_with(out)?_contact/.*-OHL", 38: r"/Snare/.*-OHL", 37: r"/Snare_rim/.*-OHL", 50: r"/Tom1/.*-OHL",
        47: r"/Tom2/.*-OHL", 41: r"/Tom3/.*-OHL", 42: r"/Hihat_closed(_shank)?/.*-OHL", 44: r"/Hihat_foot/.*-OHL",
        46: r"/Hihat_(open|open_tip|semi_open)/.*-OHL", 49: r"/Crash_left_(shank|tip)/.*-OHL",
        57: r"/Crash_right_(shank|tip)/.*-OHL", 51: r"/Ride_(tip|shank)/.*-OHL", 53: r"/Ride_(tip|shank)_bell/.*-OHL",
    },
}  # fmt: skip
_NEAR = {"virtuosity": ("mid", "kickmic", "snaremic", "room"), "rusty": ("kick", "top", "cl", "sn"), "unruly": ("in", "out", "cl", "top"), "gogodze": ("front", "kick", "snare", "side")}  # fmt: skip
# In the last two kits every microphone heard every drum: the room and the drum's own are used.
_OWN = {"KdrumL": ("KdrumL",), "KdrumR": ("KdrumR",), "Kdrum": ("Kdrum_back", "Kdrum_front"), "Snare": ("Snare_top",), "Hihat": ("Hihat",), "Ride": ("Ride", "RideL")}  # fmt: skip
_NO_CYMBALS = {"gogodze": "unruly"}  # and whose stand in
# What stands in for a drum that a kit lacks.
_LIKE = {
    35: (36,), 37: (38,), 39: (38,), 40: (38,), 41: (45,), 43: (41, 45), 45: (47, 41), 47: (45,), 48: (50, 47, 45), 50: (48, 47, 45),
    44: (42,), 54: (42,), 70: (42,), 53: (51,), 57: (49,),
}  # fmt: skip
_LOUD = {36: 1.5, 38: 1.7, 37: 1.0, 40: 1.8, 42: 0.3, 44: 0.22, 46: 0.42, 51: 0.4, 53: 0.5, 49: 0.8, 57: 0.8}
_TOM = 1.4


def _heard_by(kit: str, path: str) -> list[str]:
    """The same stroke as every other microphone has it."""
    if kit == "swirly":
        return [path.replace("/wet/", "/"), path.replace("/wet/", "/wetter/")]
    if kit == "gogodze":
        return [path.replace("oh_mic", f"{near}_mic") for near in _NEAR[kit]]
    if kit in ("muldjord", "drs"):
        drum = Path(path).parent.name
        own = (drum,) if drum.startswith("Tom") else next((names for start, names in _OWN.items() if drum.startswith(start)), ())
        return [path.replace("-OHL", f"-{near}") for near in ("AmbL", *own)]
    if kit == "virtuosity":
        return [path.replace("/oh/", f"/{near}/").replace("/oh_", f"/{near}_") for near in _NEAR[kit]]
    return [re.sub(r"/ohl?/", f"/{near}/", path, count=1) for near in _NEAR[kit]]


def _read(path: Path) -> np.ndarray:
    audio, rate = sf.read(path, dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    return audio if rate == RATE else resample_poly(audio, RATE, rate).astype(np.float32)


def _stroke(kit: str, path: Path) -> tuple[float, list[np.ndarray]] | None:
    """How loud a stroke is, and what each microphone has of it, all beginning at the hit."""
    heard = [_read(Path(name)) for name in [str(path), *_heard_by(kit, str(path))] if Path(name).is_file()]
    size = min(map(len, heard))
    heard = [audio[:size] for audio in heard]
    first = min(int(np.argmax(np.abs(audio) > 0.25 * np.abs(audio).max())) for audio in heard)
    heard = [audio[max(0, first - 130) : first + int(SECONDS * RATE)].copy() for audio in heard]
    loud = float(np.abs(heard[0]).max())
    if loud < 1e-5:
        return None
    ends = np.minimum(np.linspace(0, 1, 60), 1)
    for audio in heard:
        audio[:60] *= ends[: len(audio[:60])]
        audio[-2_000:] *= np.linspace(1, 0, len(audio[-2_000:]))
    return loud, heard


def load(folder: Path, wanted: Sequence[str] = KITS) -> dict[str, dict[int, list[list[np.ndarray]]]]:
    """Kit -> General MIDI note -> strokes from soft to loud -> microphones, the first the distant one."""
    kits = {}
    for kit in dict.fromkeys([*wanted, *(_NO_CYMBALS[kit] for kit in wanted if kit in _NO_CYMBALS)]):
        samples = sorted((folder / _FOLDERS[kit]).rglob("*.*"))
        kits[kit] = {}
        for pitch, name in _STROKES[kit].items():
            paths = [path for path in samples if path.suffix in (".wav", ".flac") and re.search(name, str(path)) and not re.search(r"_rr([3-9]|1\d)", path.name)]
            strokes = sorted(filter(None, (_stroke(kit, path) for path in paths)), key=lambda stroke: stroke[0])
            if not strokes:
                raise SystemExit(f"No samples of {name} in {folder / _FOLDERS[kit]}")
            microphones = min(len(heard) for _, heard in strokes)
            tops = [max(float(np.abs(heard[m]).max()) for _, heard in strokes) for m in range(microphones)]
            # Half of the difference between soft and loud is kept: a drummer's velocity adds the rest.
            kits[kit][pitch] = [
                [(heard[m] / tops[m] / max(0.02, loud / strokes[-1][0]) ** 0.5).astype(np.float16) for m in range(microphones)]
                for loud, heard in strokes
            ]
    for kit, other in _NO_CYMBALS.items():
        if kit in kits:
            kits[kit] |= {pitch: kits[other][pitch] for pitch in (49, 51, 53)}
    return kits


class _Bent:
    """A kit whose hi-hats and cymbals fade faster or slower than they did."""

    def __init__(self, kit: dict[int, list[list[np.ndarray]]], pick: np.random.Generator) -> None:
        between = lambda low, high: float(np.exp(pick.uniform(np.log(low), np.log(high))))  # noqa: E731
        self.kit, closed = kit, between(0.5, 1.3)
        self.pace = {42: closed, 46: between(0.7, 1.5), 44: closed, **{pitch: between(0.7, 1.4) for pitch in (49, 51, 53, 57)}}

    def __contains__(self, pitch: int) -> bool:
        return pitch in self.kit

    def __getitem__(self, pitch: int) -> list[list[np.ndarray]] | _BentStrokes:
        return _BentStrokes(self.kit[pitch], self.pace[pitch]) if pitch in self.pace else self.kit[pitch]


class _BentStrokes:
    """The strokes of one cymbal, bent when they are asked for."""

    def __init__(self, strokes: list[list[np.ndarray]], pace: float) -> None:
        self.strokes, self.pace = strokes, pace

    def __len__(self) -> int:
        return len(self.strokes)

    def __getitem__(self, layer: int) -> list[np.ndarray]:
        return [_faded(heard.astype(float), self.pace) for heard in self.strokes[layer]]


def _faded(sound: np.ndarray, pace: float) -> np.ndarray:
    """The sound with a fading ``pace`` times as fast in dB, down to 50 dB below its loudest."""
    total = np.cumsum(np.pad(sound * sound, (442, 441)))
    level = np.sqrt(np.maximum(0, total[882:] - total[:-882])[: len(sound)] / 882) + 1e-9
    level = np.pad(level, (0, len(sound) - len(level)), mode="edge")
    loudest = int(np.argmax(level[:8_820]))
    level = np.maximum.accumulate(level[::-1])[::-1] / level[loudest]
    level[:loudest] = 1
    return sound * np.clip(level, 10**-2.5, 1) ** (pace - 1)


def play(
    kit: dict[int, list[list[np.ndarray]]], audio: np.ndarray, hits: list[tuple[float, int, int]], pick: np.random.Generator,
    bend: float = 0.0,
) -> None:
    """Add the hits, as (seconds, General MIDI note, velocity), to the audio.

    With a chance of ``bend`` the hi-hats and cymbals fade at another pace than those of the kit.
    """
    if bend and pick.random() < bend:
        kit = _Bent(kit, pick)
    distant = pick.choice((0.0, 0.15, 0.5, 1.0), p=(0.15, 0.35, 0.3, 0.2))  # 1: only the microphones above the kit
    tune = float(np.exp(pick.uniform(-0.22, 0.22))) if pick.random() < 0.7 else 1.0
    group, balance, damp, shelf, colour = {}, {}, {}, {}, {}
    ready: dict[tuple[int, int], np.ndarray] = {}
    closes = np.array(sorted(time for time, pitch, _ in hits if pitch in (42, 44, 46)))
    for time, pitch, velocity in hits:
        own = next(note for note in (pitch, *_LIKE.get(pitch, ())) if note in kit)
        drum = "hat" if own in (42, 44, 46) else "cymbal" if own in (49, 51, 53, 57) else own if own in (36, 38) else "other"
        if drum not in balance:
            group[drum] = 10 ** (pick.uniform(-5, 5) / 20)
            balance[drum] = pick.uniform(0, 1, 6) ** 2 + 0.02
            damp[drum] = pick.uniform(0.05, 0.4) if pick.random() < 0.3 and drum not in ("hat", "cymbal") else None
            shelf[drum] = pick.uniform(-0.6, 0.6)
            colour[drum] = int(pick.integers(1 << 30)) if pick.random() < 0.6 else None
        strokes = kit[own]
        layer = int(np.clip((velocity / 127) ** 1.3 * len(strokes) + pick.normal(0, 0.6), 0, len(strokes) - 1))
        if (own, layer) not in ready:
            heard = strokes[layer]
            shares = np.array([distant, *(1 - distant) * balance[drum][: len(heard) - 1]]) if len(heard) > 1 else np.ones(1)
            sound = sum(share / max(1e-6, shares.sum()) * near for share, near in zip(shares, heard))
            sound = sound + shelf[drum] * np.diff(sound, prepend=0.0) * 2  # duller or brighter
            if colour[drum] is not None:
                sound = studio.tone(sound, RATE, np.random.default_rng(colour[drum]), 7)
            if tune != 1.0:
                sound = np.interp(np.arange(0, len(sound) - 1, tune), np.arange(len(sound)), sound)
            if damp[drum]:
                sound = sound * np.exp(-np.arange(len(sound)) / RATE / damp[drum])
            ready[own, layer] = sound
        sound = ready[own, layer]
        if own == 46:  # the next stroke on the hi-hat closes it
            after = closes[closes > time + 0.01]
            stop = int((after[0] - time) * RATE) if len(after) else len(sound)
            if stop < len(sound):
                sound = sound.copy()
                sound[stop:] *= np.exp(-np.arange(len(sound) - stop) / (0.01 * RATE))
        first = int(time * RATE)
        sound = sound[: max(0, len(audio) - first)]
        audio[first : first + len(sound)] += sound * _LOUD.get(own, _TOM) * group[drum] * (0.35 + 0.65 * velocity / 127)
