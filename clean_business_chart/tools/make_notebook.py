"""
Makes the notebook of cbc.next.ColumnChart, with its pictures:

    python tools/make_notebook.py      writes ../Welcome_to_the_next_ColumnChart_from_Clean_Business_Chart.ipynb

The cells are below. Each code cell runs here, as in Jupyter (the folder of the notebook as the working folder); a
chart, a DataFrame or another value on its last line becomes the output of the cell. No Jupyter is needed. At the end a
table shows every parameter and the section that uses it.
"""

from __future__ import annotations

import ast
import base64
import contextlib
import io
import json
import os
import pathlib
import re
import sys
from dataclasses import MISSING, fields

ROOT = pathlib.Path(__file__).parents[2]
PROJECT = pathlib.Path(__file__).parents[1]
OUT = ROOT / "Welcome_to_the_next_ColumnChart_from_Clean_Business_Chart.ipynb"
sys.path.insert(0, str(PROJECT))

CELLS: list[tuple[str, str]] = [
    ("md", """# Welcome to the next ColumnChart from Clean Business Chart

`cbc.next.ColumnChart` is the new generation of the column chart of Clean Business Chart (experimental in version 0.3).
It is drawn natively with matplotlib: comparisons, variances, a waterfall, small multiples and a table view.

The charts are inspired by the IBCS (International Business Communication Standards) and by ISO 24896. Python may
not be the only place where you will meet them: keep an eye out in 2027.

In this notebook we follow **ECME Cycles inc.** (ECME: the European Company that Makes Everything) through its year 2026.
Each chart answers one business question. On the way we meet almost every parameter; the table at the end shows them all."""),
    ("md", """## 1. Install and import

The package is installed once; the import is needed in every notebook."""),
    ("code", """# pip install clean_business_chart
import pandas as pd
import clean_business_chart as cbc

# The classic charts keep working as before: cbc.ColumnWithWaterfall (also cbc.classic.ColumnWithWaterfall)
# The new generation: cbc.next.ColumnChart"""),
    ("md", """## 2. Meet ECME Cycles inc.

ECME Cycles sells four product lines (E-bikes, City bikes, Kids bikes, Accessories) in three regions (North, South,
West). The data has a row per month, product line and region, with the net sales in EUR. August 2026 is the last
closed month.

The columns use the words of the business: *Last year*, *Budget*, *Actual* and *Forecast*. The previous closing (end of
July) is kept as *Actual July close* and *Forecast July close*. The file is
`example_data/ecme_cycles.csv`, so you can use the same data in other tools too."""),
    ("code", """df = pd.read_csv("example_data/ecme_cycles.csv")
df.head()"""),
    ("md", """### From the words of the business to the scenarios of the chart

The chart knows the scenarios of the IBCS: **AC** (actual), **FC** (forecast), **PL** (plan or budget) and **PY**
(previous year), and **AC2**, **FC2** and **PL2** for a previous version. `columns` translates the column names of the
data to these names first; only then the chart uses them. Other columns (Product, Region) are left alone. The original
name of the main column becomes the measure in the title."""),
    ("code", """columns = {"Last year": "PY", "Budget": "PL", "Actual": "AC", "Forecast": "FC"}

cbc.next.ColumnChart(df, columns=columns, title_unit="EUR", resolution=(1280, 720))"""),
    ("md", """The chart chose millions itself (mEUR) and shows the whole year. Let us give the title the organization and the
measure, and show one decimal: the monthly variances are small compared with the totals. We keep these settings in
`ecme` for the rest of the notebook."""),
    ("code", """ecme = dict(columns=columns, title_organization="ECME Cycles inc.", title_measure="Net sales", title_unit="EUR",
            numbers_decimals=1, resolution=(1280, 720))

cbc.next.ColumnChart(df, **ecme)"""),
    ("md", """### Speak the language of the business

AC, FC, PL and PY are short and clear for analysts. A board may prefer its own words: `scenario_names` changes the names
shown in the chart, without changing the data."""),
    ("code", """business = {"AC": "Actual", "FC": "Forecast", "PL": "Budget", "PY": "Last year"}

cbc.next.ColumnChart(df, **ecme, scenario_names=business)"""),
    ("md", """## 3. How do actual and forecast relate to the budget, per month and for the year?

This is the comparison `comparison="ACFC_PL"` (the default): the actuals up to August, completed with the forecast
(hatched) for September to December, against the budget (light grey).

* **The months:** each pair of columns shows AC or FC against PL; above them the variance per month, as a waterfall.
* **The totals:** left the budget (and last year), right the expected year: actual plus forecast.
* **The impact on the total:** on the right the variance with the budget (+5.5 mEUR) and, as context, with last year.
* The black line after August marks the last closed month (`display_closed_line`).

**Answer:** ECME expects to beat its budget by about 5.5 mEUR (+5.1%). Only August fell behind."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, comparison="ACFC_PL")"""),
    ("md", """## 4. Are we growing compared with last year?

`comparison="ACFC_PY"` puts last year on the reference side. The context is now the budget (`context="auto"` takes PL
when it is free). With `context="none"` the chart shows the comparison only.

**Answer:** yes, by about 13 mEUR (+13.3%): more than the budget asked for (+7.8%)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, comparison="ACFC_PY")"""),
    ("md", """The IBCS also shows last year and the budget side by side on the left (`display_left_totals="separate"`), with the
scenario names under the axis (`display_scenario_labels="axis"`)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, comparison="ACFC_PY", display_left_totals="separate", display_scenario_labels="axis")"""),
    ("md", """## 5. Where do we deviate most, in money and in percent?

Variance charts above the main chart answer this at a glance:

* `variance_context`: the waterfall of the variances with the context (here ΔPY),
* `variance_main_percent`: the variances in percent with the budget (ΔPL%),
* `variance_context_percent`: the variances in percent with last year (ΔPY%).

The triangles at the months show the context (`display_triangles`); `variance_storydeltas` repeats the total
variance of the context next to its chart; `numbers_percent_decimals` gives the percentages a decimal.

**Answer:** compared with last year every month grows, except August (+0.2%); September jumps (+25.7%) because it
catches up with August. Compared with the budget the first half year is ahead and August is the outlier (−7.5%)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, variance_context=True, variance_main_percent=True, variance_context_percent=True,
                     numbers_percent_decimals=1)"""),
    ("md", """## 6. How do we stand up to August, without the forecast?

`period="closed"` shows the closed months only: the totals are January to August ("Jan..Aug"). The forecast does not
blur the picture of what has really happened.

**Answer:** after eight months ECME is 1.7 mEUR ahead of budget and 7.2 mEUR ahead of last year."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, period="closed")"""),
    ("md", """### How much of the variance is realized, and how much is only forecast?

`display_split_waterfall=True` splits the waterfall at the last-closed month; `months_part_labels` names the parts of
the split column."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, display_split_waterfall=True, months_part_labels="names")"""),
    ("md", """## 7. How much is in, and how much is still to go?

The ytd columns (`ytd=True`) show, behind the months, what has been realized this year (AC ytd) and what is still to
go (FC ytg). `ytd_numbers` adds their totals; `ytd_color`, `ytd_size`, `ytd_ac_name` and `ytd_fc_name` style them."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, ytd=True, ytd_numbers=True, ytd_color="black", ytd_size=90,
                     ytd_ac_name="Realized", ytd_fc_name="To go")"""),
    ("md", """## 8. What changed since the previous forecast?

At the end of July ECME made a forecast for August to December (*Forecast July close*). August came in lower: dealers
postponed deliveries. The new forecast moves that difference to September, and October to December are forecast again.

`comparison="ACFC_ACFC2"` compares the new version (AC1 completed with FC1) with the previous one (AC2 with FC2). We
add the version columns to `columns` and give both versions a name of their own (`base_name`, `reference_name`).
`display_left_totals="separate"` puts the previous version as a total of its own on the left, and
`display_scenario_labels="axis"` writes the names of both versions under their totals.

**Answer:** the year improves by about 2 mEUR (+1.8). The August gap (−1.1) comes back in September (+1.1), so the
gain comes from October to December (+0.7, +0.5 and +0.6): a much better outlook for E-bikes, a weaker one for Kids
bikes."""),
    ("code", """versions = {**columns, "Actual July close": "AC2", "Forecast July close": "FC2"}

cbc.next.ColumnChart(df, **{**ecme, "columns": versions}, comparison="ACFC_ACFC2",
                     base_name="August close", reference_name="July close",
                     display_left_totals="separate", display_scenario_labels="axis")"""),
    ("md", """## 9. Was the budget ambitious enough?

`comparison="PL_PY"` compares the budget with last year: before the year starts, or to judge the budget afterwards.
Without `context="none"` the chart would take the forecast as the context.

**Answer:** the budget asked for +7.8%; ECME now expects +13.3%. In hindsight the budget was modest."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, comparison="PL_PY", context="none")"""),
    ("md", """## 10. Which months make the difference?

The view of the variances (`display_view="variance"`) leaves out the values. `variance_mode="waterfall"` (the default)
shows how the variance builds up over the year; `"monthly"` shows each month on its own."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, display_view="variance", variance_mode="monthly")"""),
    ("md", """## 11. The quarters for the board

`months_layout="quarters"` puts the months together in Q1 to Q4."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, months_layout="quarters")"""),
    ("md", """## 12. Which product line drives the variance?

The total hides the product lines. Small multiples (`multiples="Product"`) show a chart per product line, all on one
scale. Here the view `"combined"`: the variances above the values. They are sorted by their variance with the budget
(`multiples_sort="delta"`, largest first), and a total chart is added (`multiples_total_chart`).

**Answer:** E-bikes carry the year (+7.3 mEUR); Kids bikes fall far behind (−2.5 mEUR)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, multiples="Product", display_view="combined", multiples_sort="delta",
                     multiples_total_chart="total")"""),
    ("md", """### And in percent?

Sorted by the variance in percent (`multiples_sort="delta_percent"`), the smallest first (`multiples_direction="asc"`),
with the totals next to each chart (`multiples_totals="beside"`), the values view and two rows (`multiples_rows`)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, multiples="Product", display_view="values", multiples_sort="delta_percent",
                     multiples_direction="asc", multiples_totals="beside", multiples_rows=2)"""),
    ("md", """### Only the biggest

`multiples_top_n=2` shows the two largest product lines (by their totals: `multiples_sort="base"`); the others are
added up ("2 more"). `multiples_arrangement="stacked"` gives each chart its own height."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, multiples="Product", multiples_sort="base", multiples_top_n=2,
                     multiples_arrangement="stacked")"""),
    ("md", """## 13. Where does the problem of Kids bikes come from?

We filter the data with pandas and say so in the title (`filter_text`). April and May in blue (`highlight_months`):
the months of the supply problem. `display_reference_numbers` shows the budget where it sticks out above the actuals
and there is room: a slightly higher picture gives it that room."""),
    ("code", """kids = df[df["Product"] == "Kids bikes"]

cbc.next.ColumnChart(kids, **{**ecme, "resolution": (1280, 800)}, filter_text="Product: Kids bikes", highlight_months=[4, 5],
                     display_reference_numbers=True)"""),
    ("md", """And per region:

**Answer:** all regions lost in April and May. Over the year North is weakest (−18.7% on budget), West the least
weak (−12.7%)."""),
    ("code", """cbc.next.ColumnChart(kids, **ecme, multiples="Region", display_view="combined", filter_text="Product: Kids bikes",
                     highlight_months=[4, 5])"""),
    ("md", """## 14. Is the mix shifting towards E-bikes?

A share is a ratio: it does not add up over the months. `display_value_kind="ratios"` shows no totals and no waterfall,
but the variances above the values. The unit is "%".

**Answer:** E-bikes make about half of the net sales, 2 to 7 points more than the budget planned (most in the last quarter)."""),
    ("code", """sales = df.groupby("Month")[["Last year", "Budget", "Actual", "Forecast"]].sum(min_count=1)
ebikes = df[df["Product"] == "E-bikes"].groupby("Month")[["Last year", "Budget", "Actual", "Forecast"]].sum(min_count=1)
share = (ebikes / sales * 100).round(1).reset_index().assign(Year=2026)

cbc.next.ColumnChart(share, columns=columns, title_organization="ECME Cycles inc.", title_measure="Share of E-bikes",
                     title_unit="%", display_value_kind="ratios", numbers_decimals=1, resolution=(1280, 720))"""),
    ("md", """## 15. Tell the story

A chart for a meeting needs a message. Annotations point the eye:

* `annotations_ellipses`: blue ellipses around numbers ("delta:8" is the variance of August, "total" the expected year),
* `annotations_story_percent`: the percentage after the storytelling variance ("main"),
* `annotations_story_colors`: the bar of a storytelling variance blue ("attention") or light grey ("muted"),
* `annotations_markers`: numbered markers, explained in the footnote; `annotations_marker_style` "filled" or "open".

The footnote (`footnote`) shows the date of the data with "&D&" (`data_date`); `footnote_size="smaller"` keeps it
modest."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, scenario_names=business,
                     annotations_ellipses=["delta:8", "total"], annotations_story_percent=["main"],
                     annotations_story_colors={"context": "muted"}, annotations_markers=[(1, 8)],
                     annotations_marker_style="open",
                     footnote="1 Dealers postponed deliveries to September. Data of &D&", data_date="2026-09-03",
                     footnote_size="smaller")"""),
    ("md", """## 16. The numbers behind the chart

`display_view="table"` shows the same numbers as a table. `table_variance_headers="combined"` puts one header over Δ
and Δ%; `table_calculation` shows the calculation in the header; `table_markers` adds the green circles and red squares;
`table_forecast_mark` marks the forecast months."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, display_view="table", table_variance_headers="combined", table_calculation="always",
                     table_markers=True, table_forecast_mark=True)"""),
    ("md", """The computed numbers are also available as a DataFrame (`chart.table`), in the real unit:"""),
    ("code", """chart = cbc.next.ColumnChart(df, **ecme)
chart.table.head()"""),
    ("md", """## 17. For the Dutch board

`display_language="nl"` speaks Dutch: the month names, the texts and the number format. The scenario names are ours."""),
    ("code", """cbc.next.ColumnChart(df, **{**ecme, "title_measure": "Netto-omzet"}, display_language="nl",
                     scenario_names={"AC": "Werkelijk", "FC": "Prognose", "PL": "Budget", "PY": "Vorig jaar"})"""),
    ("md", """## 18. Make it your own

The Display card has many small choices. A few together: the numbers on a light box
(`display_number_style="box"`), guide lines between the quarters (`display_guide_lines`), a white budget (`display_light_plan_fill=False`), a scaling
band of 10 mEUR (`display_scaling_band`) to compare charts, one-letter months (`months_labels=1`), the title on one line
(`title_layout="one"`) and a fixed text size (`numbers_text_fontsize`)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, display_number_style="box", display_guide_lines=True, display_light_plan_fill=False,
                     display_scaling_band=10, months_labels=1, title_layout="one", numbers_text_fontsize=11)"""),
    ("md", """With the names under the axis, `display_axis_names="totals"` names the totals only, and
`display_detail_labels=False` leaves out the names at the months. `display_closed_line=False` drops the line after
August, `display_triangles="never"` the triangles, and `positive_is_good=False` turns the colors around (for costs)."""),
    ("code", """cbc.next.ColumnChart(df, **ecme, display_scenario_labels="axis", display_axis_names="totals", display_detail_labels=False,
                     display_closed_line=False, display_triangles="never", positive_is_good=False)"""),
    ("md", """## 19. Save the chart

`save` writes a PNG in the resolution of the chart (or one given), or an SVG or PDF as vectors. `show()` shows it
outside a notebook too."""),
    ("code", """chart = cbc.next.ColumnChart(df, **ecme)
chart.save("ecme_cycles.png", resolution=(1920, 1080))
chart.save("ecme_cycles.svg")"""),
    ("md", """## 20. Clear messages

A wrong value or type gives a clear message with the name of the parameter:"""),
    ("code", """try:
    cbc.next.ColumnChart(df, **ecme, display_closed_line="False")
except TypeError as error:
    print(error)"""),
    ("md", """## 21. All parameters

`help(cbc.next.ColumnChart)` explains every parameter, grouped by card. The table
shows each parameter with its default and the section of this notebook that uses it."""),
]

# Parameters this notebook does not show in a chart, with the reason
NOT_SHOWN = {
    "year": "one year in the data: the last year is the default",
    "context": "explained in 4; \"auto\" chooses",
    "previous_period": "\"month\" needs the previous month in the PY column",
    "spread_plan_year": "for a plan given as one annual value (month 0)",
    "multiples_blank_name": "the data has no empty product lines",
    "footnote_reserve": "keeps the room of an empty footnote",
    "last_closed_month": "the data says August itself (the last month with AC)",
    "display_ac_fc": "for a running month with both AC and FC; ECME has none",
}

CARDS = [
    ("Data", ["data", "columns"]),
    ("Comparison", ["comparison", "year", "period", "context", "previous_period", "spread_plan_year", "positive_is_good",
                    "base_name", "reference_name"]),
    ("Title", ["title_organization", "title_measure", "title_unit", "title_layout"]),
    ("Numbers", ["numbers_decimals", "numbers_percent_decimals", "numbers_text_fontsize"]),
    ("Display", None),
    ("AC/FC ytd columns", ["ytd", "ytd_numbers", "ytd_color", "ytd_size", "ytd_ac_name", "ytd_fc_name"]),
    ("Variance charts", None),
    ("Small multiples", None),
    ("Table", None),
    ("Annotations", None),
    ("Footnote", ["footnote", "footnote_size", "footnote_reserve"]),
    ("Months", None),
    ("Scenario names", ["scenario_names"]),
    ("Fields and pictures", ["last_closed_month", "data_date", "filter_text", "highlight_months", "resolution"]),
]
PREFIX = {"Display": "display_", "Variance charts": "variance_", "Small multiples": "multiples", "Table": "table_",
          "Annotations": "annotations_", "Months": "months_"}


def parameter_table() -> str:
    from clean_business_chart.next._settings import ColumnSettings
    defaults = {f.name: f.default_factory() if f.default is MISSING else f.default for f in fields(ColumnSettings)}
    names = ColumnSettings.parameter_names()
    sections = section_uses()
    lines = ["| Card | Parameter | Default | Shown in |", "|---|---|---|---|"]
    for card, members in CARDS:
        members = members or [n for n in names if n.startswith(PREFIX[card])]
        for name in members:
            default = "" if name in ("data", "columns") else f"`{defaults[name]!r}`"
            shown = ", ".join(sections.get(name, [])) or f"– ({NOT_SHOWN[name]})"
            lines.append(f"| {card} | `{name}` | {default} | {shown} |")
            card = ""
    covered = {n for _, m in CARDS for n in (m or [x for x in names if x.startswith(PREFIX[_])])}
    assert covered >= set(names), set(names) - covered
    return "\n".join(lines)


def section_uses() -> dict[str, list[str]]:
    """The sections whose code or text uses each parameter"""
    uses: dict[str, list[str]] = {}
    section = ""
    for kind, text in CELLS:
        heading = re.match(r"## (\d+)\.", text) if kind == "md" else None
        if heading:
            section = heading.group(1)
        if kind != "code" or not section:
            continue
        for name in set(re.findall(r"\b([a-z_]+)=", text)) | ({"data"} if "ColumnChart(" in text else set()):
            if section not in uses.setdefault(name, []):
                uses[name].append(section)
    for name in ("comparison", "context", "display_closed_line", "display_triangles", "variance_storydeltas", "variance_mode"):
        uses.setdefault(name, [])
    # Explained in the text of a section
    for name, section in (("context", "4"), ("variance_mode", "10"), ("variance_storydeltas", "5")):
        if section not in uses[name]:
            uses[name].append(section)
    return {name: sorted(s, key=int) for name, s in uses.items() if s}


# ---- running the cells ----

def run(code: str, namespace: dict) -> list[dict]:
    """The outputs of a code cell: what it prints, and the value of its last line"""
    tree = ast.parse(code)
    last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        exec(compile(tree, "<cell>", "exec"), namespace)
        value = eval(compile(ast.Expression(last.value), "<cell>", "eval"), namespace) if last else None
    outputs = []
    if printed.getvalue():
        outputs.append({"output_type": "stream", "name": "stdout", "text": lines(printed.getvalue())})
    if value is not None:
        data = {"text/plain": lines(repr(value))}
        if hasattr(value, "_repr_png_"):
            data["image/png"] = base64.b64encode(value._repr_png_()).decode("ascii")
        elif hasattr(value, "to_html"):
            data["text/html"] = lines(value.to_html())
        outputs.append({"output_type": "execute_result", "execution_count": None, "data": data, "metadata": {}})
    return outputs


def lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def main() -> None:
    os.chdir(ROOT)
    import matplotlib
    matplotlib.use("Agg")
    namespace: dict = {}
    cells = []
    count = 0
    for kind, text in CELLS:
        if kind == "md":
            cells.append({"cell_type": "markdown", "metadata": {}, "source": lines(text)})
            continue
        count += 1
        outputs = run(text, namespace)
        for output in outputs:
            if output["output_type"] == "execute_result":
                output["execution_count"] = count
        cells.append({"cell_type": "code", "execution_count": count, "metadata": {}, "outputs": outputs, "source": lines(text)})
    cells.append({"cell_type": "markdown", "metadata": {}, "source": lines(parameter_table())})
    notebook = {"cells": cells, "nbformat": 4, "nbformat_minor": 5, "metadata": {
        "kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "pygments_lexer": "ipython3"}}}
    OUT.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for leftover in ("ecme_cycles.png", "ecme_cycles.svg"):
        (ROOT / leftover).unlink(missing_ok=True)
    print(f"{OUT} ({OUT.stat().st_size // 1024} kB, {count} code cells)")


if __name__ == "__main__":
    main()
