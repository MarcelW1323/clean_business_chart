"""The use of cbc.next.ColumnChart: its parameters, its table, and clear messages for mistakes"""

import pandas as pd
import pytest

import clean_business_chart as cbc


def data() -> pd.DataFrame:
    return pd.DataFrame({
        "Year": [2025] * 12,
        "Month": list(range(1, 13)),
        "PY": [14, 16, 14, 17, 19, 17, 19, 22, 16, 17, 16, 22],
        "PL": [11, 10, 10, 10, 10, 10, 15, 14, 15, 15, 15, 19],
        "Omzet": [15, 13, 16, 7, 5, 6, 17, 11, None, None, None, None],
        "FC": [None] * 8 + [26, 22, 13, 29],
    }).assign(**{c: lambda d, c=c: d[c] * 1e6 for c in ("PY", "PL", "Omzet", "FC")})


def test_the_example_of_the_classic_chart():
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, organization="ACME inc.", unit="USD")
    assert chart.title == ["ACME inc.", "Omzet in mUSD", "2025 AC&FC vs PL"]
    assert chart.model.totals.base == 180e6
    assert chart.model.totals.delta == 26e6
    assert list(chart.table["delta"][:3]) == [4e6, 3e6, 6e6]


def test_dutch_and_the_previous_year():
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, comparison="ACFC_PY", language="nl", measure="Netto-omzet")
    assert chart.title == ["Netto-omzet in m", "2025 AC&FC t.o.v. PY"]


@pytest.mark.parametrize(("settings", "message"), [
    ({"comparison": "AC_XX"}, "comparison 'AC_XX' does not exist"),
    ({"max_decimals": 3}, "max_decimals must be 0, 1 or 2"),
    ({"names": {"XY": "Budget"}}, "unknown scenario 'XY'"),
    ({"multiples": "Product"}, "no column 'Product'"),
])
def test_clear_messages(settings, message):
    with pytest.raises(ValueError, match=message):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, **settings)


def test_drawing_comes_later():
    with pytest.raises(NotImplementedError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}).show()
