"""
The column chart itself, drawn as the Power BI visual draws it (chartView.ts): the totals on the left (the reference
and the context, overlapping or side by side), the months with their columns and the waterfall, the total on the right
(AC + FC), the storytelling variances, the names next to the columns or under the axis (IBCS 05X) and the line after
the last-closed month, the guide lines, the triangles of the context and the variance charts above the main chart
(_draw_panels) and the AC ytd and FC ytg columns.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import _draw_panels as panels
from ._canvas import Canvas
from ._model import TIME_ORDER, ChartModel, MonthPoint, TotalPart

# The colors of the visual (IBCS notation: AC solid dark, PY solid grey, PL outlined, FC hatched)
TEXT = "#000000"
TEXT_ON_DARK = "#FFFFFF"
BACKGROUND = "#FFFFFF"
DARK = "#404040"
GREY = "#B0B0B0"
PREVIOUS_VERSION = "#A6A6A6"
PREVIOUS_ACTUAL = "#808080"
LINE = "#C0C0C0"
ZERO_LINE = "#000000"
GOOD = "#90EE90"
BAD = "#FF0000"
SELECTED = "#0064FF"
MUTED = "#D0D0D0"
HALO = 0.6
WATERFALL_HALO = 0.75
HATCH_SPACING = 5
# The line of a hatch pattern lies on the edge of its tile in the visual: only its half inside is drawn
HATCH_LINE = HATCH_SPACING / 4


@dataclass
class Style:
    fill: str | None
    stroke: str
    hatch: tuple[str, float, float] | None = None   # color, spacing, line width
    inner_text: str = TEXT


def selected_style(scenario: str, plan_fill: str = BACKGROUND) -> Style:
    """A highlighted month in the selection color: filled scenarios blue, FC hatched blue, PL outlined blue"""
    style = scenario_style(scenario, plan_fill)
    if scenario in ("AC", "AC2", "PP"):
        return Style(SELECTED, SELECTED, inner_text=TEXT_ON_DARK)
    if scenario in ("FC", "FC2"):
        return Style(BACKGROUND, SELECTED, (SELECTED, HATCH_SPACING, HATCH_LINE))
    return Style(style.fill, SELECTED)


def scenario_style(scenario: str, plan_fill: str = BACKGROUND) -> Style:
    """The IBCS notation of a scenario"""
    if scenario == "AC":
        return Style(DARK, DARK, inner_text=TEXT_ON_DARK)
    if scenario == "AC2":
        return Style(PREVIOUS_ACTUAL, PREVIOUS_ACTUAL, inner_text=TEXT_ON_DARK)
    if scenario == "FC":
        return Style(BACKGROUND, DARK, (DARK, HATCH_SPACING, HATCH_LINE))
    if scenario == "FC2":
        return Style(BACKGROUND, PREVIOUS_VERSION, (PREVIOUS_VERSION, 9, 1.25))
    if scenario == "PL":
        return Style(plan_fill, DARK)
    if scenario == "PL2":
        return Style(BACKGROUND, PREVIOUS_VERSION)
    return Style(GREY, GREY)   # PP


@dataclass
class Layout:
    unit: float
    left_total: float
    left_offset: float
    month_start: float
    right_total: float
    delta: float
    delta_context: float
    delta_slots: list[float]
    total_bar_width: float
    slot: float
    column_width: float
    column_shift: float
    delta_bar_width: float


def layout(width: float, has_two_left: bool, delta_count: int, size: float, right: dict, left: dict, month_count: int = 12,
           name_chars: int = 3, separate: bool = False, axis_mode: bool = False, axis_tags: bool = False, left_names_px: float = 0) -> Layout:
    """
    The horizontal layout in units (one unit is the width of a month); the names next to the columns and the numbers of
    the storytelling variances get their measured width in pixels. Separate left totals stand side by side (IBCS 05X);
    with the names under the axis (axis_tags) the names at the first month pair and after the last month get room.
    """
    slot_factor = 1 if month_count == 12 else 1.1
    period_units = month_count * slot_factor
    scenario_label_px = size * (0.6 * name_chars + 0.6)
    delta_bar = 0.3
    left_label = {"px": left["names_px"] + 4 if left["names_px"] > 0 else 0, "u": 0}
    left_slot = 2.3 if separate and has_two_left else 1.3
    # Right of the left totals: the front column's names (beside) and the names at the first month pair (axis), 4 px on both sides
    ref_names_px = (left["front_names_px"] + 8 if left["front_names_px"] > 0 else 0) + (left["tags_px"] + 8 if axis_tags and left["tags_px"] > 0 else 0)
    ref_label = {"px": ref_names_px, "u": 0.1} if ref_names_px > 0 else {"px": max(6, size * 0.5), "u": 0.15}
    # After the months: the name of the last scenario with the names under the axis ("FC") and the names of the ytd columns
    # ("AC ytd", "FC ytg"), 4 px from the last month column and before the total
    ytd_px = right.get("ytd_names_px", 0) + 8 if right.get("ytd_names_px", 0) else 0
    gap_right = {"px": max(scenario_label_px, ytd_px), "u": 0.3} if axis_tags else {"px": ytd_px, "u": 0.4}
    right_slot = 1.3
    part_label = {"px": 4 + right["part_names_px"] + right["gap_px"], "u": 0}
    delta_slot_px = [4 + (right["delta_labels_px"][k] if k < len(right["delta_labels_px"]) else size * 3.6) + right["gap_px"]
                     for k in range(delta_count)]

    def unit_for(extra_px: float) -> float:
        fixed_px = left_label["px"] + ref_label["px"] + gap_right["px"] + part_label["px"] + sum(delta_slot_px) + extra_px
        units = left_label["u"] + left_slot + ref_label["u"] + 12 + gap_right["u"] + right_slot + part_label["u"] + delta_count * delta_bar
        return max(1, (width - fixed_px) / units)

    unit = unit_for(0)
    # The texts under the left-most total column must stay inside the visual
    first_center_u = left_slot / 2 - (0.575 if separate and has_two_left else 0.125 if has_two_left else 0)
    for _ in range(3):
        if left_label["px"] + first_center_u * unit >= left["under_half_px"] + 2:
            break
        left_label["px"] = left["under_half_px"] + 2 - first_center_u * unit
        unit = unit_for(0)
    # Separate left totals with the names under the axis: the names under them must not touch (three spaces between)
    left_extra = 0.0
    if separate and has_two_left and left_names_px > 0:
        needed = left_names_px + right["gap_px"]
        for _ in range(4):
            if 1.15 * unit + left_extra >= needed:
                break
            left_extra = needed - 1.15 * unit
            unit = unit_for(left_extra)
    left_total = left_label["px"] + (left_label["u"] + left_slot / 2) * unit + left_extra / 2
    month_start = left_total + (left_slot / 2 + ref_label["u"]) * unit + ref_label["px"] + left_extra / 2
    right_total = month_start + (period_units + gap_right["u"] + right_slot / 2) * unit + gap_right["px"]
    delta = right_total + (right_slot / 2) * unit + part_label["px"]
    column_part = 0.65
    total_bar_width = column_part * 1.21 * unit
    slots = []
    x = delta
    for k in range(delta_count):
        slots.append(x)
        x += delta_bar * unit + delta_slot_px[k]
    left_offset = total_bar_width / 2 + 0.2 * unit + left_extra / 2 if separate else 0.125 * unit
    return Layout(unit, left_total, left_offset, month_start, right_total, delta, slots[-1], slots, total_bar_width,
                  slot_factor * unit, column_part * slot_factor * unit, 0.125 * column_part * slot_factor * unit, 0.15 * unit)


def month_solid_part(m: MonthPoint) -> float:
    """The part of the variance of a month that comes from the actuals alone (solid; the rest is hatched)"""
    delta = m.delta or 0
    if m.actual_part is None:
        return 0 if m.base_scenario == "FC" else delta
    if m.base is not None and m.actual_part >= m.base:
        return delta
    return max(0, min(delta, m.actual_part - (m.reference or 0))) if delta > 0 else 0


class ColumnDrawing:
    """One extended chart in the area (x, y, width, height) of the canvas"""

    def __init__(self, chart, canvas: Canvas, x: float, y: float, width: float, height: float, size: float, model: ChartModel | None = None,
                 month_width: float | None = None, main_size: float | None = None, percent_caps: dict | None = None, ann=None):
        self.chart = chart
        # The annotations of this chart (ellipses, percentages and colors of the storytelling variances, markers)
        self.ann = ann if ann is not None else chart.annotations.of(None)
        # The month names follow the width of the whole visual (or of the small multiple) and the text size of the visual
        self.month_width = month_width if month_width is not None else canvas.width - 16
        self.main_size = main_size or size
        # What the last drawing needed and where it put its axis (small multiples: one scale, the scaling indicator)
        self.last_scale: dict | None = None
        self.geometry: dict | None = None
        self.value_labels = True
        # The top of the texts and columns drawn (canvas pixels): the line after the last-closed month ends above it
        self.content_top = float("inf")
        self.name_rows = 0
        self.c = canvas
        self.ox, self.oy = x, y
        self.width, self.height = width, height
        self.size = size
        self.model = model or chart.model
        self.formatter = chart._formatter
        # PL1 vs PL2: the newest plan always light grey, so both plans can be told apart
        light = self.model.comparison.key == "PL_PL2" or chart.settings.display_light_plan_fill
        self.plan_fill = "#F8F8F8" if light else BACKGROUND
        self.highlighted = set(chart.settings.highlight_months)
        # Small multiples: one limit for the outliers of the percentages over all charts ({"main": .., "context": ..})
        self.percent_caps = percent_caps

    # ---- drawing in the coordinates of the chart ----

    def rect(self, x, y, w, h, **kw):
        return self.c.rect(self.ox + x, self.oy + y, w, h, **kw)

    def line(self, x1, y1, x2, y2, color, width=1.5, z=1):
        self.c.line(self.ox + x1, self.oy + y1, self.ox + x2, self.oy + y2, color, width, z=z)

    def text(self, x, y, value, anchor="middle", baseline="alphabetic", halo=HALO, size=None, color=TEXT, weight="normal", z=5, halo_width=5,
             alpha=1, key=None):
        """A text of the chart; with the name of an annotation (e.g. "value:3") a blue ellipse around it when it is chosen"""
        box = self.c.text_box(self.ox + x, self.oy + y, value, size or self.size, anchor, baseline, weight) if value else None
        if box:
            self.content_top = min(self.content_top, box.top)
            if self.ann.ellipse(key):
                self.c.ellipse_around(box, SELECTED)
        # Every text of the chart is an obstacle for the extra numbers, also a see-through one (as in the browser)
        return self.c.text(self.ox + x, self.oy + y, value, size or self.size, color, anchor, baseline, weight=weight, halo=halo, z=z,
                           halo_width=halo_width, alpha=alpha, solid=True)

    def draw_markers(self, month_x) -> None:
        """The numbered markers on top of everything: in the chart (x, y of its area) or in a month (month_x(index, fx))"""
        for mk in self.ann.month_markers():
            if mk.where == "chart":
                x = mk.fx * self.width
            elif mk.where <= len(self.model.months):
                x = month_x(mk.where - 1, mk.fx)
            else:
                continue
            self.c.marker(self.ox + x, self.oy + mk.fy * self.height, mk.n, self.size, SELECTED, self.ann.open)

    def reach(self, y):
        """Something drawn up to y (pixels of the chart): the vertical lines end above it"""
        self.content_top = min(self.content_top, self.oy + y)

    def name_text(self, x, y, value, anchor):
        """A scenario name next to a column; more words on more lines, centered around y"""
        words = value.split()
        line_height = self.size * 1.15
        with self.c.one_text():
            for i, word in enumerate(words):
                self.text(x, y - (len(words) - 1) / 2 * line_height + i * line_height, word, anchor, "middle")

    def styled_rect(self, x, w, y1, y2, style: Style, z=2):
        top, height = min(y1, y2), max(1, abs(y1 - y2))
        w = max(1, w)
        self.content_top = min(self.content_top, self.oy + top)
        if style.hatch:
            color, spacing, line = style.hatch
            self.c.hatch(self.ox + x, self.oy + top, w, height, color, spacing, line, background=style.fill, z=z)
            self.rect(x, top, w, height, stroke=style.stroke, line=1.5, z=z)
        else:
            self.rect(x, top, w, height, fill=style.fill, stroke=style.stroke, line=1.5, z=z)

    def bar(self, x, w, start, end, scenario, selected=False):
        style = selected_style(scenario, self.plan_fill) if selected else scenario_style(scenario, self.plan_fill)
        self.styled_rect(x, w, self.y(start), self.y(end), style)

    def delta_bar_at(self, x, w, y1, y2, delta, hatched, attention="normal"):
        good = (delta >= 0) == self.chart.settings.positive_is_good
        # A storytelling variance can get attention (blue) or none (light grey)
        color = SELECTED if attention == "attention" else MUTED if attention == "muted" else GOOD if good else BAD
        style = Style(BACKGROUND, color, (color, HATCH_SPACING, HATCH_LINE)) if hatched else Style(color, color)
        self.styled_rect(x, w, y1, y2, style, z=3)

    def delta_bar(self, x, w, start, end, hatched, attention="normal"):
        self.delta_bar_at(x, w, self.y(start), self.y(end), end - start, hatched, attention)

    def h_line(self, x1, x2, value):
        self.line(x1, self.y(value), x2, self.y(value), LINE, 1.5, z=1)

    def column_number(self, x0, y0, width, height, value, dark, key=None):
        """
        A number inside a part of a column, one size smaller or none when it does not fit; by the number style: white on a dark
        part and black on a light box on the others ("white"), black on a light box everywhere ("box"), black with a thin
        white edge everywhere ("halo")
        """
        style = self.chart.settings.display_number_style
        white = dark and style == "white"
        for size in (self.size, self.size * 0.9):
            digits = size * 0.72
            if digits + 2 * 2 + 2 > height:
                continue
            text_width = self.c.measure(value, size)
            if text_width > width:
                continue
            if not white and style != "halo":
                self.rect(x0 - text_width / 2 - 2, y0 - digits / 2 - 2, text_width + 4, digits + 4, fill=BACKGROUND, alpha=0.7, z=4)
            self.text(x0, y0 + digits / 2, value, "middle", halo=1 if style == "halo" else 0, halo_width=3, size=size,
                      color=TEXT_ON_DARK if white else TEXT, key=key)
            return

    # ---- the chart ----

    def draw(self, scale_factor: float | None = None, scaling_indicator: float | None = None, bottom_min: float | None = None) -> None:
        """
        The chart; small multiples give a common scale (pixels per unit; never more than fits), the lowest value of a row of the
        raster (one 0-line per row) and for a total with its own scale the value of its scaling indicator
        """
        model = self.model
        chart = self.chart
        size = self.size
        self.content_top = float("inf")
        t = model.totals
        ref = model.comparison.reference
        context = t.context
        names = model.names
        if self.width < 60 or self.height < 60:
            return

        settings = chart.settings
        axis_mode = settings.display_scenario_labels == "axis"
        separate = settings.display_left_totals == "separate"

        def name(s):
            return names[s]

        show_totals = model.comparison_available
        left_columns = [{"scenario": ref, "total": t.reference, "parts": t.reference_parts or [TotalPart(ref, t.reference)]}]
        if context:
            left_columns.append({"scenario": context.scenario, "total": context.total, "parts": [TotalPart(context.scenario, context.total)]})
        left_columns.sort(key=lambda c: TIME_ORDER.index(c["scenario"]))
        back = left_columns[0] if len(left_columns) == 2 else None
        front = left_columns[-1]

        # Separate totals: PY (previous year) is shown as the actuals (AC) of the previous year; PM stays PM
        def as_previous_year_actual(s):
            return separate and s == "PP" and model.previous_period == "year"

        def left_name(s):
            return name("AC") if as_previous_year_actual(s) else name(s)

        def left_period(s):
            return chart.previous_period_label(model) if as_previous_year_actual(s) else chart.period_label(model)

        # A version comparison (AC1&FC1 vs AC2&FC2): its columns stand for the whole term, also when a part is missing
        version_columns = model.comparison.reference_fillers is not None

        def join_names(scenarios, name_of):
            return "+".join(dict.fromkeys(name_of(s) for s in scenarios))

        # Under the axis: the own name of the term, else its parts joined with "+" (a version comparison always both)
        def column_name(c):
            if c["scenario"] == ref and model.estimate_names["reference"]:
                return model.estimate_names["reference"]
            if version_columns and c["scenario"] == ref:
                return join_names([model.comparison.reference, *model.comparison.reference_fillers], left_name)
            return join_names([p.scenario for p in c["parts"]], left_name) if c["parts"] else left_name(c["scenario"])

        base_column_name = model.estimate_names["base"] or join_names(
            [model.comparison.main, *model.comparison.fillers] if version_columns else [p.scenario for p in t.base_parts], name)

        def part_name(part: TotalPart) -> str:
            if part.range:
                months = part.months or list(range(part.range["first"], part.range["last"] + 1))
                return f"{left_name(part.scenario)} {chart.range_label(months)}"
            return left_name(part.scenario)

        # The texts under the axis, a row per line: a name with a new line ("\n") takes more rows
        def lines_of(value: str) -> list[str]:
            return [line.strip() for line in value.split("\n") if line.strip()]

        left_under = ([column_name(back), column_name(front)] if separate and back else ["/".join(column_name(c) for c in left_columns)]) \
            if show_totals else []
        month_tags = [name(m.base_scenario) for i, m in enumerate(model.months)
                      if m.base_scenario and m.base_scenario != (model.months[i - 1].base_scenario if i > 0 else None)] \
            if settings.display_axis_names == "all" else []
        name_rows = max([1] + [len(lines_of(v)) for v in left_under + month_tags + ([base_column_name] if show_totals else [])]) if axis_mode else 0
        self.name_rows = name_rows

        axis_space = (1 + name_rows) * (size + 3) + 5
        plot_height = self.height - axis_space
        label_space = size + 6
        values = [0, t.base, t.reference] + ([context.total] if context else [])
        for m in model.months:
            values += [m.values[s] for s in model.available if m.values[s] is not None]
            if m.waterfall_end is not None:
                values.append(m.waterfall_end)
        if bottom_min is not None:
            values.append(bottom_min)
        # The scaling band: the Scaling column of the data, else the setting (in the unit shown); not with a scaling indicator
        data_band = chart._data.scaling
        band = data_band if data_band is not None and data_band > 0 else \
            (settings.display_scaling_band * model.multiplier.denominator if settings.display_scaling_band and settings.display_scaling_band > 0 else None)
        if band is not None and not (scaling_indicator is not None and scaling_indicator > 0):
            values.append(band)
        else:
            band = None
        y_min, y_max = min(values), max(values)
        rooms_top, rooms_bottom = label_space, (label_space if y_min < 0 else 0)
        # The variance charts above the main chart
        bands = panels.plan_bands(settings, model, plot_height, size, (rooms_top, rooms_bottom), y_min, y_max, self.percent_caps)
        context_absolute_shown = "context_absolute" in bands.panels
        panel_labels = [f"Δ{name(ref)}%" if "main_percent" in bands.panels else "",
                        f"Δ{name(context.scenario)}%" if context and "context_percent" in bands.panels else "",
                        f"Δ{name(context.scenario)}" if context and context_absolute_shown else ""]

        def scaled(v):
            return v / model.multiplier.denominator

        f = self.formatter

        def fmt_detail(v):
            return f.value(None if v is None else scaled(v), model.decimals.details)

        def fmt_total(v):
            return f.value(scaled(v), model.decimals.totals)

        def fmt_detail_delta(v):
            return f.delta(None if v is None else scaled(v), model.decimals.details)

        def fmt_total_delta(v):
            return f.delta(scaled(v), model.decimals.totals)

        def measure(value):
            return self.c.measure(value, size)

        def widest_line_px(value: str) -> float:
            return max([0] + [measure(line) for line in lines_of(value)])

        gap_px = measure("\u00a0\u00a0\u00a0")

        def longest_word_px(value: str) -> float:
            return max([0] + [measure(w) for w in value.split()])

        # Names with more words are wrapped over more lines, so the longest word counts (for the name after the last month)
        name_chars = max([3] + [max([0] + [len(w) for w in name(s).split()]) for s in model.available]
                         + [max([0] + [len(w) for w in v.split()]) for v in panel_labels])
        axis_tags = axis_mode and settings.display_detail_labels
        def fmt_percent_sign(v):
            return "" if v is None else f.percent(v, model.decimals.percent)

        # The storytelling variances, with their percentage when chosen: "+26 (+17%)"
        def story_text(delta, percent, story):
            plain = fmt_total_delta(delta)
            shown = fmt_percent_sign(percent)
            return f"{plain} ({shown})" if self.ann.percent(story) and shown else plain

        parts_percent = (t.parts.delta / abs(t.parts.reference.value) * 100 if t.parts.reference.value != 0 else None) if t.parts else None
        # (as the visual: the first part measured without its percentage)
        delta_texts = [story_text(t.delta, t.delta_percent, "main")]
        if t.parts:
            delta_texts.append(fmt_total_delta(t.parts.delta))
        if context:
            delta_texts.append(story_text(context.delta, context.delta_percent, "context"))
        # The AC ytd and FC ytg columns: only next to the total columns, which share their scale
        ytd = [m.ytd for m in model.months] if settings.ytd and show_totals and any(m.ytd for m in model.months) else None
        ytd_names = {"AC": (settings.ytd_ac_name or "").strip() or f"{name('AC')} ytd".replace("\n", ""),
                     "FC": (settings.ytd_fc_name or "").strip() or f"{name('FC')} ytg".replace("\n", "")}
        ytd_size = size * settings.ytd_size / 100
        ytd_alpha = 0.35 if settings.ytd_color == "grey" else 1
        ytd_scenarios = [s for s in ("AC", "FC") if ytd and any(c is not None and (c.ac if s == "AC" else c.fc) != 0 for c in ytd)]
        right_spacing = {"part_names_px": max([0] + [longest_word_px(name(p.scenario)) for p in t.base_parts]),
                         "delta_labels_px": [measure(v) for v in delta_texts], "gap_px": gap_px,
                         "ytd_names_px": max([0] + [self.c.measure(ytd_names[s], ytd_size) for s in ytd_scenarios])}

        # Separate left totals with the names under the axis: each column has its name under it (PY as AC of the previous year)
        def axis_name(s):
            return name("AC") if s == "PP" and model.previous_period == "year" else name(s)

        reference_part_names = list(dict.fromkeys(axis_name(p.scenario) for p in t.reference_parts))
        left_names_px = max(
            widest_line_px(model.estimate_names["reference"] or ("+".join(reference_part_names) if len(reference_part_names) > 1 else axis_name(ref))),
            widest_line_px(axis_name(context.scenario))) if axis_mode and separate and context else 0

        def column_names_px(c):
            return max([0] + [longest_word_px(part_name(p)) for p in c["parts"] if not axis_mode or part_name(p) != column_name(c)]) \
                if c and show_totals else 0

        first_pair = next((m for m in model.months if m.base is not None or m.reference is not None), None)
        tag_names = [v for v in ([name(first_pair.base_scenario) if first_pair.base is not None and first_pair.base_scenario else "",
                                  name(first_pair.reference_scenario or ref) if first_pair.reference is not None and not first_pair.filled else "",
                                  name(context.scenario) if context else ""]
                                 if axis_tags and first_pair else []) if v]
        tags_px = max(longest_word_px(v) for v in tag_names) + (len(tag_names) - 1) * max(2, size * 0.3) if tag_names else 0
        # The texts under the axis are centered under the left-most column; they must not stick out on the left
        if not show_totals:
            first_under = []
        elif separate and back:
            first_under = [left_period(back["scenario"]), column_name(back) if axis_mode else ""]
        else:
            first_under = [left_period(front["scenario"]), "/".join(column_name(c) for c in left_columns) if axis_mode else ""]
        left_spacing = {"names_px": column_names_px(back or front), "front_names_px": column_names_px(front) if back else 0,
                        "tags_px": tags_px, "under_half_px": max([0] + [widest_line_px(v) for v in first_under if v]) / 2}
        delta_count = 1 + (1 if t.parts else 0) + (1 if context else 0)
        lay = layout(self.width, context is not None, delta_count, size, right_spacing, left_spacing, len(model.months),
                     name_chars=name_chars, separate=separate, axis_mode=axis_mode, axis_tags=axis_tags, left_names_px=left_names_px)
        self.lay = lay
        show_value_labels = lay.unit >= size * 1.9
        self.value_labels = show_value_labels
        show_axis_labels = lay.unit >= size * 0.9
        cw = lay.column_width

        def month_center(i):
            return lay.month_start + (i + 0.5) * lay.slot

        months_end = lay.month_start + len(model.months) * lay.slot
        domain_max = y_min + 1 if y_max == y_min else y_max
        plot_bottom = plot_height - rooms_bottom
        own_factor = max(0, (plot_bottom - (bands.main_top + rooms_top)) / (domain_max - y_min))
        factor = min(own_factor, scale_factor) if scale_factor is not None else own_factor
        self.factor, self.own_factor, self.y_min, self.domain_max = factor, own_factor, y_min, domain_max
        # The height the chart needs at a scale f: fixed_px + units * f (the main chart and the context waterfall share one
        # scale; the percentage charts take their share of the height on top)
        units = ((domain_max - y_min) + bands.context_range) / max(0.1, 1 - bands.percent_share)
        self.last_scale = {"factor": own_factor, "value_max": domain_max, "bottom_min": y_min, "units": units,
                           "fixed_px": self.height - units * own_factor}
        self.y = lambda v: plot_bottom - (v - y_min) * factor

        def end_label(x, start, end, value, key=None):
            if end >= start:
                self.text(x, self.y(max(start, end)) - 4, value, key=key)
            else:
                self.text(x, self.y(min(start, end)) + 4, value, "middle", "hanging", key=key)

        offset = lay.left_offset if len(left_columns) == 2 else 0
        back_x = lay.left_total - offset - lay.total_bar_width / 2
        front_x = lay.left_total + offset - lay.total_bar_width / 2

        def left_x(s):
            return back_x if back and back["scenario"] == s else front_x

        ref_x = left_x(ref)

        def left_column(c, x, side):
            stack_bottom = 0
            for k, part in enumerate(c["parts"]):
                top = stack_bottom + part.value
                self.bar(x, lay.total_bar_width, stack_bottom, top, part.scenario)
                if k > 0 and part.scenario == c["parts"][k - 1].scenario and part.scenario != "PL":
                    self.line(x, self.y(stack_bottom), x + lay.total_bar_width, self.y(stack_bottom), BACKGROUND, 1, z=2.5)
                mid = self.y(stack_bottom + part.value / 2)
                # The name of the part, unless the same name is under the column (e.g. PY under the axis)
                if not axis_mode or part_name(part) != column_name(c):
                    self.name_text(x - 4 if side == "end" else x + lay.total_bar_width + 4, mid, part_name(part), side)
                if len(c["parts"]) > 1:
                    part_key = f"part:{part.scenario}" + (f":{part.range['first'] + 1}" if part.range else "")
                    self.column_number(x + lay.total_bar_width / 2, mid, lay.total_bar_width, abs(self.y(stack_bottom) - self.y(top)),
                                       fmt_total(part.value), part.scenario == "AC", part_key)
                stack_bottom = top

        if show_totals:
            if back:
                left_column(back, back_x, "end")
                left_column(front, front_x, "start")
            else:
                left_column(front, front_x, "end")
            end_label(front_x + lay.total_bar_width / 2, 0, front["total"], fmt_total(front["total"]), f"left:{front['scenario']}")
            if back and separate:
                end_label(back_x + lay.total_bar_width / 2, 0, back["total"], fmt_total(back["total"]), f"left:{back['scenario']}")
            elif back:
                front_label_top = self.y(max(0, front["total"])) - 4 - size
                if self.y(back["total"]) < front_label_top - 2:
                    self.text(back_x + lay.total_bar_width / 2, self.y(back["total"]) - 4, fmt_total(back["total"]), key=f"left:{back['scenario']}")
                else:
                    self.text(front_x - 3, self.y(back["total"]) - 4, fmt_total(back["total"]), "end", key=f"left:{back['scenario']}")

        # ---- the months ----
        first_step = next((m for m in model.months if m.waterfall_start is not None), None)
        previous_end = (front_x + lay.total_bar_width, first_step.waterfall_start if first_step else t.reference)
        two_waterfalls = any(m.ghost_start is not None for m in model.months)

        def month_step(x, m, start, end):
            # Solid as far as the actuals alone go, the forecast part hatched
            solid = month_solid_part(m)
            delta = end - start
            if solid != 0 and abs(solid) < abs(delta) * (1 - 1e-9):
                self.delta_bar(x, cw, start, start + solid, False)
                self.delta_bar(x, cw, start + solid, end, True)
            else:
                hatched = True if solid == 0 and delta != 0 else (m.base_scenario == "FC" and m.actual_part is None)
                self.delta_bar(x, cw, start, end, hatched)

        def waterfall_number(m, center):
            if not show_value_labels or m.delta is None or m.waterfall_start is None or m.waterfall_end is None:
                return
            label = fmt_detail_delta(m.delta)
            key = f"delta:{m.index + 1}"
            if m.waterfall_end >= m.waterfall_start:
                self.text(center + lay.column_shift, self.y(m.waterfall_end) - 4, label, halo=WATERFALL_HALO, key=key)
            else:
                self.text(center + lay.column_shift, self.y(m.waterfall_end) + 4, label, "middle", "hanging", halo=WATERFALL_HALO, key=key)

        for i, m in enumerate(model.months):
            center = month_center(i)
            month_ref_x = center - lay.column_shift - cw / 2
            base_x = center + lay.column_shift - cw / 2
            # A highlighted month: both columns (the comparison too) in the selection color
            selected = m.index + 1 in self.highlighted
            if m.reference is not None and not m.filled:
                self.bar(month_ref_x, cw, 0, m.reference, m.reference_scenario or ref, selected)
            # The ytd column: in front of the comparison column, behind the month's own column and the waterfall; AC ytd at
            # the bottom (very light), FC ytg on top of it (hatched, light): both see-through
            column = ytd[i] if ytd else None
            if column:
                if column.ac != 0:
                    top = min(self.y(0), self.y(column.ac))
                    self.rect(base_x, top, max(1, cw), max(1, abs(self.y(0) - self.y(column.ac))), fill=DARK, alpha=0.08, z=2)
                    self.reach(top)
                if column.fc != 0:
                    self.c.opacity = 0.12
                    self.styled_rect(base_x, cw, self.y(column.ac), self.y(column.ac + column.fc), scenario_style("FC"))
                    self.c.opacity = 1.0
            if m.base is not None and m.base_scenario:
                if m.actual_part is not None and m.actual_part < m.base:
                    # The running month: the actuals so far, the forecast above them
                    self.bar(base_x, cw, 0, m.actual_part, "AC", selected)
                    self.bar(base_x, cw, m.actual_part, m.base, "FC", selected)
                    if show_value_labels:
                        middle = center + lay.column_shift
                        self.column_number(middle, self.y(m.actual_part / 2), cw, abs(self.y(0) - self.y(m.actual_part)), fmt_detail(m.actual_part), True,
                                           f"ac:{m.index + 1}")
                        if m.forecast_part is not None:
                            self.column_number(middle, self.y((m.actual_part + m.base) / 2), cw, abs(self.y(m.actual_part) - self.y(m.base)),
                                               fmt_detail(m.forecast_part), False, f"fc:{m.index + 1}")
                else:
                    self.bar(base_x, cw, 0, m.base, "AC" if m.actual_part is not None else m.base_scenario, selected)
                if show_value_labels:
                    if m.base >= 0:
                        self.text(center + lay.column_shift, self.y(m.base) - 4, fmt_detail(m.base), key=f"value:{m.index + 1}")
                    else:
                        self.text(center + lay.column_shift, self.y(m.base) + 4, fmt_detail(m.base), "middle", "hanging", key=f"value:{m.index + 1}")
            second_waterfall = two_waterfalls and m.ghost_start is None
            if not second_waterfall and m.delta is not None and m.waterfall_start is not None and m.waterfall_end is not None:
                self.h_line(previous_end[0], base_x, previous_end[1])
                month_step(base_x, m, m.waterfall_start, m.waterfall_end)
                waterfall_number(m, center)
                previous_end = (base_x + cw, m.waterfall_end)

        # ---- the triangles of the context (IBCS): the context scenario pointing at the month columns ----
        show_triangles = context is not None and context.monthly and show_totals and \
            (settings.display_triangles == "always" or (settings.display_triangles == "auto" and context_absolute_shown))
        if show_triangles:
            triangle = max(5, min(size * 0.9, cw * 0.45))
            style = scenario_style(context.scenario, self.plan_fill)
            for i, m in enumerate(model.months):
                value = m.values[context.scenario]
                if value is not None and m.base is not None:
                    tip_x, tip_y = self.ox + month_center(i) + lay.column_shift - cw / 2, self.oy + self.y(value)
                    self.c.path([[(tip_x, tip_y), (tip_x - triangle, tip_y - triangle / 2), (tip_x - triangle, tip_y + triangle / 2)]],
                                style.fill, z=3, stroke=GREY if context.scenario == "PP" else DARK, line=1)
                    self.reach(self.y(value) - triangle / 2)

        # ---- the right total, stacked by part (e.g. AC + FC) ----
        right_x = lay.right_total - lay.total_bar_width / 2
        if two_waterfalls:
            # The first waterfall runs on to the total; the second from the whole reference, the realized months transparent
            if show_totals:
                self.h_line(previous_end[0], right_x, previous_end[1])
            previous_end = (ref_x + lay.total_bar_width, t.reference)
            for i, m in enumerate(model.months):
                base_x = month_center(i) + lay.column_shift - cw / 2
                if m.ghost_start is not None and m.ghost_end is not None and m.delta is not None:
                    self.h_line(previous_end[0], base_x, previous_end[1])
                    self.c.opacity = 0.25
                    month_step(base_x, m, m.ghost_start, m.ghost_end)
                    self.c.opacity = 1.0
                    previous_end = (base_x + cw, m.ghost_end)
                elif m.delta is not None and m.waterfall_start is not None and m.waterfall_end is not None:
                    self.h_line(previous_end[0], base_x, previous_end[1])
                    month_step(base_x, m, m.waterfall_start, m.waterfall_end)
                    waterfall_number(m, month_center(i))
                    previous_end = (base_x + cw, m.waterfall_end)
        if show_totals:
            if model.compared_month_count > 0:
                self.h_line(previous_end[0], right_x, previous_end[1])
            stack_bottom = 0
            for part in t.base_parts:
                top = stack_bottom + part.value
                self.bar(right_x, lay.total_bar_width, stack_bottom, top, part.scenario)
                mid = self.y(stack_bottom + part.value / 2)
                if not axis_mode or name(part.scenario) != base_column_name:
                    self.name_text(right_x + lay.total_bar_width + 4, mid, name(part.scenario), "start")
                if len(t.base_parts) > 1:
                    self.column_number(lay.right_total, mid, lay.total_bar_width, abs(self.y(stack_bottom) - self.y(top)),
                                       fmt_total(part.value), part.scenario == "AC", f"total:{part.scenario}")
                stack_bottom = top
            end_label(lay.right_total, 0, t.base, fmt_total(t.base), "total")

            # The storytelling variances: from the reference total to the base total (and the actual parts, the context)
            self.h_line(ref_x + lay.total_bar_width, lay.delta + lay.delta_bar_width, t.reference)
            self.h_line(right_x + lay.total_bar_width, lay.delta + lay.delta_bar_width, t.target)
            self.delta_bar(lay.delta, lay.delta_bar_width, t.reference, t.target, False, self.ann.attention("main"))
            self.text(lay.delta + lay.delta_bar_width + 4, self.y((t.reference + t.target) / 2), story_text(t.delta, t.delta_percent, "main"),
                      "start", "middle", key="story:main")
            if t.parts:
                slot = lay.delta_slots[1]
                self.h_line(ref_x + lay.total_bar_width, slot + lay.delta_bar_width, t.parts.reference.value)
                self.h_line(right_x + lay.total_bar_width, slot + lay.delta_bar_width, t.parts.base.value)
                self.delta_bar(slot, lay.delta_bar_width, t.parts.reference.value, t.parts.base.value, False, self.ann.attention("parts"))
                self.text(slot + lay.delta_bar_width + 4, self.y((t.parts.reference.value + t.parts.base.value) / 2),
                          story_text(t.parts.delta, parts_percent, "parts"), "start", "middle", key="story:parts")
            if context:
                self.h_line(left_x(context.scenario) + lay.total_bar_width, lay.delta_context + lay.delta_bar_width, context.total)
                self.h_line(right_x + lay.total_bar_width, lay.delta_context + lay.delta_bar_width, context.target)
                self.delta_bar(lay.delta_context, lay.delta_bar_width, context.from_, context.to, False, self.ann.attention("context"))
                self.text(lay.delta_context + lay.delta_bar_width + 4, self.y((context.from_ + context.to) / 2),
                          story_text(context.delta, context.delta_percent, "context"), "start", "middle", key="story:context")

        # ---- small multiples, the total with its own scale: the scaling indicator (IBCS) ----
        # A blue band from 0 to the value that fills the other charts, a line at that value and the value under it; from
        # before the left total columns to after the names next to the right total
        indicator_left = min(back_x, front_x) - 0.225 * lay.unit if show_totals else lay.month_start - 0.2 * lay.unit
        self.geometry = {"zero_y": self.y(0), "indicator_left": indicator_left,
                         "last_top": (lay.right_total + lay.total_bar_width / 2, self.y(t.base), t.base) if t.base > 0 else None}
        if scaling_indicator is not None and scaling_indicator > 0:
            indicator_y = self.y(scaling_indicator)
            self.geometry["indicator_y"] = indicator_y
            names_width = max([0] + [measure(names[p.scenario]) for p in t.base_parts]) if show_totals else 0
            right = lay.right_total + lay.total_bar_width / 2 + (4 + names_width + 4 if names_width > 0 else 0.225 * lay.unit)
            self.rect(indicator_left, min(indicator_y, self.y(0)), right - indicator_left, abs(self.y(0) - indicator_y),
                      fill=SELECTED, alpha=0.2, z=0.5)
            self.line(indicator_left, indicator_y, right, indicator_y, SELECTED, 1.5, z=1)
            self.text(right, indicator_y + 3, fmt_total(scaling_indicator), "end", "hanging", color=SELECTED, weight="bold")

        # ---- the scaling band: light blue from 0 to its value over the whole chart, its value above its line ----
        if band is not None:
            band_y = self.y(band)
            names_width = max([0] + [measure(name(p.scenario)) for p in t.base_parts]) if show_totals else 0
            right = lay.right_total + lay.total_bar_width / 2 + (4 + names_width + 4 if names_width > 0 else 0.225 * lay.unit) \
                if show_totals else months_end
            self.rect(indicator_left, min(band_y, self.y(0)), right - indicator_left, abs(self.y(0) - band_y), fill=SELECTED, alpha=0.06, z=0.5)
            self.line(indicator_left, band_y, right, band_y, SELECTED, 1.5, z=1)
            self.text(right, band_y - 3, fmt_total(band), "end", color=SELECTED, weight="bold")

        # ---- the zero lines ----
        baseline_y = self.y(0)
        overhang = 0.225 * lay.unit
        self.line(lay.month_start, baseline_y, months_end, baseline_y, ZERO_LINE, 1.5, z=6)
        if show_totals:
            if separate and back:
                # Side by side: each column (often another year) has its own zero line, with a gap in between
                gap = front_x - (back_x + lay.total_bar_width)
                side_overhang = max(0, min(overhang, gap / 2 - 4))
                self.line(back_x - overhang, baseline_y, back_x + lay.total_bar_width + side_overhang, baseline_y, ZERO_LINE, 1.5, z=6)
                self.line(front_x - side_overhang, baseline_y, front_x + lay.total_bar_width + overhang, baseline_y, ZERO_LINE, 1.5, z=6)
            else:
                self.line(back_x - overhang, baseline_y, front_x + lay.total_bar_width + overhang, baseline_y, ZERO_LINE, 1.5, z=6)
            self.line(right_x - overhang, baseline_y, right_x + lay.total_bar_width + overhang, baseline_y, ZERO_LINE, 1.5, z=6)

        # ---- under the axis: the months, the periods and (IBCS 05X) the scenario names ----
        line1 = plot_height + size + 3
        row_height = size + 3
        last_row = line1

        def under_axis(x, value, rows_from=1, anchor="middle"):
            """A text under the axis from the given row on, a row per line"""
            nonlocal last_row
            for k, line in enumerate(lines_of(value)):
                row = line1 + (rows_from - 1 + k) * row_height
                self.text(x, row, line, anchor, halo=0)
                last_row = max(last_row, row)

        if show_axis_labels:
            labels = chart.month_labels(self.month_width, self.main_size)
            for i, m in enumerate(model.months):
                x = month_center(i) + lay.column_shift
                under_axis(x, labels[m.index])
                # The scenario name under the first month of each part (Jan AC, Sep FC), left aligned with the month name
                if axis_mode and settings.display_axis_names == "all" and m.base_scenario and \
                        m.base_scenario != (model.months[i - 1].base_scenario if i > 0 else None):
                    under_axis(x - measure(labels[m.index]) / 2, name(m.base_scenario), 2, "start")
            if show_totals:
                if separate and back:
                    under_axis(back_x + lay.total_bar_width / 2, left_period(back["scenario"]))
                    under_axis(front_x + lay.total_bar_width / 2, left_period(front["scenario"]))
                    if axis_mode:
                        under_axis(back_x + lay.total_bar_width / 2, column_name(back), 2)
                        under_axis(front_x + lay.total_bar_width / 2, column_name(front), 2)
                else:
                    under_axis(lay.left_total, left_period(front["scenario"]))
                    if axis_mode:
                        under_axis(lay.left_total, "/".join(column_name(c) for c in left_columns), 2)
                under_axis(lay.right_total, chart.period_label(model))
                if axis_mode:
                    # The parts of the total are added up, so "AC+FC"
                    under_axis(lay.right_total, base_column_name, 2)

        # ---- names under the axis (IBCS 05X): the names next to the first month pair and after the last month ----
        if axis_tags and show_value_labels:
            first = first_pair
            if first:
                pair_left = month_center(first.index) - lay.column_shift - cw / 2 - 4
                tags = []
                if first.base is not None and first.base_scenario:
                    tags.append([self.y(first.base), name(first.base_scenario), first.base_scenario])
                if first.reference is not None and not first.filled:
                    scenario = first.reference_scenario or ref
                    tags.append([self.y(first.reference), name(scenario), scenario])
                context_value = first.values[context.scenario] if context else None
                if show_triangles and context_value is not None:
                    tags.append([self.y(context_value), name(context.scenario), context.scenario])
                # Keep the names apart (wrapped names take more lines), pushing upwards from the lowest
                tags.sort(key=lambda tag: -tag[0])
                for k in range(1, len(tags)):
                    distance = (len(tags[k][1].split()) + len(tags[k - 1][1].split())) / 2 * size * 1.15
                    tags[k][0] = min(tags[k][0], tags[k - 1][0] - distance)
                # A little stagger, following the order in time: the earliest name (e.g. PY) most to the left
                step = max(2, size * 0.3)
                ranks = [TIME_ORDER.index(tag[2]) for tag in tags]
                latest = max(ranks) if ranks else 0
                for tag, rank in zip(tags, ranks, strict=True):
                    self.name_text(pair_left - (latest - rank) * step, tag[0], tag[1], "end")
            last = next((m for m in reversed(model.months) if m.base is not None), None)
            if last and first and last.base_scenario and last.base_scenario != first.base_scenario:
                self.name_text(month_center(last.index) + lay.column_shift + cw / 2 + 4, self.y(last.base / 2), name(last.base_scenario), "start")

        # ---- the variance charts above the main chart ----
        def fmt_percent(v):
            return f.delta(v, model.decimals.percent)

        if context and context_absolute_shown:
            panels.context_waterfall(self, bands.panels["context_absolute"], panel_labels[2], context.scenario, context.delta, show_value_labels,
                                     fmt_detail_delta, fmt_total_delta, story_text(context.delta, context.delta_percent, "context"))
        if "main_percent" in bands.panels:
            panels.pin_chart(self, bands.panels["main_percent"], panel_labels[0], ref, [m.delta_percent for m in model.months], t.delta_percent,
                             show_value_labels, fmt_percent, self.percent_caps, "main")
        if context and "context_percent" in bands.panels:
            panels.pin_chart(self, bands.panels["context_percent"], panel_labels[1], context.scenario,
                             [m.context_delta_percent for m in model.months], context.delta_percent, show_value_labels, fmt_percent,
                             self.percent_caps, "context")

        # ---- the names of the ytd columns: an inline legend right of the last one, in the middle of its parts ----
        def ytd_text(x, y, value, anchor="middle", baseline="alphabetic", key=None):
            self.text(x, y, value, anchor, baseline, size=ytd_size, alpha=ytd_alpha, key=key)

        last_ytd = max((k for k, c in enumerate(ytd) if c is not None), default=-1) if ytd else -1
        if last_ytd >= 0:
            column = ytd[last_ytd]
            name_x = month_center(last_ytd) + lay.column_shift + cw / 2 + 4
            if column.ac != 0:
                ytd_text(name_x, self.y(column.ac / 2), ytd_names["AC"], "start", "middle")
            if column.fc != 0:
                ytd_text(name_x, self.y(column.ac + column.fc / 2), ytd_names["FC"], "start", "middle")

        # ---- the values of the comparison columns behind, where they stick out and touch no other text ----
        if chart.settings.display_reference_numbers and show_value_labels:
            for i, m in enumerate(model.months):
                r = m.reference
                if r is None or m.filled:
                    continue
                base = m.base or 0
                up = r > 0
                if (r <= max(0, base)) if up else (r >= min(0, base)):
                    continue
                x = month_center(i) - lay.column_shift
                yy = self.y(r) - 4 if up else self.y(r) + 4
                baseline = "alphabetic" if up else "hanging"
                box = self.c.text_box(self.ox + x, self.oy + yy, fmt_detail(r), size, "middle", baseline)
                if self.c.is_free(box, self.ox, self.oy, self.ox + self.width, self.oy + self.height):
                    self.text(x, yy, fmt_detail(r), "middle", baseline, key=f"reference:{m.index + 1}")

        # ---- the totals of the ytd columns: on top of each column where they touch no other text, as their names ----
        if ytd and settings.ytd_numbers:
            for i, column in enumerate(ytd):
                if column is None:
                    continue
                total = column.ac + column.fc
                up = total >= 0
                x, yy = month_center(i) + lay.column_shift, self.y(total) - 4 if up else self.y(total) + 4
                baseline = "alphabetic" if up else "hanging"
                box = self.c.text_box(self.ox + x, self.oy + yy, fmt_total(total), ytd_size, "middle", baseline)
                if self.c.is_free(box, self.ox, self.oy, self.ox + self.width, self.oy + self.height):
                    ytd_text(x, yy, fmt_total(total), "middle", baseline, f"ytd:{i + 1}")

        # ---- the line after the last-closed month: from under the texts under the axis up to the highest number; the grey
        # guide lines between the quarters from just below the zero line up to the highest number (not where the black line is)
        closed_shown = settings.display_closed_line and model.comparison.main == "AC" and 0 <= model.last_closed < len(model.months) - 1
        content_top = max(0, min(self.content_top - self.oy, baseline_y) - 2)
        if settings.display_guide_lines and len(model.months) == 12:
            for k in range(3, len(model.months), 3):
                if closed_shown and k == model.last_closed + 1:
                    continue
                x = lay.month_start + k * lay.slot
                self.line(x, content_top, x, baseline_y + 6, LINE, 1, z=1)
        if closed_shown:
            x = lay.month_start + (model.last_closed + 1) * lay.slot
            self.line(x, content_top, x, min(self.height, last_row + size * 0.25), ZERO_LINE, 1.5, z=6.5)

        # ---- the numbered markers, on top of everything ----
        self.draw_markers(lambda index, fx: lay.month_start + (index + fx) * lay.slot)

def draw_body(chart, canvas: Canvas, x: float, y: float, width: float, height: float, size: float) -> float:
    """Draws the chart in its area; returns how far its leftmost element is from x (the title lines up with it)"""
    if chart.cells is not None:
        from ._multiples import draw_multiples
        draw_multiples(chart, canvas, x, y, width, height, size)
        return 0.0
    canvas.group = "chart"
    try:
        if chart.view != "chart":
            from ._draw_values import ValuesDrawing
            ValuesDrawing(chart, canvas, x, y, width, height, size, kind=chart.view).draw()
            return 0.0
        canvas.mark_left()
        ColumnDrawing(chart, canvas, x, y, width, height, size).draw()
    finally:
        canvas.group = None
    return max(0.0, canvas.left_edge - x) if canvas.left_edge != float("inf") else 0.0
