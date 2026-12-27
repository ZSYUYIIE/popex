"""Recordings are made ready and drafted one after another, and those that wait hold nothing up (Cycle 295)."""

from __future__ import annotations

import json
import threading

import pytest

from app import db
from app.draft_chain import DraftStep, DraftTracker, OneByOne, StepResult
from test_frontend_score import _run_node
from test_harmony_api import create_job, make_settings
from test_score_corrections import build, client_for
from test_score_percussion import create_drum_job

A, B, C, D = (letter * 32 for letter in "abcd")


class Studio:
    """Drafts that go on when the test says so."""

    def __init__(self) -> None:
        self.tracker = DraftTracker(sleep=lambda _seconds: self.pause.wait(0.005))
        self.pause = threading.Event()
        self.drafted: list[str] = []
        self.together = self.most_together = 0
        self.started, self.go_on = threading.Semaphore(0), threading.Semaphore(0)
        self.states: dict[str, tuple[str, str | None]] = {}
        self.threads: list[threading.Thread] = []

    def _step(self, job_id: str, _force: bool) -> StepResult:
        self.together += 1
        self.most_together = max(self.most_together, self.together)
        self.drafted.append(job_id)
        self.started.release()
        assert self.go_on.acquire(timeout=10)
        self.together -= 1
        return StepResult("ran")

    def add(self, job_id: str, **options) -> threading.Thread:
        steps = [DraftStep("score", "Writing the score", True, self._step)]
        assert self.tracker.claim(job_id, steps)
        thread = threading.Thread(
            target=self.tracker.run, args=(job_id, steps), daemon=True,
            kwargs={"readiness": lambda job: self.states.get(job, ("ready", None)), "timeout_seconds": 60, **options},
        )
        thread.start()
        self.threads.append(thread)
        return thread

    def say(self, job_id: str) -> str:
        return self.tracker.status(job_id)["message"]

    def finish(self, count: int) -> None:
        for _ in range(count):
            self.go_on.release()
        self.threads[0].join(10)
        assert not self.threads[0].is_alive()


@pytest.fixture
def studio():
    return Studio()


def test_one_draft_at_a_time_in_the_order_they_came(studio):
    studio.add(A)
    assert studio.started.acquire(timeout=10)
    for job_id in (B, C, D):
        studio.add(job_id).join(10)  # it only takes a place: no thread stays behind
    assert not any(thread.is_alive() for thread in studio.threads[1:])
    assert studio.say(B) == "Another recording is drafted first; this one follows by itself."
    assert studio.say(D) == "3 other recordings are drafted first; this one follows by itself."
    assert studio.tracker.is_running(D) and not studio.tracker.is_at_work(D) and studio.tracker.is_at_work(A)
    studio.go_on.release()
    assert studio.started.acquire(timeout=10)
    assert studio.tracker.is_at_work(B) and studio.say(D).startswith("2 other")
    studio.finish(3)
    assert studio.drafted == [A, B, C, D] and studio.most_together == 1
    assert {studio.tracker.status(job_id)["state"] for job_id in (A, B, C, D)} == {"completed"}
    # and the next one finds nobody at work
    studio.go_on.release()
    studio.add(A).join(10)
    assert studio.drafted[-1] == A


def test_a_score_that_is_drafted_again_goes_next(studio):
    studio.add(A)
    assert studio.started.acquire(timeout=10)
    studio.add(B).join(10)
    studio.add(C, next_in_line=True).join(10)
    assert studio.say(C).startswith("Another recording") and studio.say(B).startswith("2 other")
    studio.finish(3)
    assert studio.drafted == [A, C, B]


def test_a_recording_that_is_not_ready_holds_nobody_up(studio):
    studio.states[A] = ("waiting", None)
    studio.add(A)
    studio.add(B).join(10)
    assert studio.started.acquire(timeout=10)
    assert studio.drafted == [B]
    studio.states[A] = ("ready", None)
    studio.finish(2)
    assert studio.drafted == [B, A]


def test_one_that_cannot_be_drafted_lets_the_others_go_on(studio):
    studio.add(A)
    assert studio.started.acquire(timeout=10)
    studio.states[B] = ("failed", "The recording could not be prepared, so no score was drafted.")
    studio.add(B).join(10)
    studio.add(C).join(10)
    studio.finish(2)
    assert studio.drafted == [A, C]
    assert studio.tracker.status(B)["state"] == "failed" and "could not be prepared" in studio.say(B)


def test_a_waiting_recording_can_leave_the_line(studio):
    studio.add(A)
    assert studio.started.acquire(timeout=10)
    studio.add(B).join(10)
    studio.add(C).join(10)
    studio.tracker.forget(B)
    assert studio.say(C).startswith("Another recording")
    studio.finish(2)
    assert studio.drafted == [A, C] and studio.tracker.status(B) is None


def test_work_goes_on_after_a_piece_that_breaks():
    done, line = [], OneByOne()

    def work(number: int) -> None:
        if number == 0:
            line.run(work, 1)  # comes while this one is at work, so it is left to it
            line.run(work, 2)
            assert done == []
        done.append(number)
        if number == 1:
            raise RuntimeError("broken")

    line.run(work, 0)
    assert done == [0, 1, 2]
    line.run(work, 3)
    assert done[-1] == 3


def test_a_waiting_recording_can_be_deleted_and_a_drafted_one_cannot(tmp_path):
    settings = make_settings(tmp_path)
    client = client_for(settings)
    waiting, working = create_job(settings), create_drum_job(settings)
    tracker = client.app.state.draft_tracker
    steps = [DraftStep("score", "Writing the score", True, lambda *_: StepResult("ran"))]
    assert tracker.claim(waiting, steps) and tracker.claim(working, steps)
    tracker._update(working, state="running")
    assert client.delete(f"/api/jobs/{working}").status_code == 409
    assert client.delete(f"/api/jobs/{waiting}").status_code == 200
    assert db.get_job(settings.database_path, waiting) is None and tracker.status(waiting) is None


def test_the_api_puts_a_finished_score_first(tmp_path, monkeypatch):
    settings = make_settings(tmp_path)
    client = client_for(settings)
    new, old = create_job(settings), create_drum_job(settings)
    build(client, old)
    asked = {}
    monkeypatch.setattr(DraftTracker, "run", lambda self, job_id, steps, **options: asked.update({job_id: options["next_in_line"]}))
    for job_id in (new, old):
        assert client.post(f"/api/jobs/{job_id}/draft").status_code == 202
    assert asked == {new: False, old: True}


def test_a_file_says_that_it_waits_only_when_it_does(tmp_path, monkeypatch):
    monkeypatch.setattr(OneByOne, "run", lambda *_: None)
    stages = []
    with client_for(make_settings(tmp_path)) as client:
        for at_work in (False, True):
            monkeypatch.setattr(OneByOne, "at_work", at_work)
            response = client.post("/api/uploads", files={"file": ("song.wav", b"RIFF" * (9 + at_work), "audio/wav")})
            stages.append(response.json()["stage"])
    assert stages == ["importing", "queued"]


def test_the_card_says_that_it_waits():
    job = {
        "id": "s", "title": "Song", "status": "completed", "preparation": {"status": "completed"}, "analysis": {"status": "completed"},
        "draft": {"running": True, "progress": {"state": "waiting", "step": None, "message": "2 other recordings are drafted first; this one follows by itself.", "steps": [{"key": "score", "label": "Writing the score"}]}},
    }
    page = _run_node(f"""
const job={json.dumps(job)};const waits=t.deriveState(job).label,html=t.renderDraft(job);job.draft.progress.state="running";
const upload={{...job,status:"processing",stage:"queued",progress:15,preparation:{{status:"processing"}},analysis:{{status:"not_started"}}}},queued=t.renderJob(upload);
console.log(JSON.stringify({{waits,html,runs:t.deriveState(job).label,queued,reads:t.renderJob({{...upload,stage:"importing"}})}}));
""")
    assert page["waits"] == "Waiting for its turn" and page["runs"] != page["waits"]
    assert "2 other recordings are drafted first" in page["html"] and "draft-step" not in page["html"]
    assert "Waiting for its turn" in page["queued"] and "<progress" not in page["queued"]
    assert "Getting the audio ready" in page["reads"] and "<progress" in page["reads"]
