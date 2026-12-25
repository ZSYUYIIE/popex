"""Every region of a page of recordings has a name of its own (Cycle 159)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from test_frontend_score import DETAIL, SUMMARY, _run_node


def test_two_recordings_have_no_region_name_in_common() -> None:
    jobs = [{"id": letter * 32, "title": f"Song {letter}", "status": "completed", "score": SUMMARY, "files": [{"name": "x.wav", "label": "Audio", "size_bytes": 9, "download_url": "/api/x"}], "draft": {"canStart": True, "running": False, "startUrl": "/api/jobs/x/draft"}} for letter in "ab"]
    html = _run_node(f"""
const jobs={json.dumps(jobs)};for(const job of jobs)t.setDetail(job.id,{json.dumps(DETAIL)});
console.log(JSON.stringify(jobs.map(job=>t.renderJob(job)).join("")));
""")
    texts = {found[1]: re.sub(r"<[^>]*>", "", found[3]).strip() for found in re.finditer(r'<(?:h\d|legend|strong)[^>]*id="([^"]*)"([^>]*)>(.*?)</(?:h\d|legend|strong)>', html, re.S)}
    names = [" ".join(texts[part] for part in found.split() if part in texts) for found in re.findall(r'<section[^>]*aria-labelledby="([^"]*)"', html)]
    assert len(names) >= 4 and len(set(names)) == len(names)
    labels = re.findall(r'<[^>]*role="region"[^>]*aria-label="([^"]*)"', html)
    assert len(labels) >= 2 and len(set(labels)) == len(labels) and any("Song a" in label for label in labels)
    assert "Saved files Song a" in names and "Saved files Song b" in names
    assert "Draft score Song a" in names and "Draft score Song b" in names


def test_a_command_too_long_for_a_phone_can_be_scrolled_with_the_keyboard() -> None:
    source = (Path(__file__).resolve().parents[1] / "app/static/app.js").read_text(encoding="utf-8")
    assert '<pre class="setup-command" tabindex="0" role="region" aria-label="${namedRegion("Setup command",job)}">' in source
