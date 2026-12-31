"""
The new column chart computes what the Power BI column chart computes: for every supported test case (see
tests/golden/column/supported.txt) the model, the small multiples, the title, the notes, the footnote and the message.
The texts inside the chart and the drawing itself are checked with the drawing.
"""

from __future__ import annotations

import dataclasses
import math
import re

import pytest

from clean_business_chart.next import ColumnChart

from .powerbi import GOLDEN, call, load, supported_names

pytestmark = pytest.mark.skipif(not GOLDEN.exists(), reason="the test cases are not part of the source package")

# Not part of the Python model: the month labels follow the size of the drawing; the visual's own things
IGNORED = {"label", "highlight", "selection_id", "data_date", "example", "highlighted", "unit"}


def snake(name: str) -> str:
    """"deltaPercent" becomes "delta_percent"; scenario codes (AC, PL2) stay as they are"""
    if name == "from":
        return "from_"
    if name.isupper() or re.fullmatch(r"[A-Z]+\d", name):
        return name
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def plain(value):
    """A Python model as plain data (dataclasses as dictionaries)"""
    if dataclasses.is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def differences(expected, actual, path: str = "") -> list[str]:
    """Where the Python model differs from the Power BI model (numbers with a little room for rounding)"""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected {expected!r}, got {actual!r}"]
        found = []
        for key, value in expected.items():
            name = snake(key)
            if name in IGNORED:
                continue
            if name == "comparison" and isinstance(actual.get("comparison"), dict):
                found += differences(value["key"], actual["comparison"]["key"], f"{path}.comparison")
                continue
            if name not in actual:
                found.append(f"{path}.{name}: missing in Python")
                continue
            found += differences(value, actual[name], f"{path}.{name}")
        return found
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return [f"{path}: expected {expected!r}, got {actual!r}"]
        return [d for i, (e, a) in enumerate(zip(expected, actual, strict=True)) for d in differences(e, a, f"{path}[{i}]")]
    if is_number(expected) and is_number(actual):
        return [] if math.isclose(expected, actual, rel_tol=1e-9, abs_tol=1e-6) else [f"{path}: expected {expected}, got {actual}"]
    return [] if expected == actual else [f"{path}: expected {expected!r}, got {actual!r}"]


def check(differences_found: list[str]) -> None:
    assert not differences_found, "\n".join(differences_found[:25])


@pytest.mark.parametrize("name", supported_names() if GOLDEN.exists() else [])
def test_model(name):
    case = load(name)
    frame, renames, params = call(case)
    chart = ColumnChart(frame, columns=renames, **params)
    expected = case["expected"]
    found = differences(expected["model"], plain(chart.model), "model")

    # The small multiples: the cells in their order, and the model of every chart that is shown
    if expected["cells"] is not None:
        assert chart.cells is not None, "small multiples expected"
        cells = [{"label": c.label, "labels": c.labels, "average": c.average, "total": c.total, "grey": c.grey, "span": c.span,
                  "rank": c.rank, "name": c.name} for c in chart.cells]
        found += differences(expected["cells"], cells, "cells")
        by_name = {c.shown_name: c for c in chart.cells}
        for shown in expected["charts"]:
            cell = by_name.get(shown["cell"])
            if cell is None:
                found.append(f"chart {shown['cell']!r}: no such cell in Python")
            else:
                if shown["model"] is not None:
                    found += differences(shown["model"], plain(cell.model), f"cell {shown['cell']!r}")
                # The name of the cell, with the totals after it (the squares are not text)
                header = " ".join("".join(text for kind, text in chart.cell_header(cell) if kind == "text").split())
                found += differences(" ".join(shown["header"].split()), header, f"header {shown['cell']!r}")

    # The test cases do not record the message in the place of a total or an average (e.g. case 159): only a message
    # they expect is looked for in the cells too
    message = chart.message or (next((c.message for c in chart.cells or [] if c.message), None) if expected["message"] else None)
    found += differences(expected["message"], message, "message")
    found += differences(expected["note"], " ".join(chart.notes) or None, "notes")
    # A long filter is shortened in the title to the width of the drawing ("…*"): checked with the drawing
    shortened = "*" in "".join(expected["title"]) and "* " in (expected["footnote"] or "")
    if not shortened:
        found += differences(expected["title"], chart.title, "title")
        footnote = "".join(chart.footnote).strip() or None
        found += differences(expected["footnote"], footnote, "footnote")
    check(found)
