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
# The comparisons of the visual (PP: the previous period) as Python names them
COMPARISON_OF = {"ACFC_PP": "ACFC_PY", "PL_PP": "PL_PY", "AC_AC2": "ACFC_ACFC2"}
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
        comparison=COMPARISON_OF.get(comparison["scenario"], comparison["scenario"]),
        positive_is_good=comparison["positiveIsGood"],
        period=comparison["period"],
        context="PY" if comparison["context"] == "pp" else comparison["context"],
        # The example is in the year it was made in
        year=(comparison["year"] or None) if case["data"] else case["expected"]["model"]["year"],
        previous_period=comparison["previousPeriod"],
        spread_plan_year=comparison["spreadPlanYear"],
        base_name=comparison.get("estimate1") or None,
        reference_name=comparison.get("estimate2") or None,
        display_ac_fc=display["baseParts"],
        display_split_waterfall=display["splitWaterfall"],
        # The view that was shown (the harness can switch from the start view with the arrows)
        display_view=case["expected"]["view"] if case["expected"]["view"] in ("chart", "values", "variance", "percent", "combined", "table") else None,
        variance_mode="waterfall" if settings["charts"]["varianceMode"] == "cumulative" else "monthly",
        display_language=language,
        title_organization=title["organization"] or None,
        title_measure=title["measureName"] or None,
        title_layout=title["layout"],
        title_unit=title.get("unit") or unit_from_format(main_field.get("format") if main_field else None) or None,
        numbers_decimals=numbers["valueDecimals"],
        numbers_percent_decimals=numbers["percentDecimals"],
        footnote=footnote["text"] or None,
        footnote_size=footnote["size"],
        footnote_reserve=footnote["reserve"],
        scenario_names=names,
        multiples=multiples,
        multiples_sort="delta_percent" if sm["sortKey"] == "deltaPercent" else sm["sortKey"],
        multiples_direction=sm["sortDirection"],
        multiples_top_n=sm["topN"],
        multiples_total_chart=sm["totalCell"],
        multiples_rows=sm["rows"],
        multiples_arrangement=sm["arrangement"],
        multiples_blank_name=sm["blankName"] or None,
        multiples_totals=sm["totals"],
        months_labels=int(settings["months"]["labelStyle"]),
        months_part_labels=settings["months"]["partLabels"],
        display_reference_numbers=display.get("referenceNumbers", False),
        display_left_totals=display["leftTotals"],
        display_scenario_labels=display["scenarioLabels"],
        display_closed_line=display["closedLine"],
        display_guide_lines=display["guideLines"],
        display_axis_names=display["axisNames"],
        display_detail_labels=display["detailLabels"],
        display_number_style=display["numberStyle"],
        display_scaling_band=display["scalingValue"] or None,
        display_light_plan_fill=display["lightPlanFill"],
        numbers_text_fontsize=numbers["fontSize"] if numbers["fontSizeMode"] == "fixed" else None,
        variance_context=settings["charts"]["contextAbsolute"],
        variance_main_percent=settings["charts"]["mainPercent"],
        variance_context_percent=settings["charts"]["contextPercent"],
        variance_storydeltas=settings["charts"]["panelStories"],
        display_triangles=display["triangles"],
        table_variance_headers=settings["table"]["varianceHeaders"],
        table_calculation=settings["table"]["calculation"],
        table_markers=settings["table"]["markers"],
        table_forecast_mark=settings["table"]["forecastMark"],
        ytd=settings["ytd"]["show"],
        ytd_numbers=settings["ytd"]["showNumbers"],
        ytd_color=settings["ytd"]["color"],
        ytd_size=int(settings["ytd"]["size"]),
        ytd_ac_name=settings["ytd"]["acName"] or None,
        ytd_fc_name=settings["ytd"]["fcName"] or None,
        months_layout=settings["months"]["periodLayout"],
        display_value_kind=display["valueKind"],
        highlight_months=[int(m) for m in query.get("select", [""])[0].split(",") if m],
        annotations_marker_style=settings["interaction"]["markerStyle"],
        **annotations(settings["annotations"]),
    )
    return frame, renames, params


# ---- the annotations: the keys of the visual ("c|m2|base", month 0 is January) as the names of Python ("value:3") ----

MONTH_WHAT = {"base": "value", "ac": "ac", "fc": "fc", "delta": "delta", "ref": "reference", "ytd": "ytd", "pct": "delta%",
              "ctxpct": "context%", "ctxdelta": "context", "percent": "delta%"}
TOTAL_KEYS = {"total|base": "total", "pct|total": "delta%:total", "ctxpct|total": "context%:total", "ctxpanel|total": "context:total"}
VIEWS = ("values", "variance", "percent", "combined")


def _prefix(key: str) -> tuple[str, str, str]:
    """The view ("c" or "t"), the small multiple ("Product A|" or "") and the rest of a key"""
    view, rest = key.split("|", 1)
    m = re.match(r"sm:([^|]*)\|(.*)", rest)
    return (view, m.group(1) + "|", m.group(2)) if m else (view, "", rest)


def annotation_name(key: str) -> str:
    view, multiple, rest = _prefix(key)
    if view == "t":
        row, header = rest.split("|", 1)
        return f"{multiple}table:{header}:{'total' if row == 'total' else int(row[1:]) + 1}"
    parts = rest.split("|")
    if parts[0] in VIEWS:
        if parts[1:] == ["story"]:
            return f"{multiple}story:main"
        if parts[1] == "total":
            return f"{multiple}{'delta:total' if parts[2] == 'delta' else 'delta%:total'}"
        parts = parts[1:]
    if re.fullmatch(r"m\d+", parts[0]):
        return f"{multiple}{MONTH_WHAT[parts[1]]}:{int(parts[0][1:]) + 1}"
    if "|".join(parts) in TOTAL_KEYS:
        return multiple + TOTAL_KEYS["|".join(parts)]
    if parts[0] == "right":
        return f"{multiple}total:{parts[1]}"
    if parts[0] == "left":
        if len(parts) == 3:
            return f"{multiple}part:{parts[1]}" + (f":{int(parts[2]) + 1}" if parts[2] else "")
        return f"{multiple}left:{parts[1]}"
    raise ValueError(f"unknown annotation key {key!r}")


def marker_place(anchor: str) -> str | int:
    view, multiple, rest = _prefix(anchor)
    if view == "t":
        return annotation_name(anchor)
    parts = rest.split("|")
    if parts[0] in VIEWS:
        parts = parts[1:]
    where = "chart" if parts == ["chart"] else int(parts[0][1:]) + 1
    return f"{multiple}{where}" if multiple else where


def annotations(saved: dict) -> dict:
    """The saved state of the visual (ellipses, percentages, colors) and its markers as the parameters of Python"""
    state = json.loads(saved["state"]) if saved["state"] else {}
    ellipses, percents, colors = [], [], {}
    for key, value in state.items():
        view, multiple, rest = _prefix(key)
        story = re.fullmatch(r"story\|(main|parts|context)(bar)?", rest)
        if story and story.group(2):
            colors[multiple + story.group(1)] = "attention" if value == 1 else "muted"
        elif story:
            if value in (1, 3):
                ellipses.append(f"{multiple}story:{story.group(1)}")
            if value in (2, 3):
                percents.append(multiple + story.group(1))
        elif value == 1:
            ellipses.append(annotation_name(key))
    markers = [(m["n"], marker_place(m["anchor"]), m["fx"], m["fy"]) for m in (json.loads(saved["markers"]) if saved["markers"] else [])]
    return {"annotations_ellipses": ellipses, "annotations_story_percent": percents, "annotations_story_colors": colors,
            "annotations_markers": markers}
