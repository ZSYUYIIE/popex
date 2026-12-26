"""What pip reads about PopEx. The build tools drop the older way to name a license in February 2027."""

import re
import sys
from pathlib import Path

import pytest

tomllib = pytest.importorskip("tomllib" if sys.version_info >= (3, 11) else "tomli")
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("path", ["pyproject.toml", "runtimes/demucs_worker/pyproject.toml"])
def test_the_license_is_named_the_way_that_build_tools_keep(path):
    saved = tomllib.loads((ROOT / path).read_text(encoding="utf-8"))
    assert saved["project"]["license"] == "MIT"
    assert not [name for name in saved["project"]["classifiers"] if name.startswith("License")]
    assert saved["build-system"]["requires"] == ["setuptools>=77"]


def test_the_oldest_and_newest_named_python_are_tested():
    saved = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    named = re.findall(r"Python :: (3\.\d+)", " ".join(saved["classifiers"]))
    checks = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert saved["requires-python"] == ">=" + named[0]
    assert f'python-version: ["{named[0]}", "{named[-1]}"]' in checks
