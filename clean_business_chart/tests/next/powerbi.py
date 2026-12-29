"""
From a test case of the Power BI column chart (tests/golden) to the call of cbc.next.ColumnChart: the data as a
DataFrame and the settings of the format pane translated to the Python parameters. Only for the tests.
"""

from __future__ import annotations

import json
import pathlib
import re
from urllib.parse import parse_qs

import pandas as pd

GOLDEN = pathlib.Path(__file__).parents[1] / "golden" / "column"
SCENARIO_OF = {"PY": "PY", "PL": "PL", "PL2": "PL2", "AC": "AC", "AC2": "AC2", "FC": "FC", "FC2": "FC2"}
NAME_KEYS = {"ac": "AC", "ac1": "AC1", "ac2": "AC2", "pp": "PY", "pl": "PL", "pl1": "PL1", "pl2": "PL2",
             "fc": "FC", "fc1": "FC1", "fc2": "FC2"}


def load(name: str) -> dict:
    return json.loads((GOLDEN / f"{name}.json").read_text(encoding="utf-8"))


def supported_names() -> list[str]:
    lines = (GOLDEN / "supported.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def field_name(field: dict) -> str:
    """"Sum(Projectwaarden.Werkelijke kosten)" gives "Werkelijke kosten" (as the visual does)"""
    query = field.get("queryName")
    if query:
        inner = re.sub(r"^[A-Za-z]+\((.*)\)$", r"\1", query)
        name = inner.split(".", 1)[1] if "." in inner else inner
        if name.strip():
            return name.strip()
    return field["displayName"]


def unit_from_format(text: str | None) -> str:
    if not text:
        return ""
    for symbol, code in (("€", "EUR"), ("$", "USD"), ("£", "GBP")):
        if symbol in text:
            return code
    return ""


def first_value(values: list) -> object:
    return next((v for v in values if v is not None and str(v).strip() != ""), None)


def call(case: dict) -> tuple[pd.DataFrame | None, dict[str, str], dict]:
    """The data, the translation of its column names and the parameters for ColumnChart (no data: the example)"""
    data = case["data"] or {"fields": [], "columns": {}}
    settings = case["settings"]
    query = parse_qs(case["query"])
    columns: dict[str, list] = {}
    renames: dict[str, str] = {}
    params: dict = {}
    multiples_column = None
    main_field = None
    for field in data["fields"]:
        values = data["columns"][field["name"]]
        role = field["role"]
        if role in ("year", "category", "unit"):
            columns[field["name"]] = values
        elif role == "smallMultiple":
            columns[field["displayName"]] = values
            multiples_column = field["displayName"]
        elif field["name"] in SCENARIO_OF:
            name = field_name(field)
            columns[name] = values
            renames[name] = SCENARIO_OF[field["name"]]
            if field["name"] == "AC" or main_field is None:
                main_field = field
        elif role == "lastClosed":
            months = [int(v) for v in values if v is not None]
            params["last_closed_month"] = max(months) if months else None
        elif role == "scaling":
            columns["Scaling"] = values
        elif role == "dataDate":
            params["data_date"] = first_value(values)
        elif role == "filterText":
            params["filter_text"] = first_value(values)
    frame = pd.DataFrame(columns) if case["data"] else None

    comparison = settings["comparison"]
    display = settings["display"]
    title = settings["title"]
    numbers = settings["numbers"]
    footnote = settings["footnote"]
    sm = settings["smallMultiples"]
    language = "en" if display.get("language") == "en" else query.get("lang", ["en"])[0]
    names = {NAME_KEYS[k]: v for k, v in (settings.get("scenarioNames") or {}).items() if k in NAME_KEYS and v}
    multiples = multiples_column if sm.get("show") and multiples_column else None
    params.update(
        comparison=comparison["scenario"],
        positive_is_good=comparison["positiveIsGood"],
        period=comparison["period"],
        context=comparison["context"],
        # The example is in the year it was made in
        year=(comparison["year"] or None) if case["data"] else case["expected"]["model"]["year"],
        previous_period=comparison["previousPeriod"],
        spread_plan_year=comparison["spreadPlanYear"],
        base_name=comparison.get("estimate1") or None,
        reference_name=comparison.get("estimate2") or None,
        ac_fc=display["baseParts"],
        split_waterfall=display["splitWaterfall"],
        # The view that was shown (the harness can switch from the start view with the arrows)
        view=case["expected"]["view"] if case["expected"]["view"] in ("chart", "values", "variance", "percent", "combined", "table") else None,
        variance_mode="waterfall" if settings["charts"]["varianceMode"] == "cumulative" else "monthly",
        language=language,
        organization=title["organization"] or None,
        measure=title["measureName"] or None,
        title_layout=title["layout"],
        unit=title.get("unit") or unit_from_format(main_field.get("format") if main_field else None) or None,
        max_decimals=numbers["valueDecimals"],
        max_percent_decimals=numbers["percentDecimals"],
        footnote=footnote["text"] or None,
        footnote_size=footnote["size"],
        footnote_reserve=footnote["reserve"],
        names=names,
        multiples=multiples,
        multiples_sort=sm["sortKey"],
        multiples_direction=sm["sortDirection"],
        multiples_top_n=sm["topN"],
        multiples_total=sm["totalCell"],
        multiples_rows=sm["rows"],
        multiples_arrangement=sm["arrangement"],
        blank_name=sm["blankName"] or None,
        multiples_totals=sm["totals"],
        month_labels=settings["months"]["labelStyle"],
        part_labels=settings["months"]["partLabels"],
        reference_numbers=display.get("referenceNumbers", False),
        left_totals=display["leftTotals"],
        scenario_labels=display["scenarioLabels"],
        closed_line=display["closedLine"],
        guide_lines=display["guideLines"],
        axis_names=display["axisNames"],
        detail_labels=display["detailLabels"],
        number_style=display["numberStyle"],
        scaling_band=display["scalingValue"] or None,
        light_plan_fill=display["lightPlanFill"],
        font_size=numbers["fontSize"] if numbers["fontSizeMode"] == "fixed" else None,
        context_absolute=settings["charts"]["contextAbsolute"],
        main_percent=settings["charts"]["mainPercent"],
        context_percent=settings["charts"]["contextPercent"],
        panel_storydeltas=settings["charts"]["panelStories"],
        triangles=display["triangles"],
        table_variance_headers=settings["table"]["varianceHeaders"],
        table_calculation=settings["table"]["calculation"],
        table_markers=settings["table"]["markers"],
        table_forecast_mark=settings["table"]["forecastMark"],
        ytd_columns=settings["ytd"]["show"],
        ytd_numbers=settings["ytd"]["showNumbers"],
        ytd_color=settings["ytd"]["color"],
        ytd_size=int(settings["ytd"]["size"]),
        ytd_ac_name=settings["ytd"]["acName"] or None,
        ytd_fc_name=settings["ytd"]["fcName"] or None,
        period_layout=settings["months"]["periodLayout"],
        value_kind=display["valueKind"],
        highlight_months=[int(m) for m in query.get("select", [""])[0].split(",") if m],
    )
    return frame, renames, params
