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
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, comparison="ACFC_PY", language="nl", measure="Netto-omzet", unit="EUR")
    assert chart.title == ["Netto-omzet in mEUR", "2025 AC&FC t.o.v. PY"]


def test_the_unit_comes_from_the_data_first():
    frame = data().assign(Unit="CHF")
    assert cbc.next.ColumnChart(frame, columns={"Omzet": "AC"}, unit="EUR").title[0] == "Omzet in mCHF"


@pytest.mark.parametrize("unit", [None, "", "  "])
def test_a_unit_is_needed(unit):
    with pytest.raises(ValueError, match="unit is missing"):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit=unit)


@pytest.mark.parametrize(("settings", "message"), [
    ({"comparison": "AC_XX"}, "comparison 'AC_XX' does not exist"),
    ({"max_decimals": 3}, "max_decimals must be 0, 1 or 2"),
    ({"names": {"XY": "Budget"}}, "unknown scenario 'XY'"),
    ({"multiples": "Product"}, "no column 'Product'"),
    ({"resolution": (640, 480)}, "resolution 640x480"),
    ({"resolution": (9000, 4320)}, "resolution 9000x4320"),
])
def test_clear_messages(settings, message):
    with pytest.raises(ValueError, match=message):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


def test_without_data_the_example():
    chart = cbc.next.ColumnChart(year=2026)
    assert chart.example
    assert chart.title == ["CBC-inc", "Net sales in mUSD", "2026 AC&FC vs PL"]
    assert cbc.next.ColumnChart(language="nl", year=2026).title[1] == "Netto-omzet in mUSD"


@pytest.mark.parametrize("resolution", [(1920, 1080), (800, 450), (1080, 1920)])
def test_the_picture_has_the_resolution(tmp_path, resolution):
    from PIL import Image
    path = tmp_path / "chart.png"
    cbc.next.ColumnChart(resolution=resolution).save(path)
    assert Image.open(path).size == resolution


def products() -> pd.DataFrame:
    """Two products: B half of A"""
    a = data().assign(Product="A")
    b = data().assign(Product="B").assign(**{c: lambda d, c=c: d[c] / 2 for c in ("PY", "PL", "Omzet", "FC")})
    return pd.concat([a, b], ignore_index=True)


@pytest.mark.parametrize("settings", [
    {"view": "values"},
    {"multiples": "Product"},
    {"multiples": "Product", "view": "chart", "multiples_total": "total"},
    {"multiples": "Product", "multiples_arrangement": "grid", "multiples_total": "average"},
    {"multiples": "Product", "multiples_totals": "beside"},
])
def test_the_values_and_the_small_multiples_are_drawn(tmp_path, settings):
    from PIL import Image
    path = tmp_path / "chart.png"
    chart = cbc.next.ColumnChart(products() if "multiples" in settings else data(), columns={"Omzet": "AC"}, unit="USD", resolution=(800, 450),
                                 **settings)
    chart.save(path)
    assert Image.open(path).size == (800, 450)
    assert chart.draw().overlapping_texts() == []


def test_the_small_multiples_have_one_scale():
    from clean_business_chart.next._multiples import Multiples
    chart = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product")
    canvas = chart.draw()
    plan = Multiples(chart, canvas, 26, 80, 1200, 600, 15).plan()
    a, b = (plan.cells[i] for i in range(2))
    # B is half of A: its cell needs about half the room for its columns
    assert a.height > b.height
    assert {e["scale_factor"] for e in plan.extras.values()} == {plan.extras[0]["scale_factor"]}


def test_a_cell_header_with_the_totals():
    chart = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product")
    pieces = chart.cell_header(chart.cells[0])
    assert pieces[0] == ("text", "A \u2013 Totals:")
    assert ("swatch", "FC") in pieces and ("swatch", "AC") in pieces


@pytest.mark.parametrize("suffix, start", [(".png", b"\x89PNG"), (".svg", b"<?xml"), (".pdf", b"%PDF")])
def test_save_by_the_suffix(tmp_path, suffix, start):
    path = tmp_path / f"chart{suffix}"
    cbc.next.ColumnChart(resolution=(800, 450)).save(path)
    assert path.read_bytes().startswith(start)


def test_jupyter_shows_the_picture():
    import io

    from PIL import Image
    png = cbc.next.ColumnChart(resolution=(800, 450))._repr_png_()
    assert Image.open(io.BytesIO(png)).size == (800, 450)


def test_show_without_jupyter_opens_a_window(monkeypatch):
    import matplotlib.pyplot as plt
    shown = []
    monkeypatch.setattr(plt, "show", lambda *a, **k: shown.append(plt.gcf()))
    cbc.next.ColumnChart(resolution=(800, 450)).show()
    assert len(shown) == 1 and tuple(shown[0].get_size_inches() * shown[0].dpi) == (800, 450)
    plt.close("all")


def test_show_in_jupyter_displays_the_picture(monkeypatch):
    import sys
    import types
    displayed = []
    ipython = types.ModuleType("IPython")
    ipython.get_ipython = lambda: object()
    display = types.ModuleType("IPython.display")
    display.Image = lambda data: ("image", data)
    display.display = displayed.append
    monkeypatch.setitem(sys.modules, "IPython", ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", display)
    cbc.next.ColumnChart(resolution=(800, 450)).show()
    assert len(displayed) == 1 and displayed[0][1].startswith(b"\x89PNG")


def test_the_figure_is_a_matplotlib_figure():
    from matplotlib.figure import Figure
    assert isinstance(cbc.next.ColumnChart(resolution=(800, 450)).figure, Figure)
