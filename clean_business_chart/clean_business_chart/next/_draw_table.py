"""
The table view, drawn as the Power BI visual lays out its HTML table (tableView.ts, IBCS table template 03): the
scenario names with a notation bar under them (solid AC, double line PL, hatched FC, grey PY), dotted lines between the
months, a bold total row with a line above it and the notation bars once more at the bottom. The columns are separated
by white space, not by lines. Variances have a green circle (good) or a red square (bad) in front of them: hatched when
based on the forecast, outlined when based on a plan.

The sizes follow the browser: cell padding 0.25em x 0.1em, 0.9em between the columns, lines as high as the font's line
box. Small multiples: one table per multiple, its name above it. The picture grows when the tables need more room.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ._canvas import BROWSER_ASCENT, BROWSER_DESCENT, Canvas
from ._draw_column import BACKGROUND, BAD, DARK, GOOD, GREY, LINE, PREVIOUS_ACTUAL, PREVIOUS_VERSION, SELECTED, TEXT, ZERO_LINE
from ._model import ChartModel, MonthPoint

PLANS = ("PL", "PL2")
BAR = 4             # the height of a notation bar
# The browser draws a border of 1.5 px as 1 px (whole device pixels): the line above the totals, the double line of PL
BORDER = 1
TEXT_LEFT = 8       # the title lines up with the text of the first column (the cell padding of the visual)


@dataclass
class Column:
    header: str
    kind: str                       # "text", "value", "delta" or "percent"
    group: str                      # "label", "values" or "variances"
    month: Callable[[MonthPoint], object]
    total: object
    # The notation bar: one scenario, or the parts of AC&FC with their share of the months
    scenario: str | None = None
    parts: list[tuple[str, float]] | None = None
    forecast: Callable[[MonthPoint], bool] = lambda m: False
    total_forecast: bool = False
    planned: Callable[[MonthPoint], bool] = lambda m: False
    total_planned: bool = False
    # Variance columns that belong together (Δ and Δ%): their id and the header of the combined layout
    pair: tuple[str, str] | None = None


def table_columns(chart, model: ChartModel) -> list[Column]:
    """The columns: the months, every scenario, AC&FC (and AC2&FC2), the variances with the reference and the context"""
    s = chart.settings
    t = model.totals
    name = chart.name
    reference_parts = {p.scenario for p in t.reference_parts}
    ref = chart_name(model.estimate_names["reference"]) or (
        "&".join(name(p.scenario) for p in t.reference_parts) if len(reference_parts) > 1 else name(model.comparison.reference))
    base_name = chart_name(model.estimate_names["base"]) or (
        "&".join(name(p.scenario) for p in t.base_parts) if t.base_parts else name(model.comparison.main))

    def is_forecast(m: MonthPoint) -> bool:
        return m.base_scenario == "FC"

    def planned(m: MonthPoint) -> bool:
        return m.base_scenario in PLANS

    total_planned = bool(t.base_parts) and all(p.scenario in PLANS for p in t.base_parts)
    total_forecast = any(p.scenario == "FC" for p in t.base_parts)

    def with_calculation(header: str, later: str, earlier: str, is_context: bool) -> str:
        wanted = s.table_calculation == "always" or (s.table_calculation == "auto" and is_context and model.comparison.main != "AC")
        return f"{header} ({later}\u2212{earlier})" if wanted else header

    def label(m: MonthPoint) -> str:
        from ._column import MONTHS
        return f"Q{m.index + 1}" if len(model.months) == 4 else MONTHS[s.display_language][m.index]

    def value_of(scenario):
        return lambda m: m.values[scenario]

    columns = [Column(chart._text("Table_Quarter" if len(model.months) == 4 else "Table_Month"), "text", "label", label,
                      chart._text("Table_Total"))]
    for scenario in model.available:
        columns.append(Column(name(scenario), "value", "values", value_of(scenario), t.per_scenario[scenario], scenario=scenario))
    included = sum(1 for m in model.months if m.included) or 1
    if len(reference_parts) > 1:
        columns.append(Column(
            ref, "value", "values", lambda m: m.reference if m.included else None, t.reference,
            parts=[(p.scenario, sum(1 for m in model.months if m.included and m.reference_scenario == p.scenario) / included)
                   for p in t.reference_parts],
            forecast=lambda m: m.reference_scenario == "FC2"))
    if len(t.base_parts) > 1:
        # IBCS: "&" joins scenarios that together make up the time series, e.g. AC&FC
        columns.append(Column(
            chart_name(model.estimate_names["base"]) or "&".join(name(p.scenario) for p in t.base_parts), "value", "values",
            lambda m: m.base if m.included else None, t.base,
            parts=[(p.scenario, sum(1 for m in model.months if m.included and m.base_scenario == p.scenario) / included)
                   for p in t.base_parts],
            forecast=is_forecast))
    variance = {"forecast": is_forecast, "planned": planned, "total_planned": total_planned, "total_forecast": total_forecast}
    main_header = with_calculation(f"\u0394{ref}", base_name, ref, False)
    columns += [
        Column(main_header, "delta", "variances", lambda m: m.delta, t.delta, pair=("main", main_header), **variance),
        Column(f"\u0394{ref}%", "percent", "variances", lambda m: m.delta_percent, t.delta_percent, pair=("main", main_header), **variance),
    ]
    context = t.context
    if context:
        context_name = name(context.scenario)
        # From the earlier to the later scenario, e.g. AC&FC−PY or FC−PL
        later = context.to == context.total and context.from_ != context.total
        header = (with_calculation(f"\u0394{context_name}", context_name, base_name, True) if later
                  else with_calculation(f"\u0394{context_name}", base_name, context_name, True))
        columns += [
            Column(header, "delta", "variances", lambda m: m.context_delta, context.delta, pair=("context", header), **variance),
            Column(f"\u0394{context_name}%", "percent", "variances", lambda m: m.context_delta_percent, context.delta_percent,
                   pair=("context", header), **variance),
        ]
    return columns


def chart_name(name: str | None) -> str | None:
    """An own name without its new lines"""
    from ._column import flat
    return flat(name) if name else None


def cell_text(chart, model: ChartModel, value: object, kind: str) -> str:
    """A cell: values and variances with the decimals of the months (also the totals), percentages with their own"""
    if isinstance(value, str):
        return value
    formatter = chart._formatter
    scaled = None if value is None else value / model.multiplier.denominator
    if kind == "value":
        return formatter.value(scaled, model.decimals.details)
    if kind == "delta":
        return formatter.delta(scaled, model.decimals.details)
    if kind == "percent":
        return formatter.percent(value, model.decimals.percent)
    return "" if value is None else str(value)


def grid_of(chart, model: ChartModel, ann=None) -> list[list[str]]:
    """
    The texts of the table, row by row as the visual has them (the notation rows empty, a combined header once, the number of
    a marker after the text of its cell)
    """
    columns = table_columns(chart, model)
    shown = header_cells(chart, columns)

    def with_marker(text: str, header: str, row: int | str) -> str:
        marker = ann.cell_marker(header, row) if ann else None
        return text + (str(marker.n) if marker else "")

    rows = [[text for text, _, _ in shown], [""] * len(shown)]
    rows += [[with_marker(cell_text(chart, model, c.month(m), c.kind), c.header, m.index + 1) for c in columns] for m in model.months]
    rows += [[with_marker(cell_text(chart, model, c.total, c.kind), c.header, "total") for c in columns], [""] * len(shown)]
    return rows


def header_cells(chart, columns: list[Column]) -> list[tuple[str, int, int]]:
    """The header cells: (text, first column, number of columns); combined: one header over the pair (Δ and Δ%)"""
    combined = chart.settings.table_variance_headers == "combined"
    cells = []
    for i, c in enumerate(columns):
        if combined and c.pair and i > 0 and columns[i - 1].pair and columns[i - 1].pair[0] == c.pair[0]:
            cells[-1] = (cells[-1][0], cells[-1][1], cells[-1][2] + 1)
            continue
        cells.append((c.pair[1] if combined and c.pair else c.header, i, 1))
    return cells


@dataclass
class TableLayout:
    x: list[float] = field(default_factory=list)       # the left of each cell
    w: list[float] = field(default_factory=list)       # the width of each cell (with its padding)
    height: float = 0


class TableDrawing:
    """One table from (x, y): its layout in the sizes of the browser, then drawn; .height is the room it takes"""

    def __init__(self, chart, canvas: Canvas, model: ChartModel, x: float, y: float, size: float, ann=None):
        self.chart, self.c, self.model, self.x, self.y, self.size = chart, canvas, model, x, y, size
        s = chart.settings
        self.ann = ann if ann is not None else chart.annotations.of(None)
        self.columns = table_columns(chart, model)
        self.headers = header_cells(chart, self.columns)
        self.pad_x, self.pad_y, self.spacing = 0.1 * size, 0.25 * size, 0.9 * size
        self.line_box = line_box(size)
        self.light_plan = "#F8F8F8" if model.comparison.key == "PL_PL2" or s.display_light_plan_fill else BACKGROUND
        self.selected = set(s.highlight_months)
        self.no_totals = s.display_value_kind == "ratios"
        self.texts = [[cell_text(chart, model, c.month(m), c.kind) for c in self.columns] for m in model.months]
        self.totals = [cell_text(chart, model, c.total, c.kind) for c in self.columns]
        # A column with a numbered marker: room for it on the right in every row (the numbers keep their place)
        self.right_pad = [1.45 * size if any(self.ann.cell_marker(c.header, row) for row in [*(m.index + 1 for m in model.months), "total"])
                          else self.pad_x for c in self.columns]
        self.layout = self.lay_out()

    # ---- the sizes ----

    def measure(self, text: str, weight: str = "normal") -> float:
        """The width of a text as the browser lays it out (not hinted wider, as small texts are drawn)"""
        return self.c.measure(text, 100, weight) * self.size / 100

    def mark_width(self, column: Column, value: object, forecast: bool) -> float:
        """The mark in front of a number (with the gap after it), 0 without"""
        s = self.chart.settings
        if s.table_markers and column.kind in ("delta", "percent") and isinstance(value, (int, float)) and value != 0:
            return 0.65 * self.size + 0.5 * self.size
        if self.mixed_forecast(column, value, forecast):
            return 0.5 * self.size + 0.5 * self.size
        return 0

    def annotated(self, column: Column, value: object, row: int | str) -> bool:
        """A number with a blue ellipse around it (an annotation of its cell)"""
        return column.kind != "text" and isinstance(value, (int, float)) and self.ann.ellipse(f"table:{column.header}:{row}")

    def ellipse_room(self, column: Column, value: object, forecast: bool, row: int | str) -> float:
        """Next to a marker the ellipse takes room on the left (the visual: no negative margin there)"""
        return 0.4 * self.size if self.annotated(column, value, row) and self.mark_width(column, value, forecast) else 0

    def mixed_forecast(self, column: Column, value: object, forecast: bool) -> bool:
        return self.chart.settings.table_forecast_mark and column.kind == "value" and forecast and value is not None \
            and column.parts is not None

    def lay_out(self) -> TableLayout:
        size = self.size
        widths = []
        for k, column in enumerate(self.columns):
            needs = []
            for i, m in enumerate(self.model.months):
                text = self.texts[i][k]
                extra = size if k == 0 and m.index + 1 in self.selected else 0
                needs.append(self.measure(text) + extra + (self.mark_width(column, column.month(m), column.forecast(m)) if text else 0) +
                             self.ellipse_room(column, column.month(m), column.forecast(m), m.index + 1))
            if not self.no_totals:
                total = self.totals[k]
                needs.append(self.measure(total, "semibold") + (self.mark_width(column, column.total, column.total_forecast) if total else 0) +
                             self.ellipse_room(column, column.total, column.total_forecast, "total"))
            widths.append(max(needs + [0]))
        for text, first, span in self.headers:
            if span == 1:
                widths[first] = max(widths[first], self.measure(text, "semibold"))
        # A header over two columns: what it needs more is shared by its columns
        for text, first, span in self.headers:
            if span > 1:
                room = sum(widths[first:first + span]) + (span - 1) * (self.spacing + 2 * self.pad_x)
                more = self.measure(text, "semibold") - room
                if more > 0:
                    for k in range(first, first + span):
                        widths[k] += more / span
        layout = TableLayout()
        left = self.x + self.spacing
        for k, w in enumerate(widths):
            layout.x.append(left)
            layout.w.append(w + self.pad_x + self.right_pad[k])
            left += w + self.pad_x + self.right_pad[k] + self.spacing
        layout.height = self.name_row() + 2 * self.notation_row() + len(self.model.months) * self.month_row() + \
            (0 if self.no_totals else self.total_row())
        return layout

    def name_row(self) -> float:
        return self.line_box + 2 * self.pad_y

    def notation_row(self) -> float:
        return 0.15 * self.size + BAR + 0.35 * self.size

    def month_row(self) -> float:
        return self.line_box + 2 * self.pad_y + 1

    def total_row(self) -> float:
        return BORDER + self.line_box + 2 * self.pad_y

    @property
    def right(self) -> float:
        return self.layout.x[-1] + self.layout.w[-1] if self.layout.x else self.x

    # ---- drawing ----

    def draw(self) -> float:
        """Draws the table; returns its height"""
        layout = self.layout
        y = self.y
        self.draw_headers(y)
        y += self.name_row()
        self.draw_notation(y)
        y += self.notation_row()
        for i, m in enumerate(self.model.months):
            self.draw_row(y, self.texts[i], [col.month(m) for col in self.columns], [col.forecast(m) for col in self.columns],
                          [col.planned(m) for col in self.columns], selected=m.index + 1 in self.selected, row=m.index + 1)
            for k in range(len(self.columns)):
                self.c.line(layout.x[k], y + self.month_row() - 0.5, layout.x[k] + layout.w[k], y + self.month_row() - 0.5, LINE, 1,
                            z=1, dash=(1, 1))
            y += self.month_row()
        if not self.no_totals:
            for k in range(len(self.columns)):
                self.c.line(layout.x[k], y + BORDER / 2, layout.x[k] + layout.w[k], y + BORDER / 2, ZERO_LINE, BORDER, z=1)
            self.draw_row(y + BORDER, self.totals, [col.total for col in self.columns], [col.total_forecast for col in self.columns],
                          [col.total_planned for col in self.columns], bold=True, row="total")
            y += self.total_row()
        self.draw_notation(y)
        return layout.height

    def baseline(self, top: float) -> float:
        return top + self.pad_y + round(BROWSER_ASCENT * self.size)

    def draw_headers(self, top: float) -> None:
        layout = self.layout
        for text, first, span in self.headers:
            last = first + span - 1
            if self.columns[first].kind == "text":
                self.c.text(layout.x[first] + self.pad_x, self.baseline(top), text, self.size, TEXT, weight="semibold")
            else:
                self.c.text(layout.x[last] + layout.w[last] - self.right_pad[last], self.baseline(top), text, self.size, TEXT, anchor="end",
                            weight="semibold")

    def draw_row(self, top: float, texts: list[str], values: list, forecasts: list[bool], plans: list[bool], selected: bool = False,
                 bold: bool = False, row: int | str = 0) -> None:
        layout, size = self.layout, self.size
        weight = "semibold" if bold else "normal"
        baseline = self.baseline(top)
        middle = top + self.pad_y + self.line_box / 2
        for k, column in enumerate(self.columns):
            text = texts[k]
            marker = self.ann.cell_marker(column.header, row)
            if marker:
                # In the room on the right of its column: a blue dot with a white number (open: a blue circle, a blue number)
                d = 1.35 * size
                cx = layout.x[k] + layout.w[k] - 0.15 * size - d / 2
                self.c.circle_xy(cx, middle, d / 2, d / 2, BACKGROUND if self.ann.open else SELECTED, SELECTED if self.ann.open else None,
                                 1.5, z=9)
                self.c.text(cx, middle, str(marker.n), 0.85 * size, SELECTED if self.ann.open else BACKGROUND, "middle", "central",
                            weight="bold", z=9, check=False)
            if not text:
                continue
            left, right = layout.x[k] + self.pad_x, layout.x[k] + layout.w[k] - self.right_pad[k]
            if column.kind == "text":
                width = self.c.text(left, baseline, text, size, TEXT, weight=weight)
                if selected:
                    # A small blue diamond after the month (the text stays black)
                    half = 0.25 * size * 2 ** 0.5
                    cx, cy = left + width + 0.75 * size, baseline - 0.35 * size
                    self.c.path([[(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)]], SELECTED, z=3)
                continue
            self.c.text(right, baseline, text, size, TEXT, anchor="end", weight=weight)
            if self.annotated(column, values[k], row):
                # A blue ellipse around the number (0.4em room on both sides), as high as the line
                w = self.c.measure(text, size, weight)
                self.c.circle_xy(right - w / 2, middle, w / 2 + 0.4 * size + 0.75, self.line_box / 2 + 0.75, None, SELECTED, 1.5, z=8)
            self.draw_mark(column, values[k], forecasts[k], plans[k], left, middle)

    def draw_mark(self, column: Column, value: object, forecast: bool, planned: bool, left: float, middle: float) -> None:
        """The marker of a variance (circle good, square bad; hatched forecast, outlined plan) or the mark of a forecast month"""
        size, c = self.size, self.c
        s = self.chart.settings
        if self.mixed_forecast(column, value, forecast):
            w, h = 0.5 * size, 0.9 * size
            c.hatch(left, middle - h / 2, w, h, DARK, 3.5, 1.5, background=BACKGROUND, z=3)
            c.rect(left + 0.5, middle - h / 2 + 0.5, w - 1, h - 1, stroke=DARK, line=1, z=3)
            return
        if not (s.table_markers and column.kind in ("delta", "percent") and isinstance(value, (int, float)) and value != 0):
            return
        good = (value > 0) == s.positive_is_good
        color = GOOD if good else BAD
        d = 0.65 * size
        top = middle - d / 2
        if forecast:
            if good:
                c.circle(left + d / 2, top + d / 2, d, BACKGROUND, z=3, hatch=(color, 3.5, 1.5))
                c.circle(left + d / 2, top + d / 2, d - 1, None, color, 1, z=3)
            else:
                c.hatch(left, top, d, d, color, 3.5, 1.5, background=BACKGROUND, z=3)
                c.rect(left + 0.5, top + 0.5, d - 1, d - 1, stroke=color, line=1, z=3)
        elif planned:
            if good:
                c.circle(left + d / 2, top + d / 2, d - 1.5, BACKGROUND, color, 1.5, z=3)
            else:
                c.rect(left + 0.75, top + 0.75, d - 1.5, d - 1.5, fill=BACKGROUND, stroke=color, line=1.5, z=3)
        elif good:
            c.circle(left + d / 2, top + d / 2, d, color, z=3)
        else:
            c.rect(left, top, d, d, fill=color, z=3)

    def draw_notation(self, top: float) -> None:
        """The notation bar of each column; under the months and the variances a normal line (one over a combined pair)"""
        layout = self.layout
        y = top + 0.15 * self.size
        for _, first, span in self.headers:
            last = first + span - 1
            column = self.columns[first]
            left, right = layout.x[first] + self.pad_x, layout.x[last] + layout.w[last] - self.right_pad[last]
            if column.group in ("label", "variances"):
                # A line of 1 px, in the middle of the row of bars (the cells are aligned in the middle)
                self.c.rect(left, y + (BAR - 1) / 2, right - left, 1, fill=ZERO_LINE, z=1)
            elif column.scenario:
                self.bar(column.scenario, left, y, right - left)
            elif column.parts:
                x = left
                for scenario, share in column.parts:
                    w = (right - left) * share
                    if w > 0:
                        self.bar(scenario, x, y, w)
                    x += w

    def bar(self, scenario: str, x: float, y: float, w: float) -> None:
        c = self.c
        if scenario == "AC":
            c.rect(x, y, w, BAR, fill=DARK, z=1)
        elif scenario == "AC2":
            c.rect(x, y, w, BAR, fill=PREVIOUS_ACTUAL, z=1)
        elif scenario == "PP":
            c.rect(x, y, w, BAR, fill=GREY, z=1)
        elif scenario in ("FC", "FC2"):
            color, spacing = (DARK, 4) if scenario == "FC" else (PREVIOUS_VERSION, 7)
            c.hatch(x, y, w, BAR, color, spacing, 1.5, background=BACKGROUND, z=1)
        elif scenario in PLANS:
            # Double line: outlined, like the PL columns
            color = DARK if scenario == "PL" else PREVIOUS_VERSION
            c.rect(x, y, w, BAR, fill=self.light_plan if scenario == "PL" else BACKGROUND, z=1)
            c.rect(x, y, w, BORDER, fill=color, z=1)
            c.rect(x, y + BAR - BORDER, w, BORDER, fill=color, z=1)


def line_box(size: float) -> float:
    """The height of a line of text in the browser: the line of the font, above and below the baseline in whole pixels"""
    return round(BROWSER_ASCENT * size) + round(BROWSER_DESCENT * size)


def draw_note(chart, canvas: Canvas, model: ChartModel, x: float, y: float, size: float) -> float:
    """Under a table: the variances are totalled over the compared months only, when that differs from all months"""
    if model.period.complete or model.compared_month_count <= 0:
        return 0
    from ._render import draw_lines, wrap
    text = chart._text("Note_ComparedMonths", str(sum(1 for m in model.months if m.included)))
    lines_box = line_box(size)
    lines = wrap(canvas, [(text, False)], canvas.width, size)
    bottom = draw_lines(canvas, lines, x + 8, y + 4, size, lines_box, style="italic", alpha=0.8)
    return bottom + 4 - y


def draw_tables(chart, canvas: Canvas, x: float, y: float, width: float, size: float) -> float:
    """The table, or one table per small multiple with its name above it; returns the bottom of what is drawn"""
    if chart.cells is None:
        canvas.group = "chart"
        try:
            table = TableDrawing(chart, canvas, chart.model, x, y, size)
            bottom = y + table.draw()
            canvas.tables.append(grid_of(chart, chart.model, table.ann))
        finally:
            canvas.group = None
        return bottom + draw_note(chart, canvas, chart.model, x, bottom, size)
    from ._render import draw_lines, wrap
    lines_box = line_box(size)
    for i, cell in enumerate(chart.cells):
        if cell.model is None and not cell.message:
            continue
        # The name: bold, 0.8em above it and 0.2em under it, 8 px in
        y += 0.8 * size
        draw_lines(canvas, [[(cell.shown_name, True)]], x + TEXT_LEFT, y, size, lines_box)
        y += lines_box + 0.2 * size
        if cell.message:
            # Why the total or the average cannot be shown, in its place (bold, as the error of a chart)
            lines = wrap(canvas, [(cell.message, True)], width - 16, size)
            y = draw_lines(canvas, lines, x + 8, y + 12, size, 1.4 * size) + 12
            continue
        canvas.group = i
        try:
            table = TableDrawing(chart, canvas, cell.model, x, y, size, chart.annotations.of(cell.label))
            y += table.draw()
            canvas.tables.append(grid_of(chart, cell.model, table.ann))
        finally:
            canvas.group = None
        y += draw_note(chart, canvas, cell.model, x, y, size)
    return y
