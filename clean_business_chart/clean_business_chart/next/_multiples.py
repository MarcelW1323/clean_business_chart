"""
Small multiples (IBCS 13A), laid out as the Power BI visual lays them out (visual.ts, smallMultiples.ts): one chart per
value of the small multiples column, all on one scale, so a column of 7 is equally high in every chart.

- Stacked (the default): every chart gets the height it needs at the common scale; charts are put above each other in
  columns, one frame around the set. A total that is more than 3 times as large as the largest other chart gets its own
  scale, the full height and a scaling indicator (a blue band up to a value of the other charts).
- Grid: rows of charts of one height with one 0-line per row; the total or the average is the last column.

Every chart is first drawn on a dry canvas (measured, not drawn) to learn the room it needs; then the cells are laid
out and the charts drawn in them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ._canvas import Canvas
from ._draw_column import SELECTED, TEXT, ColumnDrawing
from ._draw_panels import outlier_cap, percents_of
from ._draw_values import SWATCH, ValuesDrawing, swatch, total_items

# Room for the name at the top of a cell, in text lines
NAME_LINES = 1.4
# Smallest cell of the first layout, in text sizes
MIN_CELL_WIDTH = 16
MIN_CELL_HEIGHT = 9
MIN_FONT_PX = 8
GRID_LINE = "#404040"
GREY_CELL = "#F0F0F0"


# ---- the layout of the cells ----

def _place(taken: set[tuple[int, int]], rows: int, columns: int, high: int) -> bool:
    """A cell `high` places high in the first free spot from the top left"""
    for r in range(rows - high + 1):
        for c in range(columns):
            if all((r + dr, c) not in taken for dr in range(high)):
                taken.update((r + dr, c) for dr in range(high))
                return True
    return False


def rows_needed(cells, columns: int) -> int:
    """
    Rows needed when the cells are put in the grid one by one, each in the first free spot from the top left; the grey
    cell (total or average) has its fixed spot in the bottom right corner, a cell of two places is two high
    """
    grey = next((c for c in cells if c.grey), None)
    others = [c for c in cells if c is not grey]
    for rows in range(1, 2 * len(cells) + 3):
        taken: set[tuple[int, int]] = set()
        if grey is not None:
            if grey.span > rows:
                continue
            taken |= {(r, columns - 1) for r in range(rows - grey.span, rows)}
        if all(_place(taken, rows, columns, c.span) for c in others):
            return rows
    return max(1, sum(c.span for c in cells))


def grid_sizes(cells, width: float, height: float, size: float, spans: list[int], aspect: float = 1.6) -> list[tuple[float, float]]:
    """The width and height of the chart in each cell of a plain grid (the first layout: the size of the text, the needs)"""

    @dataclass
    class Spec:
        span: int
        grey: bool

    specs = [Spec(span, c.grey) for c, span in zip(cells, spans, strict=True)]
    places = sum(spans)
    best = (1, places, 0.0)
    for columns in range(1, max(1, places) + 1):
        rows = rows_needed(specs, columns)
        fit = min(width / columns / aspect, height / rows)
        if fit > best[2]:
            best = (columns, rows, fit)
    columns, rows, _ = best
    cell_width = math.floor(max(size * MIN_CELL_WIDTH, (width - 1) / columns))
    cell_height = math.floor(max(size * MIN_CELL_HEIGHT, (height - 1) / rows))
    name_height = size * NAME_LINES
    return [(cell_width - 1, min(span, rows) * cell_height - 1 - name_height) for span in spans]


def pack_stacks(items: list[dict], width: float, height: float, aspect: float, min_width: float) -> tuple[list[list[int]], float]:
    """
    Puts the charts in columns of cells above each other, all on one scale (pixels per unit): each chart gets `fixed`
    pixels plus `units` times the scale (`full`: the whole height). The charts keep their order and fill the columns one
    by one. Tries 1, 2, 3 ... columns and keeps the layout with the largest scale; a layout whose tallest chart is more
    than 1/`aspect` times as high as it is wide counts as smaller.
    """
    def height_of(item, f):
        return height if item.get("full") else item["fixed"] + item["units"] * f

    def fill(f):
        stacks: list[list[int]] = [[]]
        used = 0.0
        for i, item in enumerate(items):
            h = height_of(item, f)
            if stacks[-1] and used + h > height + 0.01:
                stacks.append([])
                used = 0
            stacks[-1].append(i)
            used += h
        return stacks

    limits = [(height - item["fixed"]) / item["units"] for item in items if not item.get("full") and item["units"] > 0]
    upper = max(0, min(limits + [1e9]))
    best = (fill(0), 0.0, -1.0)
    for columns in range(1, max(1, len(items)) + 1):
        column_width = width / columns
        if columns > 1 and column_width < min_width:
            break
        if len(fill(0)) > columns:
            continue
        low, high = 0.0, upper
        for _ in range(40):
            middle = (low + high) / 2
            if len(fill(middle)) <= columns:
                low = middle
            else:
                high = middle
        tallest = max([1] + [0 if item.get("full") else height_of(item, low) for item in items])
        score = low * min(1, column_width / (aspect * tallest))
        if score > best[2] * 1.01:
            best = (fill(low), low, score)
    return best[0], best[1]


@dataclass
class Cell:
    """A cell of the final layout: its box (with its right and bottom line) and the chart inside it under its name"""

    x: float
    y: float
    width: float
    height: float
    name_height: float
    grey: bool

    @property
    def host(self) -> tuple[float, float, float, float]:
        return self.x, self.y + self.name_height, self.width - 1, self.height - 1 - self.name_height


@dataclass
class Plan:
    """What is drawn in the end: the cells, how each chart is drawn in its cell, the frame and the scaling line"""

    size: float
    cells: dict[int, Cell] = field(default_factory=dict)
    extras: dict[int, dict] = field(default_factory=dict)
    frame: tuple[float, float, float, float] | None = None
    indicator_line: tuple[float, float, float, float] | None = None


def layout_stacks(stacks: list[list[tuple[int, float, bool]]], x: float, y: float, width: float, height: float, size: float) -> tuple[dict[int, Cell], tuple]:
    """
    Stacks of cells of their own height (index, height, grey): each stack is a column, its cells above each other. One frame
    around the set, as high as the highest column; a grey cell under others goes to the bottom of its column.
    """
    columns = max(1, len(stacks))
    column_width = math.floor((width - 1) / columns)
    bottom = min(math.floor(height - 1), max([0] + [sum(math.ceil(h) for _, h, _ in stack) for stack in stacks]))
    name_height = size * NAME_LINES
    cells: dict[int, Cell] = {}
    for c, stack in enumerate(stacks):
        top = y + 1
        for index, h, grey in stack:
            cell_height = math.ceil(h)
            cell_top = y + 1 + bottom - cell_height if grey and len(stack) > 1 else top
            cells[index] = Cell(x + 1 + c * column_width, cell_top, column_width, cell_height, name_height, grey)
            top += cell_height
    return cells, (x, y, columns * column_width + 1, bottom + 1)


# ---- the small multiples ----

class Multiples:
    def __init__(self, chart, canvas: Canvas, x: float, y: float, width: float, height: float, main_size: float):
        self.chart = chart
        self.canvas = canvas
        self.dry = canvas.dry()
        self.x, self.y, self.width, self.height = x, y, width, height
        self.main_size = main_size
        self.kind = chart.view
        self.cells = chart.cells
        self.numbers_shown: dict[int, bool] = {}
        # One limit for the outliers of the percentages over all charts (each chart its own would shorten a small value in
        # one chart and show a much larger one in full in another)
        valid = [c.model for c in self.cells if not c.message and c.model is not None and not c.model.error]
        self.percent_caps = {"main": outlier_cap([p for m in valid for p in percents_of(m, False)]),
                             "context": outlier_cap([p for m in valid for p in percents_of(m, True)])}

    def render(self, i: int, host: tuple[float, float, float, float], extra: dict, size: float, canvas: Canvas | None = None):
        """One chart in its place (on the dry canvas unless another is given); None when it is not drawn"""
        cell = self.cells[i]
        if cell.message or cell.model is None or cell.model.error:
            return None
        hx, hy, w, h = host
        target = canvas or self.dry
        common = dict(model=cell.model, month_width=w, main_size=self.main_size, ann=self.chart.annotations.of(cell.label))
        if self.kind == "chart":
            drawing = ColumnDrawing(self.chart, target, hx, hy, w, h, size, percent_caps=self.percent_caps, **common)
        else:
            s = self.chart.settings
            beside = total_items(cell.model, self.kind, s.variance_mode == "waterfall", self.chart._formatter) \
                if s.multiples_totals == "beside" and s.display_value_kind != "ratios" and self.kind in ("values", "combined") else None
            drawing = ValuesDrawing(self.chart, target, hx, hy, w, h, size, totals_beside=beside, kind=self.kind,
                                    percent_caps=self.percent_caps, **common)
        drawing.draw(**extra)
        if self.kind == "chart":
            self.numbers_shown[i] = drawing.value_labels
        return drawing

    @staticmethod
    def scale_of(scale: dict | None) -> float:
        return math.inf if scale is None or scale["factor"] is None else scale["factor"]

    def plan(self) -> Plan:
        """The text size follows the cells; the extended chart gets a smaller text (or fewer columns) when it would hide its numbers"""
        first = grid_sizes(self.cells, self.width, self.height, self.main_size, [c.span for c in self.cells])
        size = max(MIN_FONT_PX, min(self.main_size, first[0][0] / 45, first[0][1] / 22))
        min_column_width = size * 16
        plan = None
        for _ in range(12):
            self.numbers_shown = {}
            plan, columns, column_width = self.stacked(size, min_column_width)
            if self.kind != "chart" or all(self.numbers_shown.values()):
                break
            if size > MIN_FONT_PX + 0.01:
                size = max(MIN_FONT_PX, size * 0.9)
                min_column_width = size * 16
            elif columns > 1:
                min_column_width = column_width + 1
            else:
                break
        return plan

    def stacked(self, size: float, min_column_width: float) -> tuple[Plan, int, float]:
        """Every chart first with its own scale (what it needs), then all on the largest common scale that fits"""
        cells = self.cells
        first = grid_sizes(cells, self.width, self.height, size, [1] * len(cells))
        drawn = [self.render(i, (0, 0, *first[i]), {}, size) for i in range(len(cells))]
        needs = [d.last_scale if d else None for d in drawn]
        name_and_line = size * NAME_LINES + 1
        min_chart = max(60, size * 6)

        def fixed_of(i):
            return needs[i]["fixed_px"] if needs[i] else size * 4

        def units_of(i):
            return needs[i]["units"] if needs[i] else 0

        largest = max([0] + [units_of(i) for i, c in enumerate(cells) if needs[i] and not c.total])

        def own_scale(i):
            return cells[i].total and units_of(i) > 3 * largest

        if self.chart.settings.multiples_arrangement == "grid":
            return self.grid(size, needs, first, name_and_line, min_chart, own_scale)
        available = self.height - 1 - len(cells)
        plan = Plan(size)
        stacks: list[list[int]] = [[]]
        for _ in range(4):
            stacks, f = pack_stacks([{"fixed": fixed_of(i) + name_and_line, "units": units_of(i), "full": own_scale(i)} for i in range(len(cells))],
                                    self.width - 1, available, 0.6, min_column_width)
            items = [[(i, available if own_scale(i) else max(fixed_of(i) + units_of(i) * f, min_chart) + name_and_line, cells[i].grey)
                      for i in stack] for stack in stacks]
            plan = Plan(size)
            plan.cells, plan.frame = layout_stacks(items, self.x, self.y, self.width, self.height, size)
            too_low = False
            for i, cell in plan.cells.items():
                if own_scale(i):
                    continue
                plan.extras[i] = {"scale_factor": f}
                d = self.render(i, cell.host, plan.extras[i], size)
                if d and d.last_scale and self.scale_of(d.last_scale) < f * 0.999:
                    needs[i] = d.last_scale
                    too_low = True
            if not too_low:
                break
        for i in plan.cells:
            if own_scale(i):
                self.scaled_total(i, plan, stacks, needs, size)
        columns = len(stacks)
        return plan, columns, math.floor((self.width - 1) / max(1, columns))

    def grid(self, size, needs, first, name_and_line, min_chart, own_scale) -> tuple[Plan, int, float]:
        """
        Rows of charts of one height, so the 0-lines of a row lie at one height (each chart of a row gets the lowest value of
        the row as its bottom). The rows chosen, or the fewest rows with at most 4 columns; the total or the average is the
        last column, over all rows (then at most 3 charts per row).
        """
        cells = self.cells
        normal = [i for i, c in enumerate(cells) if not c.grey]
        grey = next((i for i, c in enumerate(cells) if c.grey), -1)
        n = max(1, len(normal))
        wanted = self.chart.settings.multiples_rows
        per_row = 3 if grey >= 0 else 4
        rows = min(wanted, n) if wanted > 0 else 1
        if wanted == 0:
            while math.ceil(n / rows) > per_row:
                rows += 1
        columns = math.ceil(n / rows)

        def row_of(k):
            return k // columns

        row_min = [0.0] * rows
        for k, i in enumerate(normal):
            row_min[row_of(k)] = min(row_min[row_of(k)], needs[i]["bottom_min"] if needs[i] else 0)
        grid_needs = list(needs)
        for k, i in enumerate(normal):
            d = self.render(i, (0, 0, *first[i]), {"bottom_min": row_min[row_of(k)]}, size)
            grid_needs[i] = d.last_scale if d else None

        def fixed_of(i):
            return grid_needs[i]["fixed_px"] if grid_needs[i] else size * 4

        def units_of(i):
            return grid_needs[i]["units"] if grid_needs[i] else 0

        def row_height(r, f):
            return max([min_chart] + [fixed_of(i) + units_of(i) * f for k, i in enumerate(normal) if row_of(k) == r]) + name_and_line

        def total(f):
            return sum(row_height(r, f) for r in range(rows))

        available = self.height - 1 - rows - 1
        plan = Plan(size)
        stacks: list[list[int]] = []
        grey_own = False
        for _ in range(4):
            low, high = 0.0, 1e-9
            for _ in range(200):
                if total(high) > available:
                    break
                low, high = high, high * 2
            for _ in range(50):
                middle = (low + high) / 2
                if total(middle) <= available:
                    low = middle
                else:
                    high = middle
            f = low
            heights = [row_height(r, f) for r in range(rows)]
            all_rows = sum(heights)
            grey_own = grey >= 0 and (own_scale(grey) or fixed_of(grey) + units_of(grey) * f + name_and_line > all_rows + 0.5)
            items = [[(i, heights[row_of(k)], False) for k, i in enumerate(normal) if k % columns == c] for c in range(columns)]
            if grey >= 0:
                items.append([(grey, all_rows, True)])
            stacks = [[i for i, _, _ in stack] for stack in items]
            plan = Plan(size)
            plan.cells, plan.frame = layout_stacks(items, self.x, self.y, self.width, self.height, size)
            too_low = False
            checks = [(i, {"scale_factor": f, "bottom_min": row_min[row_of(k)]}) for k, i in enumerate(normal)]
            if grey >= 0 and not grey_own:
                checks.append((grey, {"scale_factor": f}))
            for i, extra in checks:
                cell = plan.cells.get(i)
                plan.extras[i] = extra
                d = self.render(i, cell.host, extra, size) if cell else None
                if d and d.last_scale and self.scale_of(d.last_scale) < f * 0.999:
                    grid_needs[i] = d.last_scale
                    too_low = True
            if not too_low:
                break
        if grey >= 0 and grey in plan.cells and grey_own:
            self.scaled_total(grey, plan, stacks, grid_needs, size)
        return plan, 1, math.floor((self.width - 1) / max(1, len(stacks)))

    def scaled_total(self, i: int, plan: Plan, stacks: list[list[int]], needs: list, size: float) -> None:
        """
        The total with its own scale and the IBCS scaling indicator: the height of a value of the other charts. When the
        chart directly left of the total has its value axis at the same height, the indicator is the value of its last
        column and a line runs from the top of that column to the indicator; else it is the largest value of the others.
        """
        cell = plan.cells[i]
        own = self.render(i, cell.host, {}, size)
        plan.extras[i] = {}
        # The percentages have no scaling indicator
        if own is None or self.kind == "percent" or own.geometry is None:
            return
        own_zero = cell.host[1] + own.geometry["zero_y"]
        place = next((k for k, stack in enumerate(stacks) if i in stack), -1)
        neighbour, top = None, None
        if place > 0:
            for k in stacks[place - 1]:
                other = plan.cells.get(k)
                d = self.render(k, other.host, plan.extras.get(k, {}), size) if other else None
                if d and d.geometry and abs(other.host[1] + d.geometry["zero_y"] - own_zero) < 1.5 and d.geometry["last_top"]:
                    neighbour, top = k, d.geometry["last_top"]
                    break
        if neighbour is not None:
            plan.extras[i] = {"scaling_indicator": top[2]}
            d = self.render(i, cell.host, plan.extras[i], size)
            if d and d.geometry and "indicator_y" in d.geometry:
                other = plan.cells[neighbour]
                plan.indicator_line = (other.host[0] + top[0], other.host[1] + top[1],
                                       cell.host[0] + d.geometry["indicator_left"], cell.host[1] + d.geometry["indicator_y"])
            return
        largest = max([0] + [n["value_max"] for k, n in enumerate(needs) if n and not self.cells[k].total])
        plan.extras[i] = {"scaling_indicator": largest} if largest > 0 else {}

    # ---- drawing ----

    def draw(self) -> None:
        plan = self.plan()
        c = self.canvas
        size = plan.size
        for i, cell in plan.cells.items():
            if cell.grey:
                c.rect(cell.x, cell.y, cell.width, cell.height, fill=GREY_CELL, z=0)
            # Each cell draws its right and bottom line, the frame the outer ones
            c.line(cell.x + cell.width - 0.5, cell.y, cell.x + cell.width - 0.5, cell.y + cell.height, GRID_LINE, 1, z=7)
            c.line(cell.x, cell.y + cell.height - 0.5, cell.x + cell.width, cell.y + cell.height - 0.5, GRID_LINE, 1, z=7)
            self.draw_name(i, cell, size)
            if self.cells[i].message:
                self.draw_message(self.cells[i].message, cell)
            else:
                c.group = i
                self.render(i, cell.host, plan.extras.get(i, {}), size, canvas=c)
                c.group = None
        if plan.frame:
            x, y, w, h = plan.frame
            c.rect(x + 0.5, y + 0.5, w - 1, h - 1, stroke=GRID_LINE, line=1, z=7)
        if plan.indicator_line:
            c.line(*plan.indicator_line, SELECTED, 1.5, z=1)

    def draw_name(self, i: int, cell: Cell, size: float) -> None:
        """The name at the top left (4 px in), with the totals after it; cut off with "…" when it does not fit"""
        c = self.canvas
        pieces = self.chart.cell_header(self.cells[i]) if self.kind in ("values", "combined") else [("text", self.cells[i].shown_name)]
        ascent, descent = c.ascent_descent(size)
        baseline = cell.y + (cell.name_height - (ascent + descent)) / 2 + ascent
        available = cell.width - 1 - 8
        box = size * SWATCH

        def width_of(piece):
            return box if piece[0] == "swatch" else c.measure(piece[1], size)

        if sum(width_of(p) for p in pieces) > available:
            ellipsis = c.measure("\u2026", size)
            used, kept = 0.0, []
            for piece in pieces:
                if used + width_of(piece) + ellipsis <= available:
                    kept.append(piece)
                    used += width_of(piece)
                    continue
                if piece[0] == "text":
                    text = piece[1]
                    while text and used + c.measure(text, size) + ellipsis > available:
                        text = text[:-1]
                    if text:
                        kept.append(("text", text))
                kept.append(("text", "\u2026"))
                break
            pieces = kept
        x = cell.x + 4
        for kind, value in pieces:
            if kind == "swatch":
                swatch(c, x, baseline - box, box, value, html=True, positive_is_good=self.chart.settings.positive_is_good)
                x += box
            else:
                c.text(x, baseline, value, size, TEXT)
                x += c.measure(value, size)

    def draw_message(self, message: str, cell: Cell) -> None:
        """Why the total or the average cannot be shown, in its place (bold, as the error of a chart)"""
        from ._render import draw_lines, wrap
        hx, hy, w, _ = cell.host
        lines = wrap(self.canvas, [(message, True)], w - 16, self.main_size)
        draw_lines(self.canvas, lines, hx + 8, hy + 12, self.main_size, 1.4 * self.main_size)


def draw_multiples(chart, canvas: Canvas, x: float, y: float, width: float, height: float, size: float) -> None:
    Multiples(chart, canvas, x, y, width, height, size).draw()
