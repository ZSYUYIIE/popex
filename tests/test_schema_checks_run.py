"""The schema job of the CI picks its tests by name. Until Cycle 317 five had names it did not pick, and never ran there."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHOSEN = "musicxml_schema"


def test_every_check_against_the_schema_is_picked_by_the_ci():
    assert f'pytest -k "{CHOSEN}"' in (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    checks = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        source = path.read_text(encoding="utf-8")
        if path != Path(__file__).resolve() and "etree.XMLSchema(" in source:
            checks += [
                f"{path.name}: {item.name}" for item in ast.walk(ast.parse(source))
                if isinstance(item, ast.FunctionDef) and item.name.startswith("test_")
                and "XMLSchema(" in (ast.get_source_segment(source, item) or "")
            ]
    assert len(checks) >= 20
    assert [name for name in checks if CHOSEN not in name] == []
