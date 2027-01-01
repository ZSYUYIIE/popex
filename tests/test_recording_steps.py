"""The steps behind a draft, one plain line each on the page of a recording."""

from __future__ import annotations

import json

from test_frontend_harmony import APP_JS, _run_node

KEYS = ("analysis", "transcription", "interpretation", "harmony")


def _lines(**steps) -> dict:
    jobs = json.dumps({name: {"id": "job", "title": "Song", "preparation_status": "completed", "normalized_file_name": "a.wav", **job} for name, job in steps.items()})
    return _run_node(f"""
const steps={jobs},html={{}};
for(const [name,job] of Object.entries(steps))html[name]=["analysis","transcription","interpretation","harmony"].map(key=>renderStep(job,key)).join("");
console.log(JSON.stringify(html));""")


def test_a_finished_draft_shows_four_short_lines_without_technical_words() -> None:
    done = {"status": "completed", "available": True, "version": "stem-notes-onset-v58", "message": "Raw transcription complete.", "counts": {"pitched": 551}}
    page = _lines(done={**{key: {**done, "downloadUrl": f"/api/jobs/job/{key}/download"} for key in KEYS}})["done"]
    for title in ("Beat and key", "Notes and drums", "Parts and rhythm", "Chords"):
        assert f">{title}</h2><p>Done</p>" in page
    assert page.count("Data (JSON)</a>") == 4
    for word in ("Raw", "v56", "551", "evidence", "candidate", "confidence", "interpretation complete"):
        assert word not in page


def test_what_runs_says_what_it_does_and_how_far_it_is() -> None:
    page = _lines(
        notes={"transcription": {"status": "processing", "stage": "detecting_percussion_events", "progress": 40}},
        chords={"harmony": {"status": "processing", "stage": "inferring_harmonic_context", "progress": 55, "available": True}},
        parts={"interpretation": {"status": "processing", "stage": "a_stage_of_later", "progress": 5}},
    )
    assert "Listening for drums, 40%." in page["notes"] and '<progress value="40" max="100" aria-label="Notes and drums: Listening for drums">' in page["notes"]
    assert "Listening for chords, 55%. What was there before is kept." in page["chords"]
    assert "Organising parts and rhythm, 5%." in page["parts"]


def test_what_failed_can_be_tried_again_and_keeps_what_was_there() -> None:
    page = _lines(
        again={"harmony": {"status": "failed", "available": True, "canStart": True, "startUrl": "/api/jobs/job/harmonize", "error": "The list of chords was empty."}},
        first={"analysis": {"status": "failed"}},
    )
    assert "It did not finish. What was there before is kept." in page["again"] and "<summary>What went wrong</summary><p>The list of chords was empty.</p>" in page["again"]
    assert 'aria-label="Chords: try again">Try again</button>' in page["again"]
    assert "It did not finish.</p>" in page["first"] and 'data-action="analysis"' in page["first"]


def test_untrusted_text_and_addresses_stay_out() -> None:
    step = {"status": "failed", "canStart": True, "startUrl": "https://evil.example/start", "downloadUrl": "/api/%252e%252e/private",
            "stage": "<script>", "message": "<svg onload=alert(1)>", "error": "<img src=x onerror=alert(1)>"}
    page = _lines(bad={key: step for key in KEYS[1:]}, odd={"harmony": [], "transcription": "future", "interpretation": None}, unknown={"harmony": {"status": "<b>"}})
    assert "<img" not in page["bad"] and "<svg" not in page["bad"] and "<script" not in page["bad"]
    assert "evil.example" not in page["bad"] and "%252e" not in page["bad"] and "<button" not in page["bad"]
    assert page["odd"] == ""
    assert "Waiting for news" in page["unknown"] and "<b>" not in page["unknown"]


def test_a_model_is_named_with_its_size_before_it_is_downloaded() -> None:
    result = _run_node("""
const job=runtime=>({id:"job",title:"Song",separation:{status:"not_started",canStart:true,startUrl:"/api/jobs/job/separate",runtime}});
const ask=renderSeparation(job({state:"download_required",checkpointSizeBytes:84000000,modelSource:"htdemucs",disclosure:"It comes from the model host.",audioRemainsLocal:true}));
console.log(JSON.stringify({ask,ready:renderSeparation(job({state:"ready"})),missing:renderSeparation(job({state:"runtime_missing"}))}));""")
    assert "The first time, this downloads a model (" in result["ask"] and "From htdemucs. Your audio stays on this computer." in result["ask"]
    assert "It comes from the model host." in result["ask"] and ">Download model and separate</button>" in result["ask"]
    assert "downloads a model" not in result["ready"] and ">Separate</button>" in result["ready"]
    assert "not set up on this computer yet" in result["missing"] and "<button" not in result["missing"]


def test_the_page_speaks_of_music_not_of_its_own_parts() -> None:
    source = APP_JS.read_text(encoding="utf-8")
    for phrase in ("The backend", "artifacts remain", "URL is unavailable", "Raw transcription", "Editable interpretation", "Harmonic context", "harmonic evidence", "Runtime profile", "will update automatically"):
        assert phrase not in source, phrase


def test_choosing_the_file_again_opens_the_dialog() -> None:
    result = _run_node("""
const input=t.getElement("#media-file"),button={dataset:{action:"retry-upload",jobId:"job"},textContent:"Choose the file again",focus(){}};
await t.getListener("#jobs","click")({target:{closest:()=>button}});
console.log(JSON.stringify({message:t.getElement("#upload-message").textContent}));""")
    assert result["message"] == "Choose the file again."
