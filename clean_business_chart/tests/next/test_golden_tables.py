"""
The table view writes the cells the Power BI table writes: for every supported test case in the table view (see
tests/golden/column/supported.txt), drawn at the size of its Power BI preview, every table (one, or one per small
multiple) has the same texts, row by row: the headers, the months, the numbers, the variances, the totals.
"""

from __future__ import annotations

import pytest

from clean_business_chart.next import ColumnChart

from .powerbi import GOLDEN, call, load, supported_names

pytestmark = pytest.mark.skipif(not GOLDEN.exists(), reason="the test cases are not part of the source package")


def table_cases():
    return [name for name in supported_names() if load(name)["expected"]["view"] == "table"]


@pytest.mark.parametrize("name", table_cases())
def test_cells_of_the_tables(name):
    case = load(name)
    frame, renames, params = call(case)
    chart = ColumnChart(frame, columns=renames, **params)
    tables = chart.draw_layout(case["size"]["width"], case["size"]["height"]).tables
    expected = case["expected"]["tables"]
    assert len(tables) == len(expected), "other tables"
    for k, (actual, wanted) in enumerate(zip(tables, expected, strict=True)):
        assert len(actual) == len(wanted), f"table {k}: other rows"
        for r, (row, golden) in enumerate(zip(actual, wanted, strict=True)):
            assert row == golden, f"table {k}, row {r}"
