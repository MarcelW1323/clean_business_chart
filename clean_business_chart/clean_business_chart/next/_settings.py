"""
The settings of the column chart: the parameters of ``cbc.next.ColumnChart``, with their defaults and checks.

They follow the format pane of the Power BI column chart (see the table in the documentation of ColumnChart).
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields

COMPARISONS = ("ACFC_PL", "ACFC_PP", "ACFC_FC2", "AC_FC", "FC_PL", "PL_PP", "PL_PL2", "FC_FC2", "AC_AC2")
# Easier to read than PP (the previous period): "ACFC_PY" is "ACFC_PP"
COMPARISON_ALIASES = {"ACFC_PY": "ACFC_PP", "PL_PY": "PL_PP"}
NAME_KEYS = ("AC", "AC1", "AC2", "PY", "PL", "PL1", "PL2", "FC", "FC1", "FC2")


@dataclass
class ColumnSettings:
    """The parameters of the column chart; see ColumnChart for what each one does"""

    comparison: str = "ACFC_PL"
    context: str = "auto"
    positive_is_good: bool = True
    period: str = "year"
    last_closed_month: int | None = None
    year: str | int | None = None
    previous_period: str = "year"
    spread_plan_year: bool = True
    ac_fc: str = "overlap"
    names: dict[str, str] = field(default_factory=dict)
    base_name: str | None = None
    reference_name: str | None = None
    organization: str | None = None
    measure: str | None = None
    unit: str | None = None
    title_layout: str = "three"
    filter_text: str | None = None
    max_decimals: int = 0
    max_percent_decimals: int = 0
    language: str = "en"
    footnote: str | None = None
    footnote_size: str = "same"
    footnote_reserve: bool = False
    data_date: object = None
    view: str | None = None
    multiples: str | None = None
    multiples_sort: str = "data"
    multiples_direction: str = "desc"
    multiples_top_n: int = 0
    multiples_total: str = "none"
    multiples_rows: int = 0
    # The small multiples in columns of charts of their own height ("stacked") or in rows of one height ("grid": one 0-line per row)
    multiples_arrangement: str = "stacked"
    blank_name: str | None = None
    multiples_totals: str = "title"
    # The waterfall in two parts at the last-closed month (also when no month is completed with the reference)
    split_waterfall: bool = False
    # The month names under the columns: "3" (Jan, or J when a month is too narrow) or "1" (J)
    month_labels: str = "3"
    # The months of a part of a split column: "short" (1..8), "numbers" (01..08) or "names" (Jan..Aug)
    part_labels: str = "short"
    # The values of the comparison columns behind (e.g. PL), where they stick out and fit
    reference_numbers: bool = False
    # IBCS 05X: the two totals on the left overlapping ("grouped") or side by side ("separate"; PY then as AC of the previous year)
    left_totals: str = "grouped"
    # The scenario names next to the columns ("beside") or under the axis, below the years and months ("axis", IBCS 05X)
    scenario_labels: str = "beside"
    # A black line after the last-closed month (with AC as the base and months after it)
    closed_line: bool = True
    # The picture in pixels (width, height): 800 x 450 up to 7680 x 4320 (8K)
    resolution: tuple[int, int] = (1920, 1080)

    def __post_init__(self) -> None:
        self.comparison = COMPARISON_ALIASES.get(self.comparison, self.comparison)
        self._choice("comparison", COMPARISONS)
        if self.context == "PY":
            self.context = "pp"
        self._choice("context", ("auto", "pp", "none"))
        self._choice("period", ("year", "closed"))
        self._choice("previous_period", ("year", "month"))
        self._choice("ac_fc", ("overlap", "stacked"))
        self._choice("title_layout", ("three", "one", "none"))
        self._choice("language", ("en", "nl"))
        self._choice("footnote_size", ("same", "smaller"))
        self._choice("multiples_sort", ("data", "name", "base", "delta", "deltaPercent"))
        self._choice("multiples_direction", ("asc", "desc"))
        self._choice("multiples_total", ("none", "total", "average"))
        self._choice("multiples_totals", ("title", "beside", "off"))
        self._choice("multiples_arrangement", ("stacked", "grid"))
        self._choice("month_labels", ("1", "3"))
        self._choice("part_labels", ("short", "numbers", "names"))
        self._choice("left_totals", ("grouped", "separate"))
        self._choice("scenario_labels", ("beside", "axis"))
        if self.view is not None:
            self._choice("view", ("chart", "values"))
        for name in ("max_decimals", "max_percent_decimals"):
            if getattr(self, name) not in (0, 1, 2):
                raise ValueError(f"{name} must be 0, 1 or 2, not {getattr(self, name)!r}")
        if self.last_closed_month is not None and not 1 <= int(self.last_closed_month) <= 12:
            raise ValueError(f"last_closed_month must be a month from 1 to 12, not {self.last_closed_month!r}")
        unknown = [key for key in self.names if key not in NAME_KEYS]
        if unknown:
            raise ValueError(f"names: unknown scenario {unknown[0]!r}; choose from {', '.join(NAME_KEYS)}")
        from ._canvas import MAX_RESOLUTION, MIN_RESOLUTION
        try:
            width, height = (int(v) for v in self.resolution)
        except (TypeError, ValueError):
            raise ValueError(f"resolution must be (width, height) in pixels, e.g. (1920, 1080), not {self.resolution!r}") from None
        if not (MIN_RESOLUTION[0] <= width <= MAX_RESOLUTION[0] and MIN_RESOLUTION[1] <= height <= MAX_RESOLUTION[1]):
            raise ValueError(f"resolution {width}x{height}: the width must be {MIN_RESOLUTION[0]} to {MAX_RESOLUTION[0]} and the height "
                             f"{MIN_RESOLUTION[1]} to {MAX_RESOLUTION[1]} pixels")
        self.resolution = (width, height)
        if self.multiples_top_n < 0 or self.multiples_rows < 0:
            raise ValueError("multiples_top_n and multiples_rows must be 0 or more")

    def _choice(self, name: str, allowed: tuple[str, ...]) -> None:
        value = getattr(self, name)
        if value not in allowed:
            raise ValueError(f"{name} {value!r} does not exist; choose from {', '.join(repr(a) for a in allowed)}")

    @classmethod
    def parameter_names(cls) -> list[str]:
        return [f.name for f in fields(cls)]
