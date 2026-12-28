"""
The column chart of the new generation: ``cbc.next.ColumnChart``. It follows the Power BI column chart of Clean
Business Chart: the same comparisons, numbers, texts and small multiples.

In this version it computes everything (``chart.model``, ``chart.cells``, ``chart.title``, ``chart.table``); drawing
follows in the next step.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass, replace

import pandas as pd

from ._data import BLANK, Data, read_input
from ._model import ChartModel, Decimals, ModelOptions, build_model
from ._numbers import NumberFormatter
from ._settings import ColumnSettings
from ._strings import TEXTS

MONTHS = {
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "nl": ("Jan", "Feb", "Mrt", "Apr", "Mei", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dec"),
}


@dataclass
class MultipleCell:
    """One small multiple: its place in the sorting, its name, and its model (or why it cannot be shown)"""

    label: str
    labels: list[str]
    average: bool
    total: bool
    grey: bool
    span: int
    rank: int | None
    name: str | None
    model: ChartModel | None
    message: str | None = None

    @property
    def shown_name(self) -> str:
        """The name at the top left of the cell: "1. Product C" when sorted"""
        name = self.name or self.label
        return f"{self.rank}. {name}" if self.rank is not None else name


def parse_date(value: object) -> dt.date | None:
    """A date: a date, a date text, or YYYYMMDD as a number or a text (20261011)"""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _from_yyyymmdd(str(int(value))) if float(value).is_integer() else None
    text = str(value).strip()
    if re.fullmatch(r"\d{8}", text):
        return _from_yyyymmdd(text)
    try:
        return pd.Timestamp(text).date()
    except (ValueError, TypeError):
        return None


def _from_yyyymmdd(digits: str) -> dt.date | None:
    try:
        return dt.date(int(digits[:4]), int(digits[4:6]), int(digits[6:8]))
    except ValueError:
        return None


class ColumnChart:
    """
    A column chart with a waterfall, following the IBCS: the months, the totals left and right, the variances and
    their waterfall, small multiples.

    ``data`` is a pandas DataFrame with a row per month (and per small multiple): ``Year`` and ``Month`` (or
    ``Date``), the scenarios ``PY``, ``PL``, ``AC``, ``FC`` (and ``PL2``, ``AC2``, ``FC2`` for versions), the amounts
    in their real unit (15000000, not 15: the chart chooses k, m or b itself). ``columns`` translates other column
    names, e.g. ``{"Omzet": "AC"}``. The other parameters are those of ColumnSettings.
    """

    def __init__(self, data: pd.DataFrame, columns: dict[str, str] | None = None, **settings):
        self.settings = ColumnSettings(**settings)
        s = self.settings
        self._data = Data(data, columns, s.multiples)
        self._formatter = NumberFormatter(s.language)
        whole = read_input(self._data, s.year, s.last_closed_month)
        self.model: ChartModel = build_model(whole, self._options())
        self._labels: list[str] = []
        self._years = False
        if s.multiples:
            self._labels, self._years = self._data.multiple_labels()
        self.view = s.view or ("values" if s.multiples else "chart")
        self.cells: list[MultipleCell] | None = self._multiple_cells() if s.multiples else None
        self.title: list[str] = self._title_lines()
        self.notes: list[str] = self._notes()
        self.footnote: list[str] = self._footnote_lines()
        self.message: str | None = self._text(self.model.error, *self.model.error_args) if self.model.error else None

    # ---- texts ----

    def _text(self, key: str, *args: str) -> str:
        value = TEXTS[self.settings.language].get(key, key)
        for i, arg in enumerate(args):
            value = value.replace(f"{{{i}}}", str(arg))
        return value

    def name(self, scenario: str) -> str:
        return self.model.names[scenario]

    def _options(self, **changes) -> ModelOptions:
        s = self.settings
        options = ModelOptions(
            comparison=s.comparison, period=s.period, context=s.context, previous_period=s.previous_period,
            spread_plan_year=s.spread_plan_year, split_waterfall=s.split_waterfall, ac_fc=s.ac_fc,
            max_decimals=s.max_decimals, max_percent_decimals=s.max_percent_decimals, names=s.names,
            base_name=s.base_name, reference_name=s.reference_name)
        return replace(options, **changes)

    def base_text(self, model: ChartModel | None = None) -> str:
        """The base of the comparison: "AC&FC" (or its own name)"""
        model = model or self.model
        parts = [self.name(p.scenario) for p in model.totals.base_parts]
        return model.estimate_names["base"] or ("&".join(parts) if parts else self.name(model.comparison.main))

    def reference_text(self, model: ChartModel | None = None) -> str:
        """The reference: "PL"; a version comparison has two parts: AC2&FC2 (or its own name)"""
        model = model or self.model
        names = list(dict.fromkeys(self.name(p.scenario) for p in model.totals.reference_parts))
        return model.estimate_names["reference"] or ("&".join(names) if len(names) > 1 else self.name(model.comparison.reference))

    def comparison_text(self) -> str:
        return f"{self.base_text()} {self._text('Title_Versus')} {self.reference_text()}"

    def _unit_text(self) -> str:
        unit = self.model.data_unit or (self.settings.unit or "").strip()
        return self.model.multiplier.symbol + unit

    def _title_period(self) -> str | None:
        """"2026", or "2026-01..2026-08" when not all months take part"""
        model = self.model
        if not model.year or model.period.complete or not model.comparison_available:
            return model.year
        return f"{model.year}-{model.period.first + 1:02d}..{model.year}-{model.period.last + 1:02d}"

    def _top_n(self) -> int:
        top_n = self.settings.multiples_top_n
        return top_n if len(self._labels) > 1 and top_n > 0 and len(self._labels) > top_n else 0

    def _sorted_by_text(self) -> str:
        if len(self._labels) < 2 or self._years:
            return ""
        reference = self.reference_text()
        key = self.settings.multiples_sort
        if key == "name":
            return self._text("Title_SortedBy", "A–Z")
        if key == "base":
            return self._text("Title_SortedByTotals", self.base_text())
        if key == "delta":
            return self._text("Title_SortedByTotals", f"Δ{reference}")
        if key == "deltaPercent":
            return self._text("Title_SortedByTotals", f"Δ{reference}%")
        return ""

    def _no_title(self) -> bool:
        return self.settings.title_layout == "none"

    def _title_lines(self) -> list[str]:
        """The title: organization (Top N, filter), the measure in its unit (sorting), the period and the comparison"""
        if self._no_title():
            return []
        s = self.settings
        top_n = self._top_n()
        first = " – ".join(t for t in [(s.organization or "").strip(), self._text("Title_TopN", str(top_n)) if top_n else ""] if t)
        first = ", ".join(t for t in [first, (s.filter_text or "").strip()] if t)
        unit = self._unit_text()
        sorted_by = self._sorted_by_text()
        measure = (s.measure or "").strip() or self.model.measure_name
        measure_line = measure + (f" {self._text('Title_In')} {unit}" if unit else "") + (f" ({sorted_by})" if sorted_by else "")
        comparison = (self.base_text() if self.view == "values" else self.comparison_text()) if self.model.comparison_available else None
        period_line = " ".join(t for t in [self._title_period(), comparison] if t)
        lines = [line for line in (first, measure_line, period_line) if line]
        return [" | ".join(lines)] if s.title_layout == "one" else lines

    def _notes(self) -> list[str]:
        """The notes under the chart"""
        model = self.model
        notes = []
        if model.multiple_years and model.year:
            notes.append(self._text("Note_MultipleYears", model.year))
        if model.year_unchecked and model.year:
            notes.append(self._text("Note_YearNotChecked", model.year))
        if model.invalid_months:
            notes.append(self._text("Note_InvalidMonths", ", ".join(model.invalid_months)))
        notes.extend(self._text(key) for key in model.warnings)
        if model.plan_year_conflict:
            def shown(v: float) -> str:
                return self._formatter.value(v / model.multiplier.denominator, model.decimals.totals)
            conflict = model.plan_year_conflict
            notes.append(self._text("Note_PlanMonthZeroConflict", shown(conflict["annual"]), shown(conflict["monthly"])))
        if not model.comparison_available and not model.error and "Note_PlanYearOnlyComparison" not in model.warnings:
            c = model.comparison
            notes.append(self._text("Note_NoComparison", f"{self.name(c.main)} {self._text('Title_Versus')} {self.name(c.reference)}"))
        return notes

    def _data_date_text(self) -> str:
        date = parse_date(self.settings.data_date)
        if date is None:
            return ""
        month = MONTHS[self.settings.language][date.month - 1].lower()
        return f"{date.day:02d}-{month}-{date.year}"

    def _footnote_lines(self) -> list[str]:
        """The footnote (with the data date for &D&), a note on a spread annual plan, and without a title the filter"""
        s = self.settings
        text = (s.footnote or "").strip().replace("&D&", self._data_date_text())
        notes = [self._text("Note_PlanSpread", self.name("PL"))] if self.model.plan_spread else []
        filter_line = (s.filter_text or "").strip() if self._no_title() else ""
        lines = [line for line in [text, *notes, filter_line] if line]
        return lines if lines or not s.footnote_reserve else ["\u00a0"]

    # ---- small multiples ----

    def _multiple_name(self, label: str) -> str | None:
        if label != BLANK:
            return None
        return (self.settings.blank_name or "").strip() or self._text("SmallMultiples_Blank")

    def _cell_options(self) -> ModelOptions:
        shared = (self.model.multiplier, Decimals(**vars(self.model.decimals)))
        common = None if self._years else ([m.index for m in self.model.months if m.included], self.model.last_closed)
        return self._options(shared=shared, common_period=common)

    def _cell_model(self, labels: list[str], average: bool) -> ChartModel:
        s = self.settings
        return build_model(read_input(self._data, s.year, s.last_closed_month, labels, average), self._cell_options())

    def _multiple_cells(self) -> list[MultipleCell]:
        """The cells in the chosen order: the Top N (the rest together), then the total or the average"""
        s = self.settings
        entries = [(label, order, self._cell_model([label], False)) for order, label in enumerate(self._labels)]

        def value_of(model: ChartModel, key: str) -> float:
            t = model.totals
            return t.delta if key == "delta" else (t.delta_percent or 0) if key == "deltaPercent" else t.base

        key = s.multiples_sort
        sign = 1 if s.multiples_direction == "asc" else -1
        kept, rest = entries, []
        top_n = s.multiples_top_n
        if top_n > 0 and len(entries) > top_n:
            rank_key = "base" if key in ("data", "name") else key
            ranked = sorted(entries, key=lambda e: -value_of(e[2], rank_key))
            kept, rest = ranked[:top_n], ranked[top_n:]
        if key == "data" or self._years:
            kept = sorted(kept, key=lambda e: e[1])
        elif key == "name":
            kept = sorted(kept, key=lambda e: e[0].casefold(), reverse=sign < 0)
        else:
            kept = sorted(kept, key=lambda e: (sign * value_of(e[2], key), e[1]))
        ranked_names = key != "data" and not self._years
        cells = [MultipleCell(label, [label], False, False, False, 1, k + 1 if ranked_names else None, self._multiple_name(label), model)
                 for k, (label, _, model) in enumerate(kept)]
        if rest:
            labels = [e[0] for e in rest]
            cells.append(MultipleCell(self._text("SmallMultiples_Other", str(len(rest))), labels, False, False, False, 1, None, None,
                                      self._cell_model(labels, False)))
        if s.multiples_total != "none" and len(self._labels) > 1:
            average = s.multiples_total == "average"
            cells.append(MultipleCell(self._text("SmallMultiples_Average" if average else "SmallMultiples_Total", str(len(self._labels))),
                                      list(self._labels), average, not average, True, 1 if average else 2, None, None,
                                      self._cell_model(list(self._labels), average)))
        self._check_aggregate(cells)
        return cells

    def _check_aggregate(self, cells: list[MultipleCell]) -> None:
        """The total or the average only when every month has the same scenarios in all charts"""
        aggregate = next((c for c in cells if c.grey), None)
        normal = [c.model for c in cells if not c.grey and c.model is not None and not c.model.error]
        if aggregate is None or not normal:
            return
        for k in range(max(len(m.months) for m in normal)):
            bases: list[str] = []
            references: list[str] = []
            for model in normal:
                m = model.months[k]
                if m.base is None and m.reference is None:
                    continue
                if m.base_scenario:
                    name = f"{self.name('AC')}+{self.name('FC')}" if m.actual_part is not None else self.name(m.base_scenario)
                    bases.append(name) if name not in bases else None
                if m.reference is not None and not m.filled:
                    name = self.name(m.reference_scenario or model.comparison.reference)
                    references.append(name) if name not in references else None
            if len(bases) > 1 or len(references) > 1:
                names = "/".join(bases if len(bases) > 1 else references)
                key = "Error_MultipleTotalScenarios" if aggregate.total else "Error_MultipleAverageScenarios"
                aggregate.message = self._text(key, MONTHS[self.settings.language][k], names)
                return

    # ---- output ----

    @property
    def table(self) -> pd.DataFrame:
        """The computed numbers per month (in the real unit), as a DataFrame"""
        names = MONTHS[self.settings.language]
        rows = [{
            "month": names[m.index], "base": m.base, "base_scenario": m.base_scenario, "reference": m.reference,
            "reference_scenario": m.reference_scenario, "delta": m.delta, "delta_percent": m.delta_percent,
            "waterfall_start": m.waterfall_start, "waterfall_end": m.waterfall_end, "context_delta": m.context_delta,
            "context_delta_percent": m.context_delta_percent, "included": m.included,
        } for m in self.model.months]
        return pd.DataFrame(rows)

    def show(self) -> None:
        raise NotImplementedError("Drawing the new column chart comes in the next version; chart.table shows the numbers")

    def save(self, filename: str) -> None:
        raise NotImplementedError("Drawing the new column chart comes in the next version; chart.table shows the numbers")

    def __repr__(self) -> str:
        t = self.model.totals
        return f"<ColumnChart {self.comparison_text()}: {t.base:g} vs {t.reference:g} ({'' if t.delta < 0 else '+'}{t.delta:g})>" \
            if not math.isnan(t.base) else "<ColumnChart>"
