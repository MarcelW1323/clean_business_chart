"""
The variance charts above the main chart of the column chart, as the Power BI visual draws them (chartView.ts): the
waterfall of the variances with the context (ΔPY, on the scale of the main chart) and the pins of the variances in
percent with the comparison (ΔPL%) and with the context (ΔPY%), outliers shortened. From top to bottom: context %,
main %, context absolute, the main chart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

PANEL_KEYS = ("context_absolute", "main_percent", "context_percent")


@dataclass
class Bands:
    """Where the variance charts are (top, bottom in pixels of the chart) and what the main chart keeps"""

    panels: dict[str, tuple[float, float]]
    main_top: float
    percent_share: float
    context_range: float


def outlier_cap(values: list[float]) -> float | None:
    """
    Percentages that make the rest look small: more than 2.5 times the median of the absolute values. The length to
    shorten them to (a little longer than the largest normal value), or None when there are no outliers. Percentages
    shown as 0 (less than half a percent) do not count.
    """
    sizes = sorted(abs(v) for v in values if abs(v) >= 0.5)
    if len(sizes) < 3:
        return None
    middle = len(sizes) // 2
    median = sizes[middle] if len(sizes) % 2 == 1 else (sizes[middle - 1] + sizes[middle]) / 2
    if median == 0:
        return None
    normal = [v for v in sizes if v <= 2.5 * median]
    if len(normal) == len(sizes):
        return None
    return max(normal) * 1.25


def capped(values: list[float], cap: float | None) -> list[float]:
    """The values with the outliers shortened to the cap"""
    if cap is None:
        return list(values)
    return [(1 if v > 0 else -1 if v < 0 else 0) * min(abs(v), cap) for v in values]


def context_steps(model) -> list[tuple]:
    """The waterfall of the variances with the context, cumulated from 0: (month, start, end)"""
    cumulative = 0.0
    steps = []
    for m in model.months:
        if m.context_delta is not None:
            steps.append((m, cumulative, cumulative + m.context_delta))
            cumulative += m.context_delta
    return steps


def panel_rooms(low: float, high: float, size: float, kind: str) -> tuple[float, float]:
    """
    Room above and below the values of a variance chart: for the numbers at the bars or pins, and below every chart at
    least the height of the digit "1" before the chart below it
    """
    label_room = size + 4 if kind == "bars" else size * 1.35 + 3
    digit_gap = math.ceil(size * 0.72)
    return (label_room if high > 0 else size * 0.6), (label_room if low < 0 else 1) + digit_gap


def range_of(values: list[float]) -> tuple[float, float]:
    return min([0.0, *values]), max([0.0, *values])


def panel_scale(band: tuple[float, float], values: list[float], size: float, kind: str):
    """The scale of a variance chart (always with 0): value to y in pixels of the chart"""
    low, high = range_of(values)
    top_room, bottom_room = panel_rooms(low, high, size, kind)
    if high == low:
        high = low + 1
    y0, y1 = band[1] - bottom_room, band[0] + top_room
    return lambda v: y0 + (v - low) / (high - low) * (y1 - y0)


def percents_of(model, context: bool) -> list[float]:
    t = model.totals
    if context:
        if t.context is None:
            return []
        values = [m.context_delta_percent for m in model.months] + [t.context.delta_percent]
    else:
        values = [m.delta_percent for m in model.months] + [t.delta_percent]
    return [v for v in values if v is not None]


def plan_bands(settings, model, plot_height: float, size: float, main_rooms: tuple[float, float], y_min: float, y_max: float,
               caps: dict | None) -> Bands:
    """
    The heights of the variance charts: the percentage charts up to a quarter of the height each (at most 60% together),
    none lower than five times the text size (the context % goes first); the context waterfall on the scale of the main
    chart, which keeps at least 40% of the height
    """
    t = model.totals
    context = t.context
    context_ends = [end for _, _, end in context_steps(model)] + [context.delta] if context else []
    main_percents = percents_of(model, False)
    context_percents = percents_of(model, True)
    panel_range = {
        "context_absolute": range_of(context_ends),
        "main_percent": range_of(capped(main_percents, caps["main"] if caps else outlier_cap(main_percents))),
        "context_percent": range_of(capped(context_percents, caps["context"] if caps else outlier_cap(context_percents))),
    }

    def rooms_of(key):
        return panel_rooms(*panel_range[key], size, "bars" if key == "context_absolute" else "pins")

    monthly_context = context is not None and context.monthly
    wanted = [key for key, on in (("context_absolute", settings.variance_context and monthly_context),
                                  ("main_percent", settings.variance_main_percent),
                                  ("context_percent", settings.variance_context_percent and monthly_context)) if on]

    def percent_keys():
        return [k for k in wanted if k != "context_absolute"]

    def percent_area():
        n = len(percent_keys())
        return 0 if n == 0 else plot_height * min(0.25 * n, 0.6 * n / len(wanted))

    while percent_keys() and percent_area() / len(percent_keys()) < size * 5:
        wanted.remove("context_percent" if "context_percent" in wanted else "main_percent")

    absolute_area = plot_height - percent_area()
    main_range = (y_max - y_min) or 1
    context_height = 0.0
    if "context_absolute" in wanted:
        low, high = panel_range["context_absolute"]
        top_room, bottom_room = rooms_of("context_absolute")
        factor = (absolute_area - main_rooms[0] - main_rooms[1] - top_room - bottom_room) / (main_range + (high - low))
        context_height = (high - low) * factor + top_room + bottom_room
        if absolute_area - context_height < plot_height * 0.4 or factor <= 0:
            wanted.remove("context_absolute")
            context_height = 0.0

    heights = {}
    percents = percent_keys()
    if percents:
        rooms = sum(sum(rooms_of(k)) for k in percents)
        ranges = sum(panel_range[k][1] - panel_range[k][0] for k in percents) or 1
        factor = max(0, (percent_area() - rooms) / ranges)
        for k in percents:
            heights[k] = (panel_range[k][1] - panel_range[k][0]) * factor + sum(rooms_of(k))

    panels = {}
    top = 0.0
    for key in ("context_percent", "main_percent"):
        if key in heights:
            panels[key] = (top, top + heights[key])
            top += heights[key]
    # The absolute part starts below the percentage area, so the percentage charts line up at the top
    top = percent_area()
    if "context_absolute" in wanted:
        panels["context_absolute"] = (top, top + context_height)
        top += context_height
    context_range = panel_range["context_absolute"][1] - panel_range["context_absolute"][0] if "context_absolute" in panels else 0
    return Bands(panels, top, percent_area() / plot_height if plot_height > 0 else 0, context_range)


def outlier_tip_distance(real_length: float, cap_tip: float, others: list[tuple[float, float]]) -> float:
    """
    How far the tip of the triangle of a shortened pin lies from the 0-line: at least as long as the other pins on its
    side with their numbers (others: the outer edges of their squares and numbers); only a little larger than the
    largest of them: just beyond that pin's square
    """
    if not others:
        return cap_tip
    far_square = max(o[0] for o in others)
    far_label = max(o[1] for o in others)
    if real_length < far_label:
        return far_square + 3
    return max(far_label, cap_tip)


def separate_labels(labels: list[dict], box_of, top: float, bottom: float) -> None:
    """
    Numbers of neighbouring pins that would touch: each one that touches the one before it moves further from its pin (up
    above a pin pointing up, else down); without room for that between top and bottom both move apart sideways
    """
    for k in range(1, len(labels)):
        a, b = box_of(labels[k - 1]), box_of(labels[k])
        if not (b[0] < a[2] and a[0] < b[2] and b[1] < a[3] and a[1] < b[3]):
            continue
        shift = -(b[3] - a[1] + 1) if labels[k]["up"] else a[3] - b[1] + 1
        if b[1] + shift >= top and b[3] + shift <= bottom:
            labels[k]["y"] += shift
        else:
            half = (a[2] - b[0]) / 2 + 1
            labels[k - 1]["x"] -= half
            labels[k]["x"] += half


# ---- drawing (d is the ColumnDrawing of the chart) ----

def scenario_axis(d, x1: float, x2: float, at: float, scenario: str) -> None:
    """The axis of a variance chart in the notation of the scenario it is compared with, 4 pixels thick"""
    from ._draw_column import DARK, GREY, scenario_style
    style = scenario_style(scenario, d.plan_fill)
    stroke = GREY if style.stroke == GREY else DARK
    length = max(1, x2 - x1)
    if style.hatch:
        color, spacing, line = style.hatch
        d.c.hatch(d.ox + x1, d.oy + at - 2, length, 4, color, spacing, line, background=style.fill, z=1.5)
        d.rect(x1, at - 2, length, 4, stroke=stroke, line=1, z=1.5)
    else:
        d.rect(x1, at - 2, length, 4, fill=style.fill, stroke=stroke, line=1, z=1.5)


def panel_name(d, x: float, y: float, value: str) -> None:
    """The name of a variance chart right aligned before the months, over the left totals if needed, never off the chart"""
    left = x - max([0] + [d.c.measure(w, d.size) for w in value.split()])
    d.name_text(x - min(0, left), y, value, "end")


def hline(d, x1: float, x2: float, y: float) -> None:
    from ._draw_column import LINE
    d.line(x1, y, x2, y, LINE, 1.5, z=1)


def context_waterfall(d, band, label: str, scenario: str, total: float, show_value_labels: bool, fmt_detail_delta, fmt_total_delta,
                      story_text: str | None = None) -> None:
    """The waterfall of the variances with the context (e.g. ΔPY), its total above the right total"""
    from ._draw_column import WATERFALL_HALO
    model, lay, size = d.model, d.lay, d.size
    cw = lay.column_width
    steps = context_steps(model)
    y = panel_scale(band, [total] + [end for _, _, end in steps], size, "bars")
    zero = y(0)
    previous = None
    for m, start, end in steps:
        x = lay.month_start + (m.index + 0.5) * lay.slot + lay.column_shift - cw / 2
        if previous:
            hline(d, previous[0], x, y(previous[1]))
        d.delta_bar_at(x, cw, y(start), y(end), end - start, m.base_scenario == "FC")
        if show_value_labels:
            up = end >= start
            d.text(x + cw / 2, y(end) - 4 if up else y(end) + 4, fmt_detail_delta(m.context_delta), "middle",
                   "alphabetic" if up else "hanging", halo=WATERFALL_HALO, key=f"context:{m.index + 1}")
        previous = (x + cw, end)

    # The total: a column from 0 to the total variance, hatched when forecast is part of the total
    total_x = lay.right_total - lay.total_bar_width / 2
    if previous:
        hline(d, previous[0], total_x, y(previous[1]))
    d.delta_bar_at(total_x, lay.total_bar_width, zero, y(total), total, any(p.scenario == "FC" for p in model.totals.base_parts))
    d.text(lay.right_total, y(total) - 4 if total >= 0 else y(total) + 4, fmt_total_delta(total), "middle",
           "alphabetic" if total >= 0 else "hanging", key="context:total")

    # The storytelling delta once more, at the same place right of the total as in the main chart
    if d.chart.settings.variance_storydeltas:
        story_x = lay.delta_context
        hline(d, total_x + lay.total_bar_width, story_x + lay.delta_bar_width, zero)
        hline(d, total_x + lay.total_bar_width, story_x + lay.delta_bar_width, y(total))
        # It shares its ellipse, percentage and color with the storytelling variance of the main chart
        d.delta_bar_at(story_x, lay.delta_bar_width, zero, y(total), total, False, d.ann.attention("context"))
        d.text(story_x + lay.delta_bar_width + 4, (zero + y(total)) / 2, story_text or fmt_total_delta(total), "start", "middle",
               key="story:context")

    scenario_axis(d, lay.month_start, lay.month_start + len(model.months) * lay.slot, zero, scenario)
    scenario_axis(d, total_x - 0.225 * lay.unit, total_x + lay.total_bar_width + 0.225 * lay.unit, zero, scenario)
    panel_name(d, lay.month_start - 6, zero, label)


def pin_chart(d, band, label: str, reference: str, percentages: list, total: float | None, show_value_labels: bool, fmt_percent,
              caps: dict | None, key: str) -> None:
    """
    The pins of the variances in percent: a stem in the variance color and a small square in the notation of the month's
    scenario (AC solid, FC hatched, PL outlined); the total on the right. An outlier is shortened: a triangle pointing
    outwards, the number under it, then the stem
    """
    from ._draw_column import BACKGROUND, BAD, DARK, GOOD, scenario_style
    model, lay, size = d.model, d.lay, d.size
    values = [p for p in percentages if p is not None] + ([total] if total is not None else [])
    cap = caps[key] if caps else outlier_cap(values)
    y = panel_scale(band, capped(values, cap), size, "pins")
    zero = y(0)
    stem_width = max(2, lay.column_width * 0.12)
    marker = max(4, min(lay.column_width * 0.3, size * 0.7))
    labels: list[dict] = []

    def stem(x, y1, y2, color):
        top = min(y1, y2)
        d.rect(x - stem_width / 2, top, stem_width, max(1, abs(y1 - y2)), fill=color, z=2)
        d.reach(top)

    name = "delta%" if key == "main" else "context%"

    def pin(x, value, scenario, label_key):
        good = (value >= 0) == d.chart.settings.positive_is_good
        color = GOOD if good else BAD
        if cap is not None and abs(value) > cap:
            inward = 1 if value >= 0 else -1
            tri = max(5, marker * 1.2)
            others = []
            for v in values:
                if (v >= 0) == (value >= 0) and abs(v) <= cap:
                    square = abs(y(v) - zero) + marker / 2
                    others.append((square, square + 3 + (size * 0.75 if show_value_labels else 0)))
            sign = 1 if value > 0 else -1
            tip = zero - inward * outlier_tip_distance(abs(y(value) - zero), abs(y(sign * cap) - zero) + tri, others)
            end = tip + inward * tri
            d.c.path([[(d.ox + x, d.oy + tip), (d.ox + x - tri / 2, d.oy + end), (d.ox + x + tri / 2, d.oy + end)]], color, z=2)
            d.reach(min(tip, end))
            stem_end = end + inward * (size * 1.2 + 4) if show_value_labels else end
            if (stem_end - zero) * inward < 0:
                stem(x, zero, stem_end, color)
            if show_value_labels:
                labels.append({"x": x, "y": end + inward * (size * 0.6 + 2), "text": fmt_percent(value), "baseline": "middle", "up": value >= 0,
                               "key": label_key})
            return
        stem(x, zero, y(value), color)
        style = scenario_style(scenario, d.plan_fill)
        sx, sy = x - marker / 2, y(value) - marker / 2
        if style.hatch:
            hatch_color, spacing, line = style.hatch
            d.c.hatch(d.ox + sx, d.oy + sy, marker, marker, hatch_color, spacing, line, background=BACKGROUND, z=2)
            d.rect(sx, sy, marker, marker, stroke=DARK, line=1.2, z=2)
        else:
            d.rect(sx, sy, marker, marker, fill=style.fill, stroke=DARK, line=1.2, z=2)
        d.reach(sy)
        if show_value_labels:
            up = value >= 0
            labels.append({"x": x, "y": y(value) - marker / 2 - 3 if up else y(value) + marker / 2 + 3, "text": fmt_percent(value),
                           "baseline": "alphabetic" if up else "hanging", "up": up, "key": label_key})

    for i, m in enumerate(model.months):
        p = percentages[i]
        if p is not None and m.base_scenario:
            pin(lay.month_start + (i + 0.5) * lay.slot + lay.column_shift, p, m.base_scenario, f"{name}:{m.index + 1}")
    if total is not None:
        # The total's square: its only scenario, or hatched when forecast is part of it
        parts = [p.scenario for p in model.totals.base_parts]
        pin(lay.right_total, total, parts[0] if len(parts) == 1 else "FC" if "FC" in parts else parts[0] if parts else "AC", f"{name}:total")

    def box_of(label):
        box = d.c.text_box(label["x"], label["y"], label["text"], size, "middle", label["baseline"])
        return box.x0, box.top, box.x1, box.bottom

    separate_labels(labels, box_of, band[0], band[1])
    for label_ in labels:
        d.text(label_["x"], label_["y"], label_["text"], "middle", label_["baseline"], key=label_["key"])

    total_x = lay.right_total - lay.total_bar_width / 2
    scenario_axis(d, lay.month_start, lay.month_start + len(model.months) * lay.slot, zero, reference)
    scenario_axis(d, total_x - 0.225 * lay.unit, total_x + lay.total_bar_width + 0.225 * lay.unit, zero, reference)
    panel_name(d, lay.month_start - 6, zero, label)
