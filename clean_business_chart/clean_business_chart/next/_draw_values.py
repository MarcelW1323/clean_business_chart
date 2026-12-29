"""
The chart of the values (the view "values", e.g. of small multiples), drawn as the Power BI visual draws it
(columnSimpleView.ts): the monthly values AC&FC without comparison, the scenario names next to the first and the last
column, and for small multiples the totals beside the chart and the scaling indicator of a total with its own scale.
"""

from __future__ import annotations

from ._canvas import Canvas
from ._draw_column import SELECTED, ZERO_LINE, ColumnDrawing, scenario_style
from ._model import ChartModel

# The order of the totals of a small multiple: the older version before the newer one (PY, PL, FC, AC)
TOTAL_ORDER = ["PP", "PL2", "PL", "FC2", "FC", "AC2", "AC"]
# A square of the totals is as high and as wide as a capital T
SWATCH = 0.72


def total_items(model: ChartModel) -> list[tuple[str, float]]:
    """The totals of the base, one per scenario (scenario, value), in the order PY, PL, FC, AC"""
    items: dict[str, float] = {}
    for part in model.totals.base_parts:
        items[part.scenario] = items.get(part.scenario, 0) + part.value
    return sorted(items.items(), key=lambda item: TOTAL_ORDER.index(item[0]))


def swatch(canvas: Canvas, x: float, y: float, size: float, scenario: str, html: bool = False) -> None:
    """
    A square in the notation of the scenario: in the chart (the totals beside it) as its columns, or as in the title of a
    small multiple (`html`: a finer hatch, its edge inside)
    """
    style = scenario_style(scenario)
    if style.hatch:
        color, spacing, line = style.hatch
        if html:
            spacing, line = (3 if scenario == "FC" else 4) / 2 ** 0.5, 1 / 2 ** 0.5
        canvas.hatch(x, y, size, size, color, spacing, line, background=style.fill, z=6)
        canvas.rect(x + 0.5, y + 0.5, size - 1, size - 1, stroke=style.stroke, line=1, z=6) if html else \
            canvas.rect(x, y, size, size, stroke=style.stroke, line=1, z=6)
    elif html:
        canvas.rect(x, y, size, size, fill=style.fill, z=6)
        if style.fill != style.stroke:
            canvas.rect(x + 0.5, y + 0.5, size - 1, size - 1, stroke=style.stroke, line=1, z=6)
    else:
        canvas.rect(x, y, size, size, fill=style.fill, stroke=style.stroke, line=1, z=6)


def lines_of(value: str) -> list[str]:
    """The lines of a name: a new line ("\\n") in it starts a new one"""
    return [line.strip() for line in value.split("\n") if line.strip()] or [value]


class ValuesDrawing(ColumnDrawing):
    """The chart of the values in the area (x, y, width, height) of the canvas"""

    def __init__(self, *args, totals_beside: list[tuple[str, float]] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.totals_beside = totals_beside

    def draw(self, scale_factor: float | None = None, scaling_indicator: float | None = None, bottom_min: float | None = None) -> None:
        model = self.model
        chart = self.chart
        size = self.size
        if self.width < 60 or self.height < 60:
            return
        names = model.names
        months = model.months

        def scaled(v):
            return v / model.multiplier.denominator

        def fmt_detail(v):
            return self.formatter.value(scaled(v), model.decimals.details)

        def fmt_total(v):
            return self.formatter.value(scaled(v), model.decimals.totals)

        def measure(value):
            return self.c.measure(value, size)

        # ---- the names of the scenarios next to the first and the last column (an inline legend) ----
        with_data = [m for m in months if m.base is not None]
        first_month = with_data[0] if with_data else None
        last_month = with_data[-1] if with_data else None

        def pair_of(m):
            return [(m.base_scenario, m.base)] if m is not None and m.base is not None and m.base_scenario else []

        left_legend = pair_of(first_month)
        right_legend = [p for p in pair_of(last_month) if not any(p[0] == q[0] for q in left_legend)]

        def legend_width(items):
            return max([0] + [measure(line) for s, _ in items for line in lines_of(names[s])])

        # ---- horizontal: the legend on the left, 12 month slots, the legend on the right (and the totals beside) ----
        label_left = max(size * 2, legend_width(left_legend) + 10)
        totals = self.totals_beside or None
        swatch_size = size * SWATCH
        total_texts = [fmt_total(v) for _, v in totals] if totals else []
        word = chart._text("SmallMultiples_Totals")
        totals_width = max(measure(word), swatch_size + 4 + max(measure(v) for v in total_texts)) if totals else 0
        label_right = (legend_width(right_legend) + 8 if right_legend else size) + (totals_width + size if totals else 0)
        slots = len(months)
        unit = max(1, (self.width - label_left - label_right) / 12)
        slot = unit if slots == 12 else 1.1 * unit
        column_width = slot * 0.65
        month_start = label_left

        def center(i):
            return month_start + (i + 0.5) * slot

        # ---- vertical: the values on the axis ----
        axis_space = size + 6
        room = size + 8
        plot_height = self.height - axis_space
        values = [m.base for m in months if m.base is not None]
        low, high = min([0] + values), max([0] + values)
        if bottom_min is not None:
            low = min(low, bottom_min)
        value_range = high - low
        rooms = room + (room if low < 0 else 0)
        own_factor = max(0, (plot_height - rooms) / value_range) if value_range > 0 else None
        self.last_scale = {"factor": own_factor, "value_max": high, "bottom_min": low, "units": value_range,
                           "fixed_px": self.height - value_range * (own_factor or 0)}
        factor = min(own_factor, scale_factor) if own_factor is not None and scale_factor else (own_factor or 0)
        bottom = plot_height - (room if low < 0 else 0)
        self.y = lambda v: bottom - (v - low) * factor

        # ---- the months ----
        labels = chart.month_labels(self.month_width, self.main_size)
        for i, m in enumerate(months):
            x = center(i)
            base_x = x - column_width / 2
            selected = m.index + 1 in self.highlighted
            if m.base is not None and m.base_scenario:
                if m.actual_part is not None and m.actual_part < m.base:
                    # The running month: the actuals so far, the forecast above them, their numbers inside when they fit
                    self.bar(base_x, column_width, 0, m.actual_part, "AC", selected)
                    self.bar(base_x, column_width, m.actual_part, m.base, "FC", selected)
                    self.column_number(x, self.y(m.actual_part / 2), column_width, abs(self.y(0) - self.y(m.actual_part)), fmt_detail(m.actual_part), True)
                    if m.forecast_part is not None:
                        self.column_number(x, self.y((m.actual_part + m.base) / 2), column_width, abs(self.y(m.actual_part) - self.y(m.base)),
                                           fmt_detail(m.forecast_part), False)
                else:
                    self.bar(base_x, column_width, 0, m.base, "AC" if m.actual_part is not None else m.base_scenario, selected)
                if m.base >= 0:
                    self.text(x, self.y(m.base) - 4, fmt_detail(m.base))
                else:
                    self.text(x, self.y(m.base) + 4, fmt_detail(m.base), "middle", "hanging")
            self.text(x, plot_height + size + 2, labels[m.index], halo=0)
        months_end = month_start + slots * slot
        zero = self.y(0)
        self.line(month_start, zero, months_end, zero, ZERO_LINE, 1.5, z=1)

        # The legend at the height of each column (its middle), kept apart from each other
        def place(items, x0, anchor):
            tags = sorted(((names[s], self.y(v / 2)) for s, v in items), key=lambda tag: -tag[1])
            ys = []
            for k, (label, y) in enumerate(tags):
                # A name with a new line ("\n") takes more lines
                distance = (len(lines_of(label)) + len(lines_of(tags[k - 1][0]))) / 2 * size * 1.15 if k > 0 else 0
                ys.append(min(y, ys[k - 1] - distance) if k > 0 else y)
            for (label, _), y in zip(tags, ys, strict=True):
                lines = lines_of(label)
                with self.c.one_text():
                    for i, line in enumerate(lines):
                        self.text(x0, y - (len(lines) - 1) / 2 * size * 1.15 + i * size * 1.15, line, anchor, "middle")

        if first_month is not None:
            place(left_legend, center(first_month.index) - column_width / 2 - 4, "end")
        if last_month is not None:
            place(right_legend, center(last_month.index) + column_width / 2 + 4, "start")

        last_value = next((m for m in reversed(months) if m.base is not None), None)
        self.geometry = {"zero_y": zero, "indicator_left": month_start - 0.2 * unit,
                         "last_top": (center(last_value.index) + column_width / 2, self.y(last_value.base), last_value.base)
                         if last_value is not None and last_value.base > 0 else None}

        # ---- small multiples: the totals right of the chart, the lowest square on the 0-line ----
        if totals:
            left = self.width - totals_width - 2
            gap = size * 0.45
            y = zero
            for k, (scenario, _) in enumerate(reversed(totals)):
                top = y - swatch_size
                swatch(self.c, self.ox + left, self.oy + top, swatch_size, scenario)
                self.text(left + totals_width, y, total_texts[len(total_texts) - 1 - k], "end", halo=0)
                y = top - gap
            self.text(left, y, word, "start", halo=0)

        # ---- small multiples, the total with its own scale: the scaling indicator (IBCS) ----
        if scaling_indicator is not None and scaling_indicator > 0:
            indicator_y = self.y(scaling_indicator)
            self.geometry["indicator_y"] = indicator_y
            left, right = month_start - 0.2 * unit, months_end + 0.2 * unit
            self.rect(left, min(indicator_y, zero), right - left, abs(zero - indicator_y), fill=SELECTED, alpha=0.2, z=0.5)
            self.line(left, indicator_y, right, indicator_y, SELECTED, 1.5, z=1)
            self.text(right, indicator_y + 3, fmt_total(scaling_indicator), "end", "hanging", color=SELECTED, weight="bold")

