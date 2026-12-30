"""
The column chart of the new generation: ``cbc.next.ColumnChart``. It follows the Power BI column chart of Clean
Business Chart: the same comparisons, numbers, texts and small multiples.

It computes everything (``chart.model``, ``chart.cells``, ``chart.title``, ``chart.table``) and draws the chart:
``chart.save("chart.png")``, ``chart.show()``, or the picture itself in Jupyter. The views: the extended chart
(``display_view="chart"``), the values (``display_view="values"``, the default of small multiples), the variances (``"variance"``), the
variances in percent (``"percent"``) and the variances above the values (``"combined"``).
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


EXAMPLE = {
    "PY": [14, 16, 14, 17, 19, 17, 19, 22, 16, 17, 16, 22],
    "PL": [11, 10, 10, 10, 10, 10, 15, 14, 15, 15, 15, 19],
    "AC": [15, 13, 16, 7, 5, 6, 17, 11, None, None, None, None],
    "FC": [None, None, None, None, None, None, None, None, 26, 22, 13, 29],
}


def example_data(year: object = None) -> pd.DataFrame:
    """The example of the visual (the data of the classic column chart), in millions, in the current year"""
    year = int(year) if year is not None else dt.date.today().year
    frame = {"Year": [year] * 12, "Month": list(range(1, 13))}
    frame.update({s: [None if v is None else v * 1e6 for v in values] for s, values in EXAMPLE.items()})
    return pd.DataFrame(frame)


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


def flat(name: str | None) -> str | None:
    """A name on one line: a new line in it ("\\n", for the chart) is left out, without a space ("Sales\\nbudget": Salesbudget)"""
    return name.replace("\n", "") if name else name


class ColumnChart:
    """
    A column chart with a waterfall, following the IBCS: the months, the totals left and right, the variances and
    their waterfall, small multiples.

    ``data`` is a pandas DataFrame with a row per month (and per small multiple): ``Year`` and ``Month`` (or
    ``Date``), the scenarios ``PY``, ``PL``, ``AC``, ``FC`` (and ``PL2``, ``AC2``, ``FC2`` for versions), the amounts
    in their real unit (15000000, not 15: the chart chooses k, m or b itself). ``columns`` translates other column
    names, e.g. ``{"Omzet": "AC"}``. The other parameters are those of ColumnSettings.
    """

    def __init__(self, data: pd.DataFrame | None = None, columns: dict[str, str] | None = None, **settings):
        self.settings = ColumnSettings(**settings)
        s = self.settings
        # Without data: the example of the visual (with the CBC logo and "Example" over it)
        self.example = data is None
        if self.example:
            data, columns = example_data(s.year), None
        self._data = Data(data, columns, s.multiples)
        self._formatter = NumberFormatter(s.display_language)
        if self.example:
            # The example has no field names: its measure is "Net sales" ("Netto-omzet")
            self._data.field_names = {scenario: self._text("Example_Measure") for scenario in self._data.field_names}
        whole = read_input(self._data, None if self.example else s.year, s.last_closed_month)
        self.model: ChartModel = build_model(whole, self._options())
        # The unit: from the Unit column of the data, else from the parameter; never empty
        self.unit = self.model.data_unit or (s.title_unit or "").strip() or ("USD" if self.example else "")
        if not self.unit:
            raise ValueError("unit is missing: give unit='EUR' (or a Unit column in the data)")
        self._labels: list[str] = []
        self._years = False
        if s.multiples:
            self._labels, self._years = self._data.multiple_labels()
        self.view = s.display_view or ("values" if s.multiples else "chart")
        # Ratios have no totals nor waterfall: the extended chart is the chart of the values and the variances
        if s.display_value_kind == "ratios" and self.view == "chart":
            self.view = "combined"
        from ._annotations import Annotations
        self.annotations = Annotations(s)
        unknown = sorted(self.annotations.multiples() - set(self._labels)) if s.multiples else sorted(self.annotations.multiples())
        if unknown:
            raise ValueError(f"annotations: {unknown[0]!r} is not a small multiple" +
                             (f" (they are {', '.join(map(repr, self._labels[:5]))})" if self._labels else " (there are none)"))
        self.cells: list[MultipleCell] | None = self._multiple_cells() if s.multiples else None
        self.title: list[str] = self._title_lines()
        self.notes: list[str] = self._notes()
        self.footnote: list[str] = self._footnote_lines()
        self.message: str | None = self._text(self.model.error, *self.model.error_args) if self.model.error else None

    # ---- texts ----

    def _text(self, key: str, *args: str) -> str:
        value = TEXTS[self.settings.display_language].get(key, key)
        for i, arg in enumerate(args):
            value = value.replace(f"{{{i}}}", str(arg))
        return value

    def name(self, scenario: str) -> str:
        """The name of a scenario in the texts around the chart (title, notes, table): a new line in it ("\\n") is left out"""
        return flat(self.model.names[scenario])

    def _options(self, **changes) -> ModelOptions:
        s = self.settings
        options = ModelOptions(
            comparison=s.model_comparison(), period=s.period, context=s.model_context(), previous_period=s.previous_period,
            spread_plan_year=s.spread_plan_year, split_waterfall=s.display_split_waterfall, ac_fc=s.display_ac_fc,
            max_decimals=s.numbers_decimals, max_percent_decimals=s.numbers_percent_decimals, names=s.scenario_names,
            base_name=s.base_name, reference_name=s.reference_name, quarters=s.months_layout == "quarters", ratio=s.display_value_kind == "ratios")
        return replace(options, **changes)

    def base_text(self, model: ChartModel | None = None) -> str:
        """The base of the comparison: "AC&FC" (or its own name)"""
        model = model or self.model
        parts = [self.name(p.scenario) for p in model.totals.base_parts]
        return flat(model.estimate_names["base"]) or ("&".join(parts) if parts else self.name(model.comparison.main))

    def reference_text(self, model: ChartModel | None = None) -> str:
        """The reference: "PL"; a version comparison has two parts: AC2&FC2 (or its own name)"""
        model = model or self.model
        names = list(dict.fromkeys(self.name(p.scenario) for p in model.totals.reference_parts))
        return flat(model.estimate_names["reference"]) or ("&".join(names) if len(names) > 1 else self.name(model.comparison.reference))

    def comparison_text(self) -> str:
        return f"{self.base_text()} {self._text('Title_Versus')} {self.reference_text()}"

    def _unit_text(self) -> str:
        return self.model.multiplier.symbol + self.unit

    def _title_period(self) -> str | None:
        """"2026", or "2026-01..2026-08" when not all months take part"""
        model = self.model
        if not model.year or model.period.complete or not model.comparison_available:
            return model.year
        if len(model.months) == 4:
            return f"{model.year}-Q{model.period.first + 1}..{model.year}-Q{model.period.last + 1}"
        return f"{model.year}-{model.period.first + 1:02d}..{model.year}-{model.period.last + 1:02d}"

    def month_labels(self, visual_width: float, size: float) -> list[str]:
        """The month names under the columns: three letters, or one when a month is too narrow (or when chosen)"""
        if self.settings.months_layout == "quarters":
            return ["Q1", "Q2", "Q3", "Q4"]
        long = MONTHS[self.settings.display_language]
        fits = visual_width / 20 >= size * 2.2
        return list(long) if self.settings.months_labels == 3 and fits else [name[0] for name in long]

    def period_label(self, model: ChartModel | None = None) -> str:
        """Under the totals: the year, or "Jan..Aug" when not all months take part"""
        model = model or self.model
        long = MONTHS[self.settings.display_language]
        if not model.period.complete:
            if len(model.months) == 4:
                return f"Q{model.period.first + 1}..Q{model.period.last + 1}"
            return f"{long[model.period.first]}..{long[model.period.last]}"
        return model.year or self._text("Table_Total")

    def previous_period_label(self, model: ChartModel | None = None) -> str:
        """Under a PY column shown as the actuals of the previous year (separate left totals): that year, or the same months"""
        model = model or self.model
        if model.period.complete and model.year and str(model.year).lstrip("-").isdigit():
            return str(int(model.year) - 1)
        return self.period_label(model)

    def range_label(self, months: list[int]) -> str:
        """The months of a part of a split column: "1..8", "01..08" or "Jan..Aug"; runs joined with "+" (1..6+9..12)"""
        style = self.settings.months_part_labels

        def name(index: int) -> str:
            if self.settings.months_layout == "quarters":
                return f"Q{index + 1}"
            return str(index + 1) if style == "short" else f"{index + 1:02d}" if style == "numbers" else MONTHS[self.settings.display_language][index]
        ordered = sorted(set(months))
        runs, start = [], 0
        for i in range(1, len(ordered) + 1):
            if i == len(ordered) or ordered[i] != ordered[i - 1] + 1:
                first, last = ordered[start], ordered[i - 1]
                runs.append(name(first) if first == last else f"{name(first)}..{name(last)}")
                start = i
        return "+".join(runs)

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
        if key == "delta_percent":
            return self._text("Title_SortedByTotals", f"Δ{reference}%")
        return ""

    def _no_title(self) -> bool:
        return self.settings.title_layout == "none"

    def title_lead(self) -> str:
        """The start of the first title line: the organization, with "Top N" when not all small multiples are shown"""
        top_n = self._top_n()
        organization = (self.settings.title_organization or "").strip() or (self._text("Example_Organization") if self.example else "")
        return " – ".join(t for t in [organization, self._text("Title_TopN", str(top_n)) if top_n else ""] if t)

    def title_parts(self, filter_text: str | None = None) -> list[list[tuple[str, bool]]]:
        """
        The title lines as parts (text, bold): the organization (Top N, after a comma the filter), the measure (bold) in
        its unit (with the sorting), the period and the comparison. Empty lines are left out; one line joins them.
        """
        if self._no_title():
            return []
        s = self.settings
        filter_text = (s.filter_text or "").strip() if filter_text is None else filter_text
        first = ", ".join(t for t in [self.title_lead(), filter_text] if t)
        unit = self._unit_text()
        sorted_by = self._sorted_by_text()
        measure = (s.title_measure or "").strip() or (self._text("Example_Measure") if self.example else self.model.measure_name)
        rest = (f" {self._text('Title_In')} {unit}" if unit else "") + (f" ({sorted_by})" if sorted_by else "")
        comparison = (self.base_text() if self.view == "values" else self.comparison_text()) if self.model.comparison_available else None
        period_line = " ".join(t for t in [self._title_period(), comparison] if t)
        candidates = ([(first, False)], [(measure, True), (rest, False)], [(period_line, False)])
        lines = [line for line in candidates if "".join(text for text, _ in line)]
        if s.title_layout == "one":
            joined: list[tuple[str, bool]] = []
            for i, line in enumerate(lines):
                joined += ([(" | ", False)] if i else []) + line
            return [joined]
        return lines

    def _title_lines(self) -> list[str]:
        return ["".join(text for text, _ in line) for line in self.title_parts()]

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
        month = MONTHS[self.settings.display_language][date.month - 1].lower()
        return f"{date.day:02d}-{month}-{date.year}"

    def _footnote_lines(self) -> list[str]:
        return self.footnote_lines(False)

    def footnote_lines(self, filter_shortened: bool) -> list[str]:
        """
        The footnote (with the data date for &D&), a note on a spread annual plan, and the whole filter when it is
        shortened in the title ("* ...") or when there is no title
        """
        s = self.settings
        text = (s.footnote or "").strip().replace("&D&", self._data_date_text())
        notes = [self._text("Note_PlanSpread", self.name("PL"))] if self.model.plan_spread else []
        filter_text = (s.filter_text or "").strip()
        filter_line = filter_text if self._no_title() else f"* {filter_text}" if filter_shortened and filter_text else ""
        lines = [line for line in [text, *notes, filter_line] if line]
        return lines if lines or not s.footnote_reserve else ["\u00a0"]

    # ---- small multiples ----

    def _multiple_name(self, label: str) -> str | None:
        if label != BLANK:
            return None
        return (self.settings.multiples_blank_name or "").strip() or self._text("SmallMultiples_Blank")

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
            return t.delta if key == "delta" else (t.delta_percent or 0) if key == "delta_percent" else t.base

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
        # The variance charts always get the average (IBCS: in the bottom right corner)
        total_cell = "average" if s.multiples_total_chart == "none" and self.view in ("variance", "percent", "combined") else s.multiples_total_chart
        if total_cell != "none" and len(self._labels) > 1:
            average = total_cell == "average"
            cells.append(MultipleCell(self._text("SmallMultiples_Average" if average else "SmallMultiples_Total", str(len(self._labels))),
                                      list(self._labels), average, not average, True, 1 if average else 2, None, None,
                                      self._cell_model(list(self._labels), average)))
        self._check_aggregate(cells)
        return cells

    def cell_header(self, cell: MultipleCell) -> list[tuple[str, str]]:
        """
        The name of a small multiple, with the totals of the values after it ("Product A – Totals: ▨ 90 ■ 90") when they go in
        the title: pieces ("text", text) and ("swatch", scenario)
        """
        model = cell.model
        # Ratios do not add up: no totals
        if self.settings.multiples_totals != "title" or self.settings.display_value_kind == "ratios" or self.view not in ("values", "combined") \
                or cell.message or model is None or model.error:
            return [("text", cell.shown_name)]
        from ._draw_values import total_items
        items = total_items(model, self.view, self.settings.variance_mode == "waterfall", self._formatter)
        pieces: list[tuple[str, str]] = [("text", f"{cell.shown_name} \u2013 {self._text('SmallMultiples_Totals')}" if items else cell.shown_name)]
        for k, item in enumerate(items):
            # Between two totals about three spaces, so each square clearly goes with the number after it
            shown = item.text if item.pattern else self._formatter.value(item.value / model.multiplier.denominator, model.decimals.totals)
            pieces += [("text", " " if k == 0 else "\u00a0\u00a0 "), ("swatch", item), ("text", "\u00a0" + shown)]
        return pieces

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
                aggregate.message = self._text(key, MONTHS[self.settings.display_language][k], names)
                return

    # ---- output ----

    @property
    def table(self) -> pd.DataFrame:
        """The computed numbers per month (in the real unit), as a DataFrame"""
        names = MONTHS[self.settings.display_language]
        rows = [{
            "month": names[m.index], "base": m.base, "base_scenario": m.base_scenario, "reference": m.reference,
            "reference_scenario": m.reference_scenario, "delta": m.delta, "delta_percent": m.delta_percent,
            "waterfall_start": m.waterfall_start, "waterfall_end": m.waterfall_end, "context_delta": m.context_delta,
            "context_delta_percent": m.context_delta_percent, "included": m.included,
        } for m in self.model.months]
        return pd.DataFrame(rows)

    def draw(self, resolution: tuple[int, int] | None = None):
        """The picture (a matplotlib figure is in .figure) at the resolution of the settings, or the one given"""
        from ._canvas import Canvas
        return self._drawn(Canvas.for_resolution(resolution or self.settings.resolution))

    def draw_layout(self, width: float, height: float, scale: float = 1):
        """The picture made at a layout of its own size (the gallery: the size of a Power BI preview)"""
        from ._canvas import Canvas
        return self._drawn(Canvas(width, height, scale))

    def _drawn(self, canvas):
        """Draws on the canvas; the table view makes the picture higher when its tables need more room (a picture cannot scroll)"""
        from ._canvas import Canvas
        from ._render import INSET, font_size, render
        if self.view == "table" and not self.message:
            size = font_size(canvas.width - 2 * INSET, canvas.height - 2 * INSET, self.settings.numbers_text_fontsize)
            dry = canvas.dry()
            render(self, dry, size)
            if dry.overflow > 0:
                canvas = Canvas(canvas.width, canvas.height + dry.overflow, canvas.scale)
            render(self, canvas, size)
            return canvas
        render(self, canvas)
        return canvas

    @property
    def figure(self):
        """The matplotlib figure of the chart"""
        return self.draw().figure

    def save(self, filename, resolution: tuple[int, int] | None = None) -> None:
        """Saves the chart: .png in the resolution (default that of the settings), .svg and .pdf as vectors"""
        self.draw(resolution).save(filename)

    def show(self) -> None:
        """Shows the chart: in Jupyter in the notebook, else in a window of matplotlib"""
        png = self._repr_png_()
        try:
            from IPython import get_ipython
            from IPython.display import Image, display
            if get_ipython() is not None:
                display(Image(data=png))
                return
        except ImportError:
            pass
        import io

        import matplotlib.image as mpimg
        import matplotlib.pyplot as plt
        picture = mpimg.imread(io.BytesIO(png))
        window = plt.figure(figsize=(picture.shape[1] / 100, picture.shape[0] / 100), dpi=100)
        window.figimage(picture)
        plt.show()

    def _repr_png_(self) -> bytes:
        import io
        buffer = io.BytesIO()
        self.draw().save(buffer, format="png")
        return buffer.getvalue()

    def __repr__(self) -> str:
        t = self.model.totals
        return f"<ColumnChart {self.comparison_text()}: {t.base:g} vs {t.reference:g} ({'' if t.delta < 0 else '+'}{t.delta:g})>" \
            if not math.isnan(t.base) else "<ColumnChart>"
