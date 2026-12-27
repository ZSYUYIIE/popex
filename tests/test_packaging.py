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
    after = int(named[-1].split(".")[1]) + 1
    assert saved["requires-python"] == f">={named[0]},<3.{after}"
    assert f'python-version: ["{named[0]}", "{named[-1]}"]' in checks


def test_the_windows_check_takes_the_same_pythons():
    saved = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    oldest, after = re.findall(r"3\.(\d+)", saved["requires-python"])
    script = (ROOT / "scripts/check_windows.ps1").read_text(encoding="utf-8-sig")
    assert f"(3, {oldest}) <= sys.version_info[:2] <= (3, {int(after) - 1})" in script
    assert f"needs Python 3.{oldest} to 3.{int(after) - 1}." in script


def test_the_windows_launcher_installs_only_when_something_is_missing():
    """The Windows job of the CI starts it without a package index. This keeps the parts together that make it work."""
    script = (ROOT / "scripts/run_windows.ps1").read_text(encoding="utf-8-sig")
    asked = script.index("if ($InstallOnly -or -not $installed) {")
    noted = script.index("Set-Content -LiteralPath $installedFile")
    installs = [match.start() for match in re.finditer(r"-m pip install", script)]
    assert installs and all(asked < place < noted for place in installs)
    # Another file of the program must not end a draft, as it does with this option for developers.
    assert "--reload" not in script
    checks = (ROOT / ".github/workflows/windows-local.yml").read_text(encoding="utf-8")
    start = checks[checks.index("- name: Start the launcher"):checks.index("- name: End-to-end synthetic score smoke")]
    assert "PIP_INDEX_URL" in start and "installed again although nothing had changed" in start
