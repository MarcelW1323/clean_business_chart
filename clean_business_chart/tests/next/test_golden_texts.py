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

def cases():
    # The tables have their own test (test_golden_tables)
    return [name for name in supported_names() if load(name)["expected"]["view"] != "table"]


def chart_texts(name: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """The texts per chart: the visual's (from the test case) and Python's, by the name of the small multiple"""
    case = load(name)
    frame, renames, params = call(case)
    chart = ColumnChart(frame, columns=renames, **params)
    written = chart.draw_layout(case["size"]["width"], case["size"]["height"]).written
    # A chart switched to another view also has the hidden extended chart: only the chart of the view shown
    view = case["expected"]["view"]
    golden = [c for c in case["expected"]["charts"] if c.get("kind", view) == view] or case["expected"]["charts"]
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
