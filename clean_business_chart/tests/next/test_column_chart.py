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
    assert [value.scenario for kind, value in pieces if kind == "swatch"] == ["FC", "AC"]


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


def picture(chart) -> bytes:
    import io
    buffer = io.BytesIO()
    chart.draw().save(buffer, format="png")
    return buffer.getvalue()


def test_the_line_after_the_last_closed_month_is_on_by_default():
    kw = {"columns": {"Omzet": "AC"}, "unit": "USD", "resolution": (800, 450), "last_closed_month": 8}
    chart = cbc.next.ColumnChart(data(), **kw)
    assert chart.settings.closed_line is True
    assert picture(chart) != picture(cbc.next.ColumnChart(data(), closed_line=False, **kw))
    # Not after December, and not without AC as the base
    assert picture(cbc.next.ColumnChart(data(), **{**kw, "last_closed_month": 12})) == \
        picture(cbc.next.ColumnChart(data(), closed_line=False, **{**kw, "last_closed_month": 12}))


@pytest.mark.parametrize("settings", [{"left_totals": "side"}, {"scenario_labels": "under"}])
def test_the_05x_settings_are_checked(settings):
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


@pytest.mark.parametrize("name, flat", [("Sales\nbudget", "Salesbudget"), ("Sales \nbudget", "Sales budget"), ("Sales\n budget", "Sales budget")])
def test_a_new_line_in_a_name(name, flat):
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", names={"PL": name}, scenario_labels="axis",
                                 left_totals="separate", resolution=(1280, 720))
    # Around the chart (title, notes, messages) one line, without a space unless one was typed
    assert chart.title[-1] == f"2025 AC&FC vs {flat}"
    # In the chart two lines: under the axis and next to the first month
    texts = chart.draw().written["chart"]
    assert texts.count("Sales") >= 1 and texts.count("budget") >= 1
    assert "Salesbudget" in texts or "Sales budget" not in texts
    assert chart.draw().overlapping_texts() == []


@pytest.mark.parametrize("settings", [{"highlight_months": [13]}, {"highlight_months": [0]}, {"font_size": 3}, {"font_size": 100},
                                      {"axis_names": "months"}, {"number_style": "black"}])
def test_the_display_settings_are_checked(settings):
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


@pytest.mark.parametrize("settings", [{"highlight_months": [4, 9]}, {"guide_lines": True}, {"number_style": "halo"}, {"number_style": "box"},
                                      {"scaling_band": 20}, {"light_plan_fill": True}, {"font_size": 14},
                                      {"scenario_labels": "axis", "axis_names": "totals", "detail_labels": False}])
def test_each_display_setting_changes_the_picture(settings):
    kw = {"columns": {"Omzet": "AC"}, "unit": "USD", "resolution": (800, 450), "last_closed_month": 8}
    assert picture(cbc.next.ColumnChart(data(), **kw, **settings)) != picture(cbc.next.ColumnChart(data(), **kw))


def test_the_scaling_column_goes_before_the_setting():
    kw = {"columns": {"Omzet": "AC"}, "unit": "USD", "resolution": (800, 450)}
    with_column = data().assign(Scaling=100_000_000)
    texts = cbc.next.ColumnChart(with_column, scaling_band=20, **kw).draw().written["chart"]
    assert "100" in texts and "20" not in texts


# ---- round B: the variance charts above the main chart ----

def test_the_variance_charts_are_checked():
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", triangles="sometimes")


def texts_of(**settings) -> list[str]:
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", resolution=(1920, 1080), **settings)
    return chart.draw().written["chart"]


def test_the_variance_charts_have_their_names():
    texts = texts_of(context_absolute=True, main_percent=True, context_percent=True)
    assert {"ΔPY", "ΔPL%", "ΔPY%"} <= set(texts)
    assert not {"ΔPY", "ΔPL%", "ΔPY%"} & set(texts_of())


def test_the_storydelta_of_the_context_is_repeated_unless_switched_off():
    with_story, without = texts_of(context_absolute=True), texts_of(context_absolute=True, panel_storydeltas=False)
    # −29: the total of the variance chart, its storytelling delta and the storytelling delta of the main chart
    assert with_story.count("−29") == without.count("−29") + 1


def test_the_triangles_change_the_picture():
    kw = {"columns": {"Omzet": "AC"}, "unit": "USD", "resolution": (800, 450)}
    assert picture(cbc.next.ColumnChart(data(), triangles="always", **kw)) != picture(cbc.next.ColumnChart(data(), **kw))
    assert picture(cbc.next.ColumnChart(data(), triangles="never", **kw)) == picture(cbc.next.ColumnChart(data(), **kw))


def test_an_outlier_is_more_than_two_and_a_half_times_the_median():
    from clean_business_chart.next._draw_panels import capped, outlier_cap
    assert outlier_cap([10, -12, 8, 11, 400]) == pytest.approx(12 * 1.25)
    assert outlier_cap([10, 12, 8, 11]) is None
    # Percentages shown as 0 do not count; fewer than three values: no outliers
    assert outlier_cap([0.1, 0.2, 0.3, 50]) is None
    assert capped([10, -400], 15) == [10, -15]


def test_low_percentage_charts_are_left_out_the_context_first():
    from clean_business_chart.next._draw_panels import plan_bands
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", context_absolute=True, main_percent=True, context_percent=True)

    def percent_charts(height):
        panels = plan_bands(chart.settings, chart.model, height, 15, (21, 0), 0, 30e6, None).panels
        return {k for k in panels if k != "context_absolute"}

    # Each percentage chart needs five times the text size (75 px). Three charts: 0.6 of the height for two, 0.2 each; then
    # the context % goes, and the main % gets a quarter of the height
    assert percent_charts(400) == {"context_percent", "main_percent"}
    assert percent_charts(340) == {"main_percent"}
    assert percent_charts(280) == set()


def test_the_small_multiples_have_one_limit_for_the_outliers():
    from clean_business_chart.next._multiples import Multiples
    frame = products()
    # A large percentage in one product only: the limit comes from all products together
    frame.loc[(frame["Product"] == "B") & (frame["Month"] == 2), "Omzet"] *= 20
    chart = cbc.next.ColumnChart(frame, columns={"Omzet": "AC"}, unit="USD", multiples="Product", view="chart", main_percent=True)
    multiples = Multiples(chart, chart.draw(), 26, 80, 1200, 600, 15)
    from clean_business_chart.next._draw_panels import outlier_cap, percents_of
    together = outlier_cap([p for c in chart.cells if c.model for p in percents_of(c.model, False)])
    assert together is not None and multiples.percent_caps["main"] == together
    assert chart.draw().overlapping_texts() == []


# ---- round C: the views of the variances ----

@pytest.mark.parametrize("settings", [{"variance_mode": "cumulative"}, {"view": "matrix"}, {"table_calculation": "sometimes"}])
def test_the_views_are_checked(settings):
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


@pytest.mark.parametrize("view", ["variance", "percent", "combined"])
@pytest.mark.parametrize("variance_mode", ["monthly", "waterfall"])
def test_the_views_of_the_variances_are_drawn(view, variance_mode):
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view=view, variance_mode=variance_mode)
    canvas = chart.draw()
    assert ("ΔPL%" if view == "percent" else "ΔPL") in canvas.written["chart"]
    assert canvas.overlapping_texts() == []
    # The title compares with PL
    assert chart.title[-1].endswith("vs PL")


def test_the_waterfall_of_the_variances_ends_at_the_total_variance():
    texts = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="variance", variance_mode="waterfall").draw().written["chart"]
    assert "+26" in texts
    assert "+26" not in cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="variance").draw().written["chart"]


def test_the_views_of_the_variances_always_get_the_average():
    chart = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product", view="variance")
    assert chart.cells[-1].grey and chart.cells[-1].average
    assert not any(c.grey for c in cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product").cells)


def test_the_totals_of_the_combined_view_have_the_comparison_and_the_variance():
    chart = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product", view="combined")
    pieces = chart.cell_header(chart.cells[0])
    swatches = [value for kind, value in pieces if kind == "swatch"]
    assert [s.scenario for s in swatches[:-1]] == ["PL", "FC", "AC"] and swatches[-1].pattern == "hatched"
    assert pieces[-1] == ("text", "\u00a0+26")


# ---- round D: the ytd columns ----

@pytest.mark.parametrize("settings", [{"ytd_color": "blue"}, {"ytd_size": 80}])
def test_the_ytd_settings_are_checked(settings):
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


def test_the_ytd_columns_have_their_names_and_numbers():
    texts = texts_of(ytd_columns=True, ytd_numbers=True)
    assert {"AC ytd", "FC ytg"} <= set(texts)
    # The last ytd column is as high as the total: 180, its number left out where it touches the names
    assert "28" in texts and "AC ytd" not in texts_of()
    own = texts_of(ytd_columns=True, ytd_ac_name="Actuals YTD", ytd_fc_name="Forecast YTG")
    assert {"Actuals YTD", "Forecast YTG"} <= set(own)


def test_no_ytd_columns_without_actuals_as_the_base():
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", comparison="PL_PY", ytd_columns=True)
    assert "AC ytd" not in chart.draw().written["chart"]


# ---- round E: quarters and ratios ----

@pytest.mark.parametrize("settings", [{"period_layout": "weeks"}, {"value_kind": "percent"}])
def test_quarters_and_ratios_are_checked(settings):
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)


def test_the_months_put_together_in_quarters():
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", period_layout="quarters")
    months = chart.model.months
    assert len(months) == 4
    # Q1 = Jan + Feb + Mar of the actuals, Q3 the actuals of Jul and Aug with the forecast of Sep on top of them
    assert months[0].base == pytest.approx(44e6) and months[0].base_scenario == "AC"
    assert months[2].base_scenario == "FC" and months[2].actual_part == pytest.approx(28e6)
    assert {"Q1", "Q4"} <= set(chart.draw().written["chart"])


def test_ratios_have_no_totals_nor_waterfall():
    frame = data().assign(**{c: lambda d, c=c: d[c] / 1e6 for c in ("PY", "PL", "Omzet", "FC")})
    chart = cbc.next.ColumnChart(frame, columns={"Omzet": "AC"}, unit="%", measure="Profit", value_kind="ratios")
    assert chart.view == "combined"
    assert "Profit in %" in chart.title
    texts = chart.draw().written["chart"]
    assert "ΔPL" in texts and "2025" not in texts


def test_ratios_per_quarter_use_periods_1_to_4():
    frame = data().assign(**{c: lambda d, c=c: d[c] / 1e6 for c in ("PY", "PL", "Omzet", "FC")})
    chart = cbc.next.ColumnChart(frame, columns={"Omzet": "AC"}, unit="%", value_kind="ratios", period_layout="quarters")
    assert [m.values["PL"] for m in chart.model.months] == [11, 10, 10, 10]
    assert any("periods 1 to 4" in note for note in chart.notes)


# ---- round F: the table view ----

def test_the_table_has_the_cells_of_the_visual():
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table").draw()
    (table,) = canvas.tables
    assert table[0] == ["Month", "PY", "PL", "AC", "FC", "AC&FC", "ΔPL", "ΔPL%", "ΔPY", "ΔPY%"]
    assert table[2] == ["Jan", "14", "11", "15", "", "15", "+4", "+36%", "+1", "+7%"]
    assert table[-2][0] == "Total" and table[-2][5] == "180"
    assert canvas.overlapping_texts() == []


@pytest.mark.parametrize("calculation, header", [("auto", "ΔPL"), ("always", "ΔPL (AC&FC−PL)")])
def test_the_variance_headers_combined_and_with_the_calculation(calculation, header):
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table", table_variance_headers="combined",
                                  table_calculation=calculation).draw()
    headers = canvas.tables[0][0]
    # One header over Δ and Δ%
    assert headers[6] == header and len(headers) == 8


def test_the_table_settings_are_checked():
    with pytest.raises(ValueError):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table", table_variance_headers="joined")


def test_the_picture_grows_for_the_tables():
    # Three tables (A, B and the total) do not fit 1920 x 1080: the picture becomes higher, the width stays
    chart = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product", view="table",
                                 multiples_total="total")
    canvas = chart.draw()
    assert len(canvas.tables) == 3
    width, height = canvas.figure.get_size_inches() * canvas.figure.dpi
    assert round(width) == 1920 and height > 1080
    assert canvas.overlapping_texts() == []


def test_a_table_that_fits_keeps_the_resolution():
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table").draw()
    width, height = canvas.figure.get_size_inches() * canvas.figure.dpi
    assert (round(width), round(height)) == (1920, 1080)


def test_ratios_have_no_total_row():
    from clean_business_chart.next._draw_table import TableDrawing
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="%", view="table", value_kind="ratios")
    canvas = chart.draw()
    with_totals = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="%", view="table")
    assert TableDrawing(chart, canvas, chart.model, 0, 0, 15).layout.height < \
        TableDrawing(with_totals, canvas, with_totals.model, 0, 0, 15).layout.height


def test_the_note_on_the_compared_months():
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table", period="closed").draw()
    assert canvas.tables and canvas.overlapping_texts() == []


# ---- round G: annotations and markers ----

def test_the_storytelling_variance_with_its_percentage_and_ellipses():
    chart = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", annotations_ellipses=["value:3", "story:main", "total"],
                                 annotations_story_percent=["main"], annotations_story_colors={"main": "attention"})
    canvas = chart.draw()
    assert "+26 (+17%)" in canvas.written["chart"]
    assert canvas.overlapping_texts() == []


def test_markers_are_drawn_with_their_numbers():
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", annotations_markers=[(1, 5), (2, "chart", 0.93, 0.5)],
                                  annotations_marker_style="open").draw()
    assert {"1", "2"} <= set(canvas.written["chart"])


def test_a_marker_in_the_table():
    canvas = cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", view="table", annotations_markers=[(1, "table:Month:3")],
                                  annotations_ellipses=["table:AC:3", "table:ΔPL:total"]).draw()
    assert canvas.tables[0][4][0] == "Mar1"


def test_annotations_of_a_small_multiple():
    canvas = cbc.next.ColumnChart(products(), columns={"Omzet": "AC"}, unit="USD", multiples="Product",
                                  annotations_markers=[(1, "B|5")], annotations_ellipses=["A|value:3"]).draw()
    assert "1" in canvas.written[1] and "1" not in canvas.written[0]


@pytest.mark.parametrize("settings, message", [
    ({"annotations_ellipses": ["value:13"]}, "is not known"),
    ({"annotations_ellipses": ["march"]}, "is not known"),
    ({"annotations_story_percent": ["total"]}, "is not known"),
    ({"annotations_story_colors": {"main": "blue"}}, "is not known"),
    ({"annotations_markers": [(10, 5)]}, "1 to 9"),
    ({"annotations_markers": [(1, 5), (1, 6)]}, "used twice"),
    ({"annotations_markers": [(1, "somewhere")]}, "a month"),
    ({"annotations_marker_style": "round"}, "annotations_marker_style"),
    ({"annotations_ellipses": ["C|value:3"]}, "not a small multiple"),
])
def test_annotations_are_checked(settings, message):
    with pytest.raises(ValueError, match=message):
        cbc.next.ColumnChart(data(), columns={"Omzet": "AC"}, unit="USD", **settings)
