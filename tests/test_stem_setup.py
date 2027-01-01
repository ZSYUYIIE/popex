"""Stem separation is found where its installer puts it, and the page says how to set it up (cycle 70)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import config
from app.config import Settings, installed_separation_runtime, separation_setup_command
from app.main import create_app
from test_frontend_score import _run_node
from test_harmony_api import make_settings


def linux_runtime(home: Path) -> Path:
    root = home / ".local" / "share" / "popex" / "runtimes" / config.LINUX_RUNTIME_PROFILE
    (root / "venv" / "bin").mkdir(parents=True)
    (root / "venv" / "bin" / "popex-demucs-worker").write_text("#!/bin/sh\n")
    (root / "runtime-lock.json").write_text("{}")
    return root


def test_a_runtime_in_the_installers_default_folder_is_found(tmp_path: Path):
    root = linux_runtime(tmp_path)
    found = installed_separation_runtime({"HOME": str(tmp_path)}, "linux", "x86_64")
    assert found == {
        "worker": (root / "venv" / "bin" / "popex-demucs-worker").resolve(),
        "lock": (root / "runtime-lock.json").resolve(),
        "profile": "linux-x86_64-cpu-cpython313",
    }
    # XDG_DATA_HOME and the installer's own override move the folder.
    assert installed_separation_runtime({"XDG_DATA_HOME": str(tmp_path / "elsewhere"), "HOME": str(tmp_path)},
                                        "linux", "x86_64") is None
    assert installed_separation_runtime({"POPEX_DEMUCS_LINUX_CPU_DIR": str(root)}, "linux", "x86_64")["profile"]


def test_windows_layout_and_unsupported_computers(tmp_path: Path):
    root = tmp_path / "PopEx" / "runtimes" / config.WINDOWS_RUNTIME_PROFILE
    (root / "venv" / "Scripts").mkdir(parents=True)
    (root / "venv" / "Scripts" / "popex-demucs-worker.exe").write_text("x")
    assert installed_separation_runtime({"LOCALAPPDATA": str(tmp_path)}, "win32", "AMD64") is None  # no lock yet
    (root / "runtime-lock.json").write_text("{}")
    assert installed_separation_runtime({"LOCALAPPDATA": str(tmp_path)}, "win32", "AMD64")["profile"] == (
        "windows-x86_64-cpu-cpython313"
    )
    assert installed_separation_runtime({"LOCALAPPDATA": str(tmp_path)}, "win32", "ARM64") is None
    assert installed_separation_runtime({"HOME": str(tmp_path)}, "darwin", "x86_64") is None
    assert separation_setup_command("win32", "AMD64") == r"pwsh -File scripts\install_demucs_windows_cpu.ps1"
    assert separation_setup_command("linux", "x86_64") == "bash scripts/install_demucs_linux_cpu.sh"
    assert separation_setup_command("darwin", "arm64") is None


def test_a_found_runtime_turns_separation_on_unless_explicitly_off(tmp_path: Path, monkeypatch):
    root = linux_runtime(tmp_path)
    detected = {"worker": root / "venv" / "bin" / "popex-demucs-worker", "lock": root / "runtime-lock.json",
                "profile": config.LINUX_RUNTIME_PROFILE}
    monkeypatch.setattr(config, "installed_separation_runtime", lambda *args, **kwargs: detected)
    monkeypatch.setenv("POPEX_DATA_DIR", str(tmp_path / "data"))
    for name in ("STEM_SEPARATION_ENABLED", "STEM_SEPARATION_WORKER_EXECUTABLE", "STEM_SEPARATION_RUNTIME_LOCK",
                 "STEM_SEPARATION_RUNTIME_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings.from_env()
    assert settings.stem_separation_enabled is True and settings.stem_separation_detected is True
    assert settings.stem_separation_worker_executable == detected["worker"]
    assert settings.stem_separation_runtime_profile == config.LINUX_RUNTIME_PROFILE
    monkeypatch.setenv("STEM_SEPARATION_ENABLED", "false")
    off = Settings.from_env()
    assert off.stem_separation_enabled is False and off.stem_separation_detected is False
    monkeypatch.setenv("STEM_SEPARATION_ENABLED", "true")
    monkeypatch.setenv("STEM_SEPARATION_RUNTIME_PROFILE", "custom-profile")
    explicit = Settings.from_env()
    assert explicit.stem_separation_enabled is True and explicit.stem_separation_detected is False
    assert explicit.stem_separation_runtime_profile == "custom-profile"


def test_health_reports_how_to_set_up_separation_without_paths(tmp_path: Path):
    with TestClient(create_app(make_settings(tmp_path))) as client:
        body = client.get("/api/health").json()
    setup = body["stemSeparation"]
    assert set(setup) == {"enabled", "foundAutomatically", "setupCommand"}
    assert setup["enabled"] is False and setup["foundAutomatically"] is False
    assert setup["setupCommand"] is None or setup["setupCommand"].startswith(("bash scripts/", "pwsh -File scripts"))
    assert "status" in body and "stemSeparation" not in body["dependencies"]  # never part of the health status


def run_panel(setup, **job):
    job = {
        "id": "j", "title": "Song", "status": "completed", "files": [], "analysis": {"status": "completed"},
        "score": {"status": "completed", "available": True}, "draft": {"canStart": True, "startUrl": "/api/jobs/j/draft"}, **job,
    }  # fmt: skip
    return _run_node(
        f"""
t.setFetch(async url=>{{if(url==="/api/health")return {{ok:true,status:200,json:async()=>({{status:"ok",dependencies:{{}},stemSeparation:{json.dumps(setup)}}})}};return {{ok:true,status:200,json:async()=>[]}};}});
await t.loadSeparationSetup();
const job={json.dumps(job)};
console.log(JSON.stringify({{draft:t.renderJob(job),details:t.renderJobDetails(job,[])}}));
"""
    )


OFF = {"enabled": False, "foundAutomatically": False, "setupCommand": "bash scripts/install_demucs_linux_cpu.sh"}
PANEL = '<span class="job-details-title">Set up instrument separation</span>'


def test_the_draft_says_how_to_set_up_separation() -> None:
    page = run_panel(OFF)
    html = page["draft"]
    assert html.index("Open notation") < html.index("Draft again</button>") < html.index(PANEL)
    assert '<details class="draft-again stem-setup" data-open-key="stems-j">' in html  # closed, and kept open across updates
    assert "<code>bash scripts/install_demucs_linux_cpu.sh</code>" in html and 'data-action="copy-setup"' in html
    assert "Separate the instruments first" in html and "downloads the separation model once" in html
    assert PANEL not in page["details"]  # said once
    unsupported = run_panel({**OFF, "setupCommand": None})["draft"]
    assert "No ready-made separation setup exists for this computer yet" in unsupported and "copy-setup" not in unsupported


def test_the_setup_is_not_offered_where_it_does_not_help() -> None:
    assert PANEL not in run_panel({"enabled": True, "foundAutomatically": True, "setupCommand": None})["draft"]
    assert PANEL not in run_panel(OFF, separation={"status": "completed"})["draft"]
    running = {"canStart": False, "running": True, "progress": {"state": "running", "step": "score", "steps": []}}
    assert PANEL not in run_panel(OFF, score={"status": "processing"}, draft=running)["draft"]
    assert PANEL in run_panel(OFF, score={"status": "not_started"})["draft"]


def test_the_message_under_the_form_goes_when_the_draft_is_done() -> None:
    result = _run_node(
        """
const form=t.getElement("#upload-message"),said=[],job=(...rest)=>[{id:"a",status:"completed",...Object.assign({},...rest)}];
t.sayStarted(form,{id:"a"},"PopEx is drafting the score.");
for(const jobs of [job({status:"queued"}),job({draft:{running:true}}),job({draft:{running:false}})]){t.clearStarted(jobs);said.push(form.textContent)}
t.sayStarted(form,{id:"a"},"PopEx is drafting the score.");form.textContent="Other.wav is selected";t.clearStarted(job());said.push(form.textContent);
t.sayStarted(form,{id:"gone"},"PopEx is drafting the score.");t.clearStarted(job());said.push(form.textContent);
console.log(JSON.stringify({said}));
"""
    )
    drafting = "PopEx is drafting the score."
    assert result["said"] == [drafting, drafting, "", "Other.wav is selected", ""]
