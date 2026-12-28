"""
The new column chart writes the texts the Power BI column chart writes: for every supported test case (see
tests/golden/column/supported.txt), drawn at the size of its Power BI preview, every chart (one, or one per small
multiple) has the same texts as the visual's chart: the names, the numbers, the months, the variances, the scaling
indicator. The order may differ (the drawing order is no part of the chart). Texts the visual leaves out where they
touch another text (the numbers of the comparison columns) are left out in Python too.
"""

from __future__ import annotations

from collections import Counter

import pytest

from clean_business_chart.next import ColumnChart

from .powerbi import GOLDEN, call, load, supported_names

pytestmark = pytest.mark.skipif(not GOLDEN.exists(), reason="the test cases are not part of the source package")

# Drawing options that come later: their texts differ until then (the test says so when they match)
LATER = {
    "43-versions-bridge-separate": "05X: separate columns for AC1/AC2 and FC1/FC2",
    "46-previous-month": "05X: separate columns for PM and PL",
    "56-versions-own-names": "05X: separate columns and the names under the axis",
    "92-versions-bridge-same-start": "05X: separate columns for AC1/AC2 and FC1/FC2",
    "120-multiples-versions-years-axis": "05X: separate columns and the names under the axis",
    "121-multiples-versions-own-names": "05X: separate columns and the names under the axis",
}


def cases():
    return [pytest.param(name, marks=pytest.mark.xfail(reason=LATER[name], strict=True)) if name in LATER else name
            for name in supported_names()]


def chart_texts(name: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """The texts per chart: the visual's (from the test case) and Python's, by the name of the small multiple"""
    case = load(name)
    frame, renames, params = call(case)
    chart = ColumnChart(frame, columns=renames, **params)
    written = chart.draw_layout(case["size"]["width"], case["size"]["height"]).written
    golden = case["expected"]["charts"]
    if chart.cells is None:
        assert len(golden) <= 1, "one chart"
        return ({"chart": golden[0]["texts"]} if golden else {}), ({"chart": written["chart"]} if "chart" in written else {})
    python = {cell.shown_name: written[i] for i, cell in enumerate(chart.cells) if i in written}
    return {c["cell"]: c["texts"] for c in golden}, python


@pytest.mark.parametrize("name", cases())
def test_texts_of_the_charts(name):
    expected, actual = chart_texts(name)
    assert sorted(actual) == sorted(expected), "other charts"
    for chart, texts in expected.items():
        missing, extra = Counter(texts) - Counter(actual[chart]), Counter(actual[chart]) - Counter(texts)
        assert not missing and not extra, f"{chart}: missing {dict(missing)}, extra {dict(extra)}"
