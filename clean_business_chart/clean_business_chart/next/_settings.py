"""
The settings of the column chart: the parameters of ``cbc.next.ColumnChart``, with their defaults and checks.

They follow the cards of the format pane of the Power BI column chart: one prefix per card (``title_``, ``numbers_``,
``display_``, ``ytd_``, ``variance_``, ``multiples_``, ``table_``, ``annotations_``, ``footnote_``, ``months_``). The
comparison has no prefix; the fields of Power BI (``last_closed_month``, ``data_date``, ``filter_text``) keep their name.
"""

from __future__ import annotations

import numbers
from dataclasses import dataclass, field, fields

import numpy as np

COMPARISONS = ("ACFC_PL", "ACFC_PY", "ACFC_FC2", "ACFC_ACFC2", "AC_FC", "FC_PL", "PL_PY", "PL_PL2", "FC_FC2")
# The names of the comparisons in the model (as in the Power BI code: PP is the previous period, PY or PM)
MODEL_COMPARISONS = {"ACFC_PY": "ACFC_PP", "PL_PY": "PL_PP", "ACFC_ACFC2": "AC_AC2"}
NAME_KEYS = ("AC", "AC1", "AC2", "PY", "PL", "PL1", "PL2", "FC", "FC1", "FC2")


@dataclass
class ColumnSettings:
    """The parameters of the column chart; see ColumnChart for what each one does"""

    # ---- Comparison ----
    comparison: str = "ACFC_PL"
    year: str | int | None = None
    period: str = "year"
    context: str = "auto"
    previous_period: str = "year"
    spread_plan_year: bool = True
    positive_is_good: bool = True
    base_name: str | None = None
    reference_name: str | None = None

    # ---- Title ----
    title_organization: str | None = None
    title_measure: str | None = None
    title_unit: str | None = None
    title_layout: str = "three"

    # ---- Numbers ----
    numbers_decimals: int = 0
    numbers_percent_decimals: int = 0
    # The text size in points (as in a Power BI report of 1280 pixels wide); None: automatic, about 1/80 of the width
    numbers_text_fontsize: float | None = None

    # ---- Display ----
    display_language: str = "en"
    # The kind of values: amounts that add up ("values") or ratios such as percentages ("ratios": no totals nor waterfall,
    # the chart shows the variances above the values with thin columns)
    display_value_kind: str = "values"
    display_ac_fc: str = "overlap"
    # The waterfall in two parts at the last-closed month (also when no month is completed with the reference)
    display_split_waterfall: bool = False
    # None: "chart", with small multiples "values"
    display_view: str | None = None
    # The plan (PL) light grey instead of white (always with PL1 vs PL2)
    display_light_plan_fill: bool = True
    # IBCS 05X: the two totals on the left overlapping ("grouped") or side by side ("separate"; PY then as AC of the previous year)
    display_left_totals: str = "grouped"
    # The scenario names next to the columns ("beside") or under the axis, below the years and months ("axis", IBCS 05X)
    display_scenario_labels: str = "beside"
    # With the names under the axis: under the totals and the months ("all") or under the totals only ("totals")
    display_axis_names: str = "all"
    # With the names under the axis: the names next to the first month pair and after the last month
    display_detail_labels: bool = True
    # The numbers inside the columns: white on dark parts ("white"), black on a light box ("box") or black with a white edge ("halo")
    display_number_style: str = "white"
    # The values of the comparison columns behind (e.g. PL), where they stick out and fit
    display_reference_numbers: bool = False
    # Grey guide lines between the quarters, from the zero line up to the highest number
    display_guide_lines: bool = False
    # A black line after the last-closed month (with AC as the base and months after it)
    display_closed_line: bool = True
    # Triangles in the notation of the context at the month columns: "auto" (with the variance chart of the context),
    # "always" or "never"
    display_triangles: str = "auto"
    # A light blue band from 0 to this value (in the unit shown, e.g. 20 for 20 mUSD); a Scaling column in the data goes first
    display_scaling_band: float | None = None

    # ---- AC/FC ytd columns ----
    # The AC ytd and FC ytg columns behind the month columns (with AC as the base and the totals shown): their numbers,
    # the color ("grey" or "black") and size (100 or 90 percent) of their names and numbers, and their own names
    ytd: bool = False
    ytd_numbers: bool = False
    ytd_color: str = "grey"
    ytd_size: int = 100
    ytd_ac_name: str | None = None
    ytd_fc_name: str | None = None

    # ---- Variance charts ----
    # The variance charts above the main chart: the waterfall of the variances with the context (e.g. ΔPY), and the
    # variances in percent with the comparison (ΔPL%) and with the context (ΔPY%)
    variance_context: bool = False
    variance_main_percent: bool = False
    variance_context_percent: bool = False
    # The storytelling delta of the context once more right of the variance chart of the context
    variance_storydeltas: bool = True
    # The variances of the views "variance" and "combined": per month ("monthly") or cumulated from 0 ("waterfall")
    variance_mode: str = "waterfall"

    # ---- Small multiples ----
    multiples: str | None = None
    multiples_sort: str = "data"
    multiples_direction: str = "desc"
    multiples_top_n: int = 0
    multiples_total_chart: str = "none"
    multiples_totals: str = "title"
    multiples_rows: int = 0
    # The small multiples in columns of charts of their own height ("stacked") or in rows of one height ("grid": one 0-line per row)
    multiples_arrangement: str = "grid"
    multiples_blank_name: str | None = None

    # ---- Table ----
    # The table (view "table"): a header per variance column ("split") or one header over Δ and Δ% ("combined"); the
    # calculation in the header, e.g. "ΔPY (PL1−PY)" ("auto": when the base of the context is not AC; "always", "never");
    # green circles and red squares in front of the variances; a hatched mark in front of the forecast months of AC&FC
    table_variance_headers: str = "split"
    table_calculation: str = "auto"
    table_markers: bool = True
    table_forecast_mark: bool = False

    # ---- Interaction: annotations ----
    # Storytelling (see _annotations for the names): blue ellipses around numbers ("value:3", "total", "story:main",
    # "table:AC:3"; small multiples "Product A|value:3"), the percentage after storytelling variances ("main", "parts",
    # "context"), the color of their bars ({"main": "attention"} blue, "muted" light grey), numbered markers ((1, 5) in May,
    # (2, "chart", 0.93, 0.5), (1, "table:Month:3")) as blue dots ("filled") or blue circles ("open")
    annotations_ellipses: list[str] = field(default_factory=list)
    annotations_story_percent: list[str] = field(default_factory=list)
    annotations_story_colors: dict[str, str] = field(default_factory=dict)
    annotations_markers: list[tuple] = field(default_factory=list)
    annotations_marker_style: str = "filled"

    # ---- Footnote ----
    footnote: str | None = None
    footnote_size: str = "same"
    footnote_reserve: bool = False

    # ---- Months ----
    # The months as they are ("months") or put together in quarters Q1..Q4 ("quarters")
    months_layout: str = "months"
    # The months of a part of a split column: "short" (1..8), "numbers" (01..08) or "names" (Jan..Aug)
    months_part_labels: str = "short"
    # The month names under the columns: 3 (Jan, or J when a month is too narrow) or 1 (J)
    months_labels: int = 3

    # ---- Scenario names ----
    scenario_names: dict[str, str] = field(default_factory=dict)

    # ---- Fields of Power BI, and Python only ----
    last_closed_month: int | None = None
    data_date: object = None
    filter_text: str | None = None
    # Months (1..12) shown in blue: their column and the comparison column behind it
    highlight_months: list[int] = field(default_factory=list)
    # The picture in pixels (width, height): 800 x 450 up to 7680 x 4320 (8K)
    resolution: tuple[int, int] = (1920, 1080)

    def __post_init__(self) -> None:
        self._check_types()
        self._choice("comparison", COMPARISONS)
        self._choice("context", ("auto", "PY", "none"))
        self._choice("period", ("year", "closed"))
        self._choice("previous_period", ("year", "month"))
        self._choice("display_ac_fc", ("overlap", "stacked"))
        self._choice("title_layout", ("three", "one", "none"))
        self._choice("display_language", ("en", "nl"))
        self._choice("footnote_size", ("same", "smaller"))
        self._choice("multiples_sort", ("data", "name", "base", "delta", "delta_percent"))
        self._choice("multiples_direction", ("asc", "desc"))
        self._choice("multiples_total_chart", ("none", "total", "average"))
        self._choice("multiples_totals", ("title", "beside", "off"))
        self._choice("multiples_arrangement", ("stacked", "grid"))
        self._choice("months_labels", (3, 1))
        self._choice("months_part_labels", ("short", "numbers", "names"))
        self._choice("display_left_totals", ("grouped", "separate"))
        self._choice("display_scenario_labels", ("beside", "axis"))
        self._choice("display_axis_names", ("all", "totals"))
        self._choice("display_number_style", ("white", "box", "halo"))
        self._choice("display_triangles", ("auto", "always", "never"))
        self._choice("variance_mode", ("monthly", "waterfall"))
        self._choice("ytd_color", ("grey", "black"))
        self._choice("ytd_size", (100, 90))
        self._choice("months_layout", ("months", "quarters"))
        self._choice("display_value_kind", ("values", "ratios"))
        self._choice("table_variance_headers", ("split", "combined"))
        self._choice("table_calculation", ("auto", "always", "never"))
        self._choice("annotations_marker_style", ("filled", "open"))
        if self.display_view is not None:
            self._choice("display_view", ("chart", "values", "variance", "percent", "combined", "table"))
        self._choice("numbers_decimals", (0, 1, 2))
        self._choice("numbers_percent_decimals", (0, 1, 2))
        self.highlight_months = [int(m) for m in self.highlight_months]
        wrong = [m for m in self.highlight_months if not 1 <= m <= 12]
        if wrong:
            raise ValueError(f"highlight_months: a month is a number from 1 to 12, not {wrong[0]!r}")
        if self.numbers_text_fontsize is not None and not 6 <= self.numbers_text_fontsize <= 72:
            raise ValueError(f"numbers_text_fontsize must be from 6 to 72 points, not {self.numbers_text_fontsize!r}")
        if self.last_closed_month is not None and not 1 <= self.last_closed_month <= 12:
            raise ValueError(f"last_closed_month must be a month from 1 to 12, not {self.last_closed_month!r}")
        unknown = [key for key in self.scenario_names if key not in NAME_KEYS]
        if unknown:
            raise ValueError(f"scenario_names: unknown scenario {unknown[0]!r}; choose from {', '.join(NAME_KEYS)}")
        from ._canvas import MAX_RESOLUTION, MIN_RESOLUTION
        width, height = (int(v) for v in self.resolution)
        if not (MIN_RESOLUTION[0] <= width <= MAX_RESOLUTION[0] and MIN_RESOLUTION[1] <= height <= MAX_RESOLUTION[1]):
            raise ValueError(f"resolution {width}x{height}: the width must be {MIN_RESOLUTION[0]} to {MAX_RESOLUTION[0]} and the height "
                             f"{MIN_RESOLUTION[1]} to {MAX_RESOLUTION[1]} pixels")
        self.resolution = (width, height)
        for name in ("multiples_top_n", "multiples_rows"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be 0 or more, not {getattr(self, name)!r}")

    # ---- the checks ----

    def _check_types(self) -> None:
        """Every parameter of the right type: a clear TypeError with its name, never a silent conversion"""
        for f in fields(self):
            kind = KINDS[f.name]
            value = getattr(self, f.name)
            if value is None and kind in OPTIONAL:
                continue
            check, wanted, example = CHECKS[OPTIONAL.get(kind, kind)]
            if not check(value):
                raise TypeError(f"{f.name} must be {wanted}, e.g. {f.name}={example}; not {value!r} ({type(value).__name__})")
            item = ITEMS.get(kind)
            if item:
                wrong = [v for v in value if not CHECKS[item][0](v)]
                if wrong:
                    raise TypeError(f"{f.name}: each item must be {CHECKS[item][1]}; not {wrong[0]!r} ({type(wrong[0]).__name__})")
            if kind == "name_map" and not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
                raise TypeError(f"{f.name}: the keys and the values must be texts, e.g. {f.name}={example}")

    def _choice(self, name: str, allowed: tuple) -> None:
        value = getattr(self, name)
        if value not in allowed or isinstance(value, bool):
            raise ValueError(f"{name} {value!r} does not exist; choose from {', '.join(repr(a) for a in allowed)}")

    def model_comparison(self) -> str:
        """The comparison as the model names it (PP: the previous period, PY or PM)"""
        return MODEL_COMPARISONS.get(self.comparison, self.comparison)

    def model_context(self) -> str:
        """The context as the model names it ("pp": the previous period, PY or PM)"""
        return "pp" if self.context == "PY" else self.context

    @classmethod
    def parameter_names(cls) -> list[str]:
        return [f.name for f in fields(cls)]


def _is_whole(value: object) -> bool:
    return isinstance(value, numbers.Integral) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def _is_bool(value: object) -> bool:
    # numpy.bool_ is no subclass of bool
    return isinstance(value, (bool, np.bool_))


def _is_list(value: object) -> bool:
    return isinstance(value, (list, tuple))


# The kind of each parameter; "optional_..." may also be None
KINDS = {
    "comparison": "text", "year": "optional_year", "period": "text", "context": "text", "previous_period": "text",
    "spread_plan_year": "yes_no", "positive_is_good": "yes_no", "base_name": "optional_text", "reference_name": "optional_text",
    "title_organization": "optional_text", "title_measure": "optional_text", "title_unit": "optional_text", "title_layout": "text",
    "numbers_decimals": "whole", "numbers_percent_decimals": "whole", "numbers_text_fontsize": "optional_number",
    "display_language": "text", "display_value_kind": "text", "display_ac_fc": "text", "display_split_waterfall": "yes_no",
    "display_view": "optional_text", "display_light_plan_fill": "yes_no", "display_left_totals": "text",
    "display_scenario_labels": "text", "display_axis_names": "text", "display_detail_labels": "yes_no",
    "display_number_style": "text", "display_reference_numbers": "yes_no", "display_guide_lines": "yes_no",
    "display_closed_line": "yes_no", "display_triangles": "text", "display_scaling_band": "optional_number",
    "ytd": "yes_no", "ytd_numbers": "yes_no", "ytd_color": "text", "ytd_size": "whole", "ytd_ac_name": "optional_text",
    "ytd_fc_name": "optional_text",
    "variance_context": "yes_no", "variance_main_percent": "yes_no", "variance_context_percent": "yes_no",
    "variance_storydeltas": "yes_no", "variance_mode": "text",
    "multiples": "optional_text", "multiples_sort": "text", "multiples_direction": "text", "multiples_top_n": "whole",
    "multiples_total_chart": "text", "multiples_totals": "text", "multiples_rows": "whole", "multiples_arrangement": "text",
    "multiples_blank_name": "optional_text",
    "table_variance_headers": "text", "table_calculation": "text", "table_markers": "yes_no", "table_forecast_mark": "yes_no",
    "annotations_ellipses": "texts", "annotations_story_percent": "texts", "annotations_story_colors": "name_map",
    "annotations_markers": "list", "annotations_marker_style": "text",
    "footnote": "optional_text", "footnote_size": "text", "footnote_reserve": "yes_no",
    "months_layout": "text", "months_part_labels": "text", "months_labels": "whole",
    "scenario_names": "name_map",
    "last_closed_month": "optional_whole", "data_date": "any", "filter_text": "optional_text", "highlight_months": "months",
    "resolution": "resolution",
}
OPTIONAL = {"optional_text": "text", "optional_whole": "whole", "optional_number": "number", "optional_year": "year", "any": "any"}
# The check, what it wants and an example
CHECKS = {
    "text": (lambda v: isinstance(v, str), "a text", '"..."'),
    "yes_no": (_is_bool, "True or False", "True"),
    "whole": (_is_whole, "a whole number", "1"),
    "number": (_is_number, "a number", "12"),
    "year": (lambda v: _is_whole(v) or isinstance(v, str), "a year", "2026"),
    "texts": (_is_list, "a list of texts", '["total"]'),
    "list": (_is_list, "a list", "[(1, 5)]"),
    "months": (_is_list, "a list of months", "[3, 4]"),
    "name_map": (lambda v: isinstance(v, dict), "a dict of texts", '{"PL": "Budget"}'),
    "resolution": (lambda v: _is_list(v) and len(v) == 2 and all(_is_whole(p) for p in v), "(width, height) in whole pixels",
                   "(1920, 1080)"),
    "any": (lambda v: True, "", ""),
}
# The items of the lists
ITEMS = {"texts": "text", "months": "whole"}
