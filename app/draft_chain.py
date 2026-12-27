"""One action that drafts a whole score: every stage in order, on its own.

A musician should not have to press Separate, Transcribe, Interpret,
Harmonize and Build score in the right order. A draft chain runs those stages
one after another in the background for one recording:

- it waits for source preparation and audio analysis to finish;
- a stage that already finished is reused, unless an earlier stage in the same
  chain ran again, in which case everything after it runs again too;
- optional stages (stem separation, interpretation, harmony) may fail or be
  skipped without stopping the chain; the score is then built from what exists;
- required stages (transcription, score) stop the chain when they fail;
- each stage keeps its own saved results and retry behaviour exactly as when
  it is started by hand.

Recordings are drafted one at a time. Four songs started together took 216
seconds and 2.8 GB of memory, one after another 158 seconds and 1.2 GB, and
the first score was there after 42 seconds instead of 202. The next one is the
first in the line whose audio is ready. Those that wait hold no thread: whoever
finds nobody at work drafts until the line is empty.

The chain itself keeps no files. Its progress lives in memory, so after a
restart it simply shows as not running; every stage it finished stays saved.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from typing import Any

OUTCOMES = frozenset({"ran", "reused", "skipped", "failed"})
_POLL_SECONDS = 1.0


@dataclass(frozen=True)
class StepResult:
    outcome: str
    note: str | None = None

    def __post_init__(self) -> None:
        if self.outcome not in OUTCOMES:
            raise ValueError(f"Unknown step outcome: {self.outcome}")


@dataclass(frozen=True)
class DraftStep:
    """One stage of the chain.

    ``run(job_id, force)`` starts the stage, waits for it to finish, and
    reports what happened. ``force`` is true when an earlier stage in this
    chain ran again, so saved results of this stage are out of date.
    """

    key: str
    label: str
    required: bool
    run: Callable[[str, bool], StepResult]


@dataclass(frozen=True)
class _Place:
    """One recording in the line."""

    job_id: str
    steps: Sequence[DraftStep]
    readiness: Callable[[str], tuple[str, str | None]]
    deadline: float


_AUDIO_FIRST = "The audio is made ready first; the score follows by itself."


def _others_first(ahead: int) -> str:
    who = "Another recording is" if ahead == 1 else f"{ahead} other recordings are"
    return f"{who} drafted first; this one follows by itself."


class OneByOne:
    """Does pieces of work in the order they come, without holding a thread for those that wait."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._line: deque[Callable[[], None]] = deque()
        self._at_work = False

    @property
    def at_work(self) -> bool:
        with self._lock:
            return self._at_work

    def run(self, work: Callable[..., None], *arguments: Any) -> None:
        """Do this now, and what comes meanwhile after it, or leave it to whoever is at work."""
        with self._lock:
            self._line.append(partial(work, *arguments))
            if self._at_work:
                return
            self._at_work = True
        while True:
            with self._lock:
                if not self._line:
                    self._at_work = False
                    return
                following = self._line.popleft()
            try:
                following()
            except Exception:
                logging.exception("Work on a recording stopped unexpectedly")
            except BaseException:
                with self._lock:
                    self._at_work = False
                raise


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DraftTracker:
    """Starts draft chains and remembers their progress, one chain per recording."""

    def __init__(
        self, *, sleep: Callable[[float], None] = time.sleep, on_turn: Callable[[str], None] = lambda _job_id: None
    ) -> None:
        """``on_turn(job_id)`` is told that a recording no longer waits, before anything is done with it."""
        self._on_turn = on_turn
        self._lock = threading.Lock()
        self._chains: dict[str, dict[str, Any]] = {}
        self._line: list[_Place] = []
        self._drafting = False  # whoever is at work may also only wait for audio
        self._at_work = False
        self._sleep = sleep

    def is_running(self, job_id: str) -> bool:
        with self._lock:
            chain = self._chains.get(job_id)
            return bool(chain and chain["state"] in {"waiting", "running"})

    def is_at_work(self, job_id: str) -> bool:
        """Is this the recording that is drafted now, and not one that waits?"""
        with self._lock:
            chain = self._chains.get(job_id)
            return bool(chain and chain["state"] == "running")

    def claim(self, job_id: str, steps: Sequence[DraftStep]) -> bool:
        """Reserve the chain for a recording. False when one is already running."""
        with self._lock:
            chain = self._chains.get(job_id)
            if chain and chain["state"] in {"waiting", "running"}:
                return False
            self._chains[job_id] = {
                "state": "waiting",
                "step": None,
                "message": _AUDIO_FIRST,
                "startedAt": _now(),
                "finishedAt": None,
                "steps": [
                    {"key": step.key, "label": step.label, "outcome": None, "note": None}
                    for step in steps
                ],
            }
            return True

    def status(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            chain = self._chains.get(job_id)
            if chain is None:
                return None
            return {
                **{key: value for key, value in chain.items() if key != "steps"},
                "steps": [dict(step) for step in chain["steps"]],
            }

    def forget(self, job_id: str) -> None:
        with self._lock:
            self._chains.pop(job_id, None)
            self._line = [place for place in self._line if place.job_id != job_id]
            self._say_places()

    def _update(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            chain = self._chains.get(job_id)
            if chain is not None:
                chain.update(fields)

    def _record_step(self, job_id: str, index: int, outcome: str | None, note: str | None) -> None:
        with self._lock:
            chain = self._chains.get(job_id)
            if chain is not None:
                chain["steps"][index].update(outcome=outcome, note=note)

    def run(
        self,
        job_id: str,
        steps: Sequence[DraftStep],
        *,
        readiness: Callable[[str], tuple[str, str | None]],
        timeout_seconds: float,
        next_in_line: bool = False,
    ) -> None:
        """Run a claimed chain to the end, or leave it to the thread that already drafts. Never raises.

        ``readiness(job_id)`` returns ``("ready", None)``, ``("waiting", None)``
        or ``("failed", message)`` for source preparation and analysis.
        ``next_in_line`` is for a recording whose score somebody waits to see
        again: only the one that is drafted now goes before it.
        """
        if self.line_up(job_id, steps, readiness=readiness, timeout_seconds=timeout_seconds, next_in_line=next_in_line):
            self.work()

    def line_up(
        self,
        job_id: str,
        steps: Sequence[DraftStep],
        *,
        readiness: Callable[[str], tuple[str, str | None]],
        timeout_seconds: float,
        next_in_line: bool = False,
    ) -> bool:
        """Give a claimed chain its place. True when nobody is at work and :meth:`work` has to be called."""
        place = _Place(job_id, steps, readiness, time.monotonic() + max(0.0, timeout_seconds))
        with self._lock:
            self._line.insert(0 if next_in_line else len(self._line), place)
            others_at_work = self._at_work
            self._at_work = True
            self._say_places()
        return not others_at_work

    def work(self) -> None:
        """Draft until the line is empty."""
        try:
            while (following := self._following()) is not None:
                self._draft(*following)
        except BaseException:
            with self._lock:
                self._at_work = self._drafting = False
            raise

    def _say_places(self) -> None:
        for ahead, place in enumerate(self._line, start=int(self._drafting)):
            chain = self._chains.get(place.job_id)
            if chain is not None:
                chain["message"] = _others_first(ahead) if ahead else _AUDIO_FIRST

    def _following(self) -> tuple[_Place, str | None] | None:
        """The first in the line that need not wait any longer, with the reason if it cannot be drafted."""
        while True:
            with self._lock:
                self._drafting = False
                if not self._line:
                    self._at_work = False
                    return None
                self._say_places()
                line = list(self._line)
            for place in line:
                try:
                    state, reason = place.readiness(place.job_id)
                except Exception:
                    logging.exception("Whether job %s is ready could not be found out", place.job_id)
                    state, reason = "failed", None
                if state == "waiting":
                    if time.monotonic() < place.deadline:
                        continue
                    state, reason = "failed", "Preparing and analysing the recording took too long; try again."
                if state == "failed":
                    reason = reason or "The recording could not be prepared or analysed."
                with self._lock:
                    if place not in self._line:
                        break  # deleted meanwhile
                    self._line.remove(place)
                    self._drafting = state == "ready"
                    if self._drafting and place.job_id in self._chains:
                        self._chains[place.job_id]["state"] = "running"
                    self._say_places()
                return place, reason if state == "failed" else None
            else:
                self._sleep(_POLL_SECONDS)

    def _draft(self, place: _Place, reason: str | None) -> None:
        try:
            self._on_turn(place.job_id)
        except Exception:
            logging.exception("That the turn of job %s has come could not be noted", place.job_id)
        if reason is not None:
            self._update(place.job_id, state="failed", message=reason, finishedAt=_now())
            return
        try:
            self._run(place.job_id, place.steps)
        except Exception:  # the chain is a background task; it must not escape
            logging.exception("The draft chain stopped unexpectedly for job %s", place.job_id)
            self._update(
                place.job_id,
                state="failed",
                step=None,
                message="Drafting stopped unexpectedly. Saved results are kept; try again.",
                finishedAt=_now(),
            )

    def _run(self, job_id: str, steps: Sequence[DraftStep]) -> None:
        self._update(job_id, state="running")
        force = False
        notes: list[str] = []
        for index, step in enumerate(steps):
            self._update(job_id, step=step.key, message=f"{step.label}…")
            try:
                result = step.run(job_id, force)
            except Exception:
                logging.exception("Draft step %s failed for job %s", step.key, job_id)
                result = StepResult("failed", f"{step.label} stopped unexpectedly.")
            self._record_step(job_id, index, result.outcome, result.note)
            if result.outcome == "ran":
                force = True
            if result.outcome == "failed":
                if step.required:
                    self._update(
                        job_id,
                        state="failed",
                        step=step.key,
                        message=(result.note or f"{step.label} could not be completed.")
                        + " Earlier results are kept; try again.",
                        finishedAt=_now(),
                    )
                    return
            if result.outcome in {"failed", "skipped"} and result.note:
                notes.append(result.note)
        summary = "The draft score is ready to review."
        if notes:
            summary += " " + " ".join(notes)
        self._update(job_id, state="completed", step=None, message=summary, finishedAt=_now())


def wait_for_status(
    get_status: Callable[[], Mapping[str, Any] | None],
    field: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
    timeout_seconds: float = 7200.0,
) -> str | None:
    """Poll a job record until ``field`` leaves ``processing``; return the final value."""
    deadline = time.monotonic() + timeout_seconds
    while True:
        record = get_status()
        value = record.get(field) if record else None
        if value != "processing":
            return value
        if time.monotonic() >= deadline:
            return "processing"
        sleep(_POLL_SECONDS)


__all__ = ["DraftStep", "DraftTracker", "OUTCOMES", "OneByOne", "StepResult", "wait_for_status"]
