"""Every part of a MusicXML file ends with a final barline (Cycle 266)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from test_score_parts import built


def test_only_the_last_bar_of_each_part_has_the_final_barline(tmp_path) -> None:
    _settings, job_id, client = built(tmp_path)
    try:
        saved = f"/api/jobs/{job_id}/score/saved"
        separate = [part["downloadUrl"] for part in client.get(saved).json()["exportParts"]]
        files = [client.get(url).content for url in [f"{saved}/download?format=musicxml", *separate]]
    finally:
        client.__exit__(None, None, None)
    counts = []
    for content in files:
        parts = ET.fromstring(content).findall("part")
        counts.append(len(parts))
        for item in parts:
            bars = item.findall("measure")
            assert [len(bar.findall("barline")) for bar in bars] == [0] * (len(bars) - 1) + [1]
            line = bars[-1][-1]
            assert (line.tag, line.get("location"), line.findtext("bar-style")) == ("barline", "right", "light-heavy")
    assert counts == [5, 1, 1, 1, 1, 1]
