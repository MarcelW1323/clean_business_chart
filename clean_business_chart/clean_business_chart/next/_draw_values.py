"""
The simpler charts (they suit small multiples), drawn as the Power BI visual draws them (columnSimpleView.ts): only the
monthly values AC&FC without comparison ("values"), the monthly variances ("variance", e.g. ΔPL), the variances in
percent as pins ("percent"), or the variances above the values with the comparison next to them ("combined"). The
variances can also be cumulated (variance_mode="waterfall"): a waterfall from 0 with the storytelling variance on the
right. No total columns; the scenario names next to the first and the last column, and for small multiples the totals
beside the chart and the scaling indicator of a total with its own scale.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import _draw_panels as panels
from ._canvas import Canvas
from ._draw_column import (
    BACKGROUND,
    BAD,
    DARK,
    GOOD,
    HATCH_LINE,
    HATCH_SPACING,
    LINE,
    SELECTED,
    WATERFALL_HALO,
    ZERO_LINE,
    ColumnDrawing,
    month_solid_part,
    scenario_style,
)
from ._model import ChartModel

# The order of the totals of a small multiple: the older version before the newer one (PY, PL, FC, AC)
TOTAL_ORDER = ["PP", "PL2", "PL", "FC2", "FC", "AC2", "AC"]
# A square of the totals is as high and as wide as a capital T
SWATCH = 0.72
SIMPLE_VIEWS = ("values", "variance", "percent", "combined")


@dataclass
class TotalItem:
    """A total of a small multiple: a scenario with its total, or (pattern "solid"/"hatched") the total variance with its text"""

    scenario: str
    value: float
    pattern: str | None = None
    text: str | None = None


def total_items(model: ChartModel, kind: str = "values", waterfall: bool = False, formatter=None) -> list[TotalItem]:
    """
    The totals, one per scenario, in the order PY, PL, FC, AC: of the base, with the variances above the values also of the
    comparison and (not as a waterfall: that shows its total itself) the total variance, in the notation of the last
    variance bar
    """
    t = model.totals
    parts = [*t.reference_parts, *t.base_parts] if kind == "combined" else t.base_parts
    values: dict[str, float] = {}
    for part in parts:
        values[part.scenario] = values.get(part.scenario, 0) + part.value
    items = [TotalItem(s, v) for s, v in sorted(values.items(), key=lambda item: TOTAL_ORDER.index(item[0]))]
    if kind == "combined" and not waterfall and formatter is not None:
        last = next((m for m in reversed(model.months) if m.delta is not None), None)
        items.append(TotalItem("AC", t.delta, "hatched" if last and last.base_scenario == "FC" else "solid",
                               formatter.delta(t.delta / model.multiplier.denominator, model.decimals.totals)))
    return items


def swatch(canvas: Canvas, x: float, y: float, size: float, item: TotalItem | str, html: bool = False, positive_is_good: bool = True) -> None:
    """
    A square in the notation of the scenario (or green/red for the total variance): in the chart (the totals beside it) as
    its columns, or as in the title of a small multiple (`html`: a finer hatch, its edge inside)
    """
    item = item if isinstance(item, TotalItem) else TotalItem(item, 0)
    if item.pattern:
        color = GOOD if (item.value >= 0) == positive_is_good else BAD
        if item.pattern == "solid":
            canvas.rect(x, y, size, size, fill=color, stroke=None if html else color, line=1, z=6)
            return
        spacing, line = (3 / 2 ** 0.5, 1 / 2 ** 0.5) if html else (HATCH_SPACING, HATCH_LINE)
        canvas.hatch(x, y, size, size, color, spacing, line, background=BACKGROUND, z=6)
        canvas.rect(x + 0.5, y + 0.5, size - 1, size - 1, stroke=color, line=1, z=6) if html else \
            canvas.rect(x, y, size, size, stroke=color, line=1, z=6)
        return
    scenario = item.scenario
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
    """A simpler chart (kind: values, variance, percent, combined) in the area (x, y, width, height) of the canvas"""

    def __init__(self, *args, totals_beside: list[TotalItem] | None = None, kind: str = "values", **kwargs):
        super().__init__(*args, **kwargs)
        self.totals_beside = totals_beside
        self.kind = kind

    def draw(self, scale_factor: float | None = None, scaling_indicator: float | None = None, bottom_min: float | None = None) -> None:
        model = self.model
        chart = self.chart
        settings = chart.settings
        size = self.size
        kind = self.kind
        self.content_top = float("inf")
        if self.width < 60 or self.height < 60:
            return
        t = model.totals
        ref = model.comparison.reference
        names = model.names
        months = model.months
        f = self.formatter

        def scaled(v):
            return v / model.multiplier.denominator

        def fmt_detail(v):
            return f.value(scaled(v), model.decimals.details)

        def fmt_total(v):
            return f.value(scaled(v), model.decimals.totals)

        def fmt_delta(v, total=False):
            return f.delta(scaled(v), model.decimals.totals if total else model.decimals.details)

        def fmt_percent(v):
            return f.delta(v, model.decimals.percent)

        def measure(value):
            return self.c.measure(value, size)

        reference_parts = list(dict.fromkeys(names[p.scenario] for p in t.reference_parts))
        reference_name = model.estimate_names["reference"] or ("&".join(reference_parts) if len(reference_parts) > 1 else names[ref])
        reference_name = reference_name.replace("\n", "")

        show_values = kind in ("values", "combined")
        show_reference = kind == "combined"
        show_variance = kind in ("variance", "combined")
        # Ratios: no waterfall (variances of ratios do not add up) and thin columns
        ratio = settings.display_value_kind == "ratios"
        waterfall = show_variance and settings.variance_mode == "waterfall" and not ratio
        show_percent = kind == "percent"

        # ---- the names of the scenarios next to the first and the last month pair (an inline legend) ----
        def has_reference(m):
            return show_reference and m.reference is not None and not m.filled

        with_data = [m for m in months if m.base is not None or has_reference(m)]
        first_month = with_data[0] if with_data else None
        last_month = with_data[-1] if with_data else None

        def pair_of(m):
            if m is None:
                return []
            pair = [(m.reference_scenario or ref, m.reference)] if has_reference(m) else []
            return pair + ([(m.base_scenario, m.base)] if m.base is not None and m.base_scenario else [])

        left_legend = pair_of(first_month) if show_values else []
        right_legend = [p for p in pair_of(last_month) if not any(p[0] == q[0] for q in left_legend)] if show_values else []
        if show_values and not right_legend and len(left_legend) > 1:
            base = left_legend[-1]
            left_legend = left_legend[:-1]
            right_legend = [p for p in pair_of(last_month) if p[0] == base[0]]

        def legend_width(items):
            return max([0] + [measure(line) for s, _ in items for line in lines_of(names[s])])

        axis_labels = [v for v in (f"\u0394{reference_name}" if show_variance else "", f"\u0394{reference_name}%" if show_percent else "") if v]

        # The cumulated variances: a waterfall from 0 that ends at the total variance
        steps = []
        running = 0.0
        for m in months:
            if m.delta is not None:
                steps.append((m, running, running + m.delta))
                running += m.delta
        story_delta = running if waterfall and steps else None
        story_text = fmt_delta(story_delta, True) if story_delta is not None else ""

        # ---- horizontal: the legend or the axis name on the left, 12 month slots, the legend on the right ----
        label_left = max([size * 2, legend_width(left_legend) + 10] + [measure(v) + 10 for v in axis_labels])
        totals = self.totals_beside if show_values and self.totals_beside else None
        swatch_size = size * SWATCH
        total_texts = [item.text if item.pattern else fmt_total(item.value) for item in totals] if totals else []
        word = chart._text("SmallMultiples_Totals")
        totals_width = max(measure(word), swatch_size + 4 + max(measure(v) for v in total_texts)) if totals else 0
        label_right = max(legend_width(right_legend) + 8 if right_legend else size, measure(story_text) + 8 if story_delta is not None else 0) \
            + (totals_width + size if totals else 0)
        slots = len(months)
        unit = max(1, (self.width - label_left - label_right) / (12 + (0.45 if story_delta is not None else 0)))
        slot = unit if slots == 12 else 1.1 * unit
        column_width = slot * (0.35 if ratio else 0.65)
        shift = column_width * 0.125 if show_reference else 0
        month_start = label_left

        def center(i):
            return month_start + (i + 0.5) * slot

        # ---- vertical: the variances on top, the values under them (one scale for both) ----
        axis_space = size + 6
        room = size + 8
        plot_height = self.height - axis_space
        value_values = [v for m in months for v in (m.base, None if m.filled or not show_reference else m.reference) if v is not None]
        value = [min([0] + value_values), max([0] + value_values)]
        deltas = [end for _, _, end in steps] if waterfall else [m.delta for m in months if m.delta is not None]
        variance = [min([0] + deltas), max([0] + deltas)]
        if bottom_min is not None and (show_values or show_variance):
            bottom_range = value if show_values else variance
            bottom_range[0] = min(bottom_range[0], bottom_min)
        bottom_edge = variance[0] + 0.15 * (variance[1] - variance[0])
        room_below_variance = variance[0] < 0 or (waterfall and any(end < start and end <= bottom_edge for _, start, end in steps))
        percents = [m.delta_percent for m in months if m.delta_percent is not None]
        cap = self.percent_caps["main"] if self.percent_caps else panels.outlier_cap(percents)
        percent = [min([0] + panels.capped(percents, cap)), max([0] + panels.capped(percents, cap))]
        if bottom_min is not None and not show_values and not show_variance:
            percent[0] = min(percent[0], bottom_min)

        absolute_range = (value[1] - value[0] if show_values else 0) + (variance[1] - variance[0] if show_variance else 0)
        absolute_rooms = (room + (room if value[0] < 0 else 0) if show_values else 0) + (room * 2 + size if show_variance else 0)
        own_factor = max(0, (plot_height - absolute_rooms) / absolute_range) if absolute_range > 0 else None
        own_percent = max(0, (plot_height - room * 2) / (percent[1] - percent[0])) if show_percent and percent[1] > percent[0] else None
        needed_units = percent[1] - percent[0] if show_percent else absolute_range
        own = own_percent if show_percent else own_factor
        # Small multiples: one scale per unit, or per percent for the percentages
        self.last_scale = {"factor": own, "value_max": value[1], "bottom_min": value[0] if show_values else variance[0] if show_variance else percent[0],
                           "units": needed_units, "fixed_px": self.height - needed_units * (own or 0)}
        if show_percent:
            factor = own_factor or 0
            percent_factor = min(own_percent, scale_factor) if own_percent is not None and scale_factor else (own_percent or 0)
        else:
            factor = min(own_factor, scale_factor) if own_factor is not None and scale_factor else (own_factor or 0)
            percent_factor = own_percent or 0

        def linear(low, bottom, per):
            return lambda v: bottom - (v - low) * per

        vy = dy = py = None
        bottom = plot_height
        if show_values:
            bottom -= room if value[0] < 0 else 0
            vy = linear(value[0], bottom, factor)
            bottom -= (value[1] - value[0]) * factor + room + (size if show_variance else 0)
        if show_variance:
            bottom -= room if room_below_variance else 0
            dy = linear(variance[0], bottom, factor)
        if show_percent:
            bottom -= room if percent[0] < 0 else 0
            py = linear(percent[0], bottom, percent_factor)
        if vy:
            self.y = vy

        def value_label(x, y, content, up, halo=None, key=None):
            self.text(x, y - 4 if up else y + 4, content, "middle", "alphabetic" if up else "hanging", **({"halo": halo} if halo else {}), key=key)

        def delta_column(x, width, delta, hatched, start=0.0):
            self.delta_bar_at(x, width, dy(start), dy(start + delta), delta, hatched)

        def delta_step(x, m, start):
            delta = m.delta or 0
            solid = month_solid_part(m)
            if solid != 0 and abs(solid) < abs(delta) * (1 - 1e-9):
                delta_column(x, column_width, solid, False, start)
                delta_column(x, column_width, delta - solid, True, start + solid)
            else:
                delta_column(x, column_width, delta, True if solid == 0 and delta != 0 else (m.base_scenario == "FC" and m.actual_part is None), start)

        # The numbers of the pins: kept apart from each other before they are drawn
        pin_labels: list[dict] = []

        def pin_label(x, y, content, up, key=None):
            pin_labels.append({"x": x, "y": y - 4 if up else y + 4, "text": content, "baseline": "alphabetic" if up else "hanging", "up": up,
                               "key": key})

        def pin(x, p, square, key=None):
            color = GOOD if (p >= 0) == settings.positive_is_good else BAD
            up = p >= 0
            stem = max(2, column_width * 0.12)
            marker = max(4, min(column_width * 0.3, size * 0.7))
            zero = py(0)
            if cap is not None and abs(p) > cap:
                # Shortened (IBCS), from the outside in: a triangle pointing outwards, the number, then the shortened stem
                inward = 1 if up else -1
                tri = max(5, marker * 1.2)
                others = []
                for v in percents:
                    if (v >= 0) == up and abs(v) <= cap:
                        square_edge = abs(py(v) - zero) + marker / 2
                        others.append((square_edge, square_edge + 4 + size * 0.75))
                sign = 1 if p > 0 else -1
                tip = zero - inward * panels.outlier_tip_distance(abs(py(p) - zero), abs(py(sign * cap) - zero) + tri, others)
                end = tip + inward * tri
                self.c.path([[(self.ox + x, self.oy + tip), (self.ox + x - tri / 2, self.oy + end), (self.ox + x + tri / 2, self.oy + end)]], color, z=2)
                stem_end = end + inward * (size * 1.2 + 4)
                if (stem_end - zero) * inward < 0:
                    self.rect(x - stem / 2, min(zero, stem_end), stem, max(1, abs(zero - stem_end)), fill=color, z=2)
                pin_label(x, stem_end, fmt_percent(p), up, key)
                return
            end = py(p)
            self.rect(x - stem / 2, min(zero, end), stem, max(1, abs(zero - end)), fill=color, z=2)
            style = scenario_style(square, self.plan_fill)
            if style.hatch:
                hatch_color, spacing, line = style.hatch
                self.c.hatch(self.ox + x - marker / 2, self.oy + end - marker / 2, marker, marker, hatch_color, spacing, line, background=BACKGROUND, z=2)
                self.rect(x - marker / 2, end - marker / 2, marker, marker, stroke=DARK, line=1.2, z=2)
            else:
                self.rect(x - marker / 2, end - marker / 2, marker, marker, fill=style.fill, stroke=DARK, line=1.2, z=2)
            pin_label(x, end - marker / 2 if up else end + marker / 2, fmt_percent(p), up, key)

        # ---- the months ----
        labels = chart.month_labels(self.month_width, self.main_size)
        step_of = {id(m): k for k, (m, _, _) in enumerate(steps)}
        for i, m in enumerate(months):
            selected = m.index + 1 in self.highlighted
            base_x = center(i) + shift - column_width / 2
            if vy:
                if has_reference(m):
                    self.bar(center(i) - shift - column_width / 2, column_width, 0, m.reference, m.reference_scenario or ref, selected)
                if m.base is not None and m.base_scenario:
                    if m.actual_part is not None and m.actual_part < m.base:
                        # The running month: the actuals so far, the forecast above them, their numbers inside when they fit
                        self.bar(base_x, column_width, 0, m.actual_part, "AC", selected)
                        self.bar(base_x, column_width, m.actual_part, m.base, "FC", selected)
                        self.column_number(center(i) + shift, vy(m.actual_part / 2), column_width, abs(vy(0) - vy(m.actual_part)),
                                           fmt_detail(m.actual_part), True, f"ac:{m.index + 1}")
                        if m.forecast_part is not None:
                            self.column_number(center(i) + shift, vy((m.actual_part + m.base) / 2), column_width, abs(vy(m.actual_part) - vy(m.base)),
                                               fmt_detail(m.forecast_part), False, f"fc:{m.index + 1}")
                    else:
                        self.bar(base_x, column_width, 0, m.base, "AC" if m.actual_part is not None else m.base_scenario, selected)
                    value_label(center(i) + shift, vy(m.base), fmt_detail(m.base), m.base >= 0, key=f"value:{m.index + 1}")
            if dy and m.delta is not None and waterfall and id(m) in step_of:
                k = step_of[id(m)]
                _, start, end = steps[k]
                delta_step(base_x, m, start)
                if k > 0:
                    previous_right = center(steps[k - 1][0].index) + shift + column_width / 2
                    self.line(previous_right, dy(start), base_x, dy(start), LINE, 1, z=1)
                # In the waterfall the number often lies on the axis or a connector line: a stronger halo
                value_label(center(i) + shift, dy(end), fmt_delta(m.delta), m.delta >= 0, WATERFALL_HALO, key=f"delta:{m.index + 1}")
            elif dy and m.delta is not None:
                delta_step(base_x, m, 0)
                value_label(center(i) + shift, dy(m.delta), fmt_delta(m.delta), m.delta >= 0, key=f"delta:{m.index + 1}")
            if py and m.delta_percent is not None and m.base_scenario:
                pin(center(i) + shift, m.delta_percent, m.base_scenario, f"delta%:{m.index + 1}")
            self.text(center(i) + shift, plot_height + size + 2, labels[m.index], halo=0)
        months_end = month_start + slots * slot

        if vy:
            zero = vy(0)
            self.line(month_start, zero, months_end, zero, ZERO_LINE, 1.5, z=1)

            # The legend at the height of each column (its middle), kept apart from each other
            def place(items, x0, anchor):
                tags = sorted(((names[s], vy(v / 2)) for s, v in items), key=lambda tag: -tag[1])
                ys = []
                for k, (label, y) in enumerate(tags):
                    # A name with a new line ("\n") takes more lines
                    distance = (len(lines_of(label)) + len(lines_of(tags[k - 1][0]))) / 2 * size * 1.15 if k > 0 else 0
                    ys.append(min(y, ys[k - 1] - distance) if k > 0 else y)
                for (label, _), y in zip(tags, ys, strict=True):
                    lines = lines_of(label)
                    with self.c.one_text():
                        for k, line in enumerate(lines):
                            self.text(x0, y - (len(lines) - 1) / 2 * size * 1.15 + k * size * 1.15, line, anchor, "middle")

            if first_month is not None:
                place(left_legend, center(first_month.index) - shift - column_width / 2 - 4, "end")
            if last_month is not None:
                place(right_legend, center(last_month.index) + shift + column_width / 2 + 4, "start")

            last_value = next((m for m in reversed(months) if m.base is not None), None)
            self.geometry = {"zero_y": zero, "indicator_left": month_start - 0.2 * unit,
                             "last_top": (center(last_value.index) + shift + column_width / 2, vy(last_value.base), last_value.base)
                             if last_value is not None and last_value.base > 0 else None}

        # ---- small multiples: the totals right of the chart, the lowest square on the 0-line ----
        if totals and vy:
            left = self.width - totals_width - 2
            gap = size * 0.45
            y = vy(0)
            for k, item in enumerate(reversed(totals)):
                top = y - swatch_size
                swatch(self.c, self.ox + left, self.oy + top, swatch_size, item, positive_is_good=settings.positive_is_good)
                self.text(left + totals_width, y, total_texts[len(total_texts) - 1 - k], "end", halo=0)
                y = top - gap
            self.text(left, y, word, "start", halo=0)

        # ---- small multiples, the total with its own scale: the scaling indicator (IBCS) ----
        if vy and scaling_indicator is not None and scaling_indicator > 0:
            indicator_y = vy(scaling_indicator)
            self.geometry["indicator_y"] = indicator_y
            left, right = month_start - 0.2 * unit, months_end + 0.2 * unit
            self.rect(left, min(indicator_y, vy(0)), right - left, abs(vy(0) - indicator_y), fill=SELECTED, alpha=0.2, z=0.5)
            self.line(left, indicator_y, right, indicator_y, SELECTED, 1.5, z=1)
            self.text(right, indicator_y + 3, fmt_total(scaling_indicator), "end", "hanging", color=SELECTED, weight="bold")

        # ---- the variances: their axis in the notation of the comparison, the storytelling variance of the waterfall ----
        if dy:
            panels.scenario_axis(self, month_start, months_end, dy(0), ref)
            self.text(month_start - 6, dy(0), f"\u0394{reference_name}", "end", "middle")
            if story_delta is not None:
                # A narrow bar from the zero line to the end of the waterfall, thin lines from the zero line and the last month
                story_x = months_end + 0.3 * unit
                story_width = 0.15 * unit
                last_right = center(steps[-1][0].index) + shift + column_width / 2
                self.line(months_end, dy(0), story_x + story_width, dy(0), LINE, 1, z=1)
                self.line(last_right, dy(story_delta), story_x + story_width, dy(story_delta), LINE, 1, z=1)
                color = GOOD if (story_delta >= 0) == settings.positive_is_good else BAD
                self.rect(story_x, min(dy(0), dy(story_delta)), max(1, story_width), max(1, abs(dy(0) - dy(story_delta))), fill=color, z=3)
                self.text(story_x + story_width + 4, dy(story_delta / 2), story_text, "start", "middle", key="story:main")
        if py:
            panels.scenario_axis(self, month_start, months_end, py(0), ref)
            self.text(month_start - 6, py(0), f"\u0394{reference_name}%", "end", "middle")

        def box_of(label):
            box = self.c.text_box(label["x"], label["y"], label["text"], size, "middle", label["baseline"])
            return box.x0, box.top, box.x1, box.bottom

        panels.separate_labels(pin_labels, box_of, 0, plot_height)
        for label in pin_labels:
            self.text(label["x"], label["y"], label["text"], "middle", label["baseline"], key=label["key"])

        # ---- the values of the comparison columns behind, where they stick out and touch no other text ----
        if settings.display_reference_numbers and vy and show_reference:
            for i, m in enumerate(months):
                r = m.reference
                if r is None or m.filled:
                    continue
                base = m.base or 0
                up = r > 0
                if (r <= max(0, base)) if up else (r >= min(0, base)):
                    continue
                x = center(i) - shift
                yy = vy(r) - 4 if up else vy(r) + 4
                baseline = "alphabetic" if up else "hanging"
                box = self.c.text_box(self.ox + x, self.oy + yy, fmt_detail(r), size, "middle", baseline)
                if self.c.is_free(box, self.ox, self.oy, self.ox + self.width, self.oy + self.height):
                    self.text(x, yy, fmt_detail(r), "middle", baseline, key=f"reference:{m.index + 1}")

        # ---- the numbered markers, on top of everything ----
        self.draw_markers(lambda index, fx: center(index) - slot / 2 + fx * slot)
