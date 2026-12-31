"""The test cases from the Power BI visuals are complete and readable (see tests/golden/README.md)"""

import json
import pathlib

import pytest

GOLDEN = pathlib.Path(__file__).parents[1] / "golden" / "column"

pytestmark = pytest.mark.skipif(not GOLDEN.exists(), reason="the test cases are not part of the source package")


def supported_names() -> list[str]:
    lines = (GOLDEN / "supported.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def test_index_lists_every_file():
    index = json.loads((GOLDEN / "index.json").read_text(encoding="utf-8"))
    names = {case["name"] for case in index["cases"]}
    files = {path.stem for path in GOLDEN.glob("*.json") if path.name != "index.json"}
    assert names == files


def test_supported_cases_exist():
    names = supported_names()
    assert len(names) == len(set(names)), "a name is in supported.txt twice"
    missing = [name for name in names if not (GOLDEN / f"{name}.json").exists()]
    assert missing == []


@pytest.mark.parametrize("name", supported_names() if GOLDEN.exists() else [])
def test_supported_case_is_complete(name):
    case = json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))
    assert {"data", "settings", "expected"} <= case.keys()
    assert case["expected"]["view"] in ("chart", "values", "variance", "percent", "combined", "table")
