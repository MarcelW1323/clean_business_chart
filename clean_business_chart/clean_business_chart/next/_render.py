"""
The picture of a chart, laid out as the Power BI visual lays out its parts: the title at the top (with the CBC logo of
the example on the right), the chart in the middle, the footnote and the notes under it, an error in place of the
chart, and "Example" over the example. Sizes in layout pixels (see _canvas).
"""

from __future__ import annotations

import math
import re

from ._canvas import Canvas
from ._version import RELEASE_DATE

TEXT = "#000000"
BACKGROUND = "#FFFFFF"
INSET = 8           # the margin around the visual (as around the previews)
NAV = 18            # the room of the arrows between the views, left and right
LINE_HEIGHT = 1.3   # of the title and the footnote
MIN_FONT_PX = 8     # 6 points


def font_size(width: float, height: float, points: float | None = None) -> float:
    """
    Automatic: about 1/80 of the width, a little limited by the height. Fixed: the size in points (as pixels of the layout),
    but smaller when it does not fit the width. Never below 6 points.
    """
    wanted = min(points * 4 / 3, width / 40) if points else min(width / 80, height / 22)
    return max(MIN_FONT_PX, wanted)


def wrap(canvas: Canvas, parts: list[tuple[str, bool]], width: float, size: float) -> list[list[tuple[str, bool]]]:
    """Text parts (text, bold) in lines of at most `width`, broken at spaces, as the browser wraps a line"""
    words: list[tuple[str, bool]] = []
    for text, bold in parts:
        words += [(piece, bold) for piece in re.findall(r"\S+\s*|\s+", text)]
    lines: list[list[tuple[str, bool]]] = [[]]
    used = 0.0
    for word, bold in words:
        weight = "semibold" if bold else "normal"
        w = canvas.measure(word.rstrip(), size, weight)
        if lines[-1] and used + w > width:
            lines.append([])
            used = 0
        lines[-1].append((word, bold))
        used += canvas.measure(word, size, weight)
    return [line for line in lines if line]


def line_width(canvas: Canvas, parts: list[tuple[str, bool]], size: float) -> float:
    return sum(canvas.measure(text, size, "semibold" if bold else "normal") for text, bold in parts)


def filter_pieces(text: str) -> list[str]:
    """The filter in its elements (split at ",", ";" and " and "), each with its separator in front"""
    tokens = re.split(r"(,\s*|;\s*|\s+(?:and|en|und|et)\s+)", text, flags=re.IGNORECASE)
    if len(tokens) == 1:
        return re.split(r"(?=\s)", text)
    pieces = [tokens[0]] + [tokens[i] + (tokens[i + 1] if i + 1 < len(tokens) else "") for i in range(1, len(tokens), 2)]
    return [p for p in pieces if p]


def title_with_filter(chart, canvas: Canvas, width: float, size: float) -> tuple[list[list[tuple[str, bool]]], bool]:
    """The title; a filter that would make the first line wrap is shortened ("...*"), the whole filter goes to the footnote"""
    lines = chart.title_parts()
    filter_text = (chart.settings.filter_text or "").strip()
    if not lines or not filter_text or line_width(canvas, lines[0], size) <= width:
        return lines, False
    pieces = filter_pieces(filter_text)
    if len(pieces) < 2:
        return lines, False
    for k in range(len(pieces) - 1, 0, -1):
        lines = chart.title_parts("".join(pieces[:k]).strip() + "*")
        if line_width(canvas, lines[0], size) <= width:
            break
    return lines, True


def draw_lines(canvas: Canvas, lines: list[list[tuple[str, bool]]], x: float, top: float, size: float, line_height: float,
               style: str = "normal", alpha: float = 1) -> float:
    """Lines of text parts from `top`, the baseline in the middle of each line box; returns the bottom"""
    ascent, descent = canvas.ascent_descent(size)
    for line in lines:
        baseline = top + (line_height - (ascent + descent)) / 2 + ascent
        # One text per bold or normal part, so the spaces between the words are those of the font
        runs: list[list] = []
        for text, bold in line:
            if runs and runs[-1][1] == bold:
                runs[-1][0] += text
            else:
                runs.append([text, bold])
        left = x
        for text, bold in runs:
            weight = "semibold" if bold else "normal"
            canvas.text(left, baseline, text.rstrip() if text is runs[-1][0] else text, size, TEXT, weight=weight, style=style, alpha=alpha)
            left += canvas.measure(text, size, weight)
        top += line_height
    return top


def draw_logo(canvas: Canvas, x: float, y: float, width: float) -> None:
    """The CBC logo (three columns in IBCS notation above "CBC") with the release date, in a box of 100 x 116"""
    k = width / 100

    def at(px: float, py: float) -> tuple[float, float]:
        return x + px * k, y + py * k

    def letter_c(lx, ly, w, h, t):
        return [[at(lx + w, ly), at(lx, ly), at(lx, ly + h), at(lx + w, ly + h), at(lx + w, ly + h - t), at(lx + t, ly + h - t),
                 at(lx + t, ly + t), at(lx + w, ly + t)]]

    def letter_b(lx, ly, w, h, t):
        mid = ly + h / 2
        n = t * 0.6
        outer = [at(lx, ly), at(lx + w - n, ly), at(lx + w, ly + n), at(lx + w, mid - n / 2), at(lx + w - n / 2, mid),
                 at(lx + w, mid + n / 2), at(lx + w, ly + h - n), at(lx + w - n, ly + h), at(lx, ly + h)]
        top = [at(lx + t, ly + t), at(lx + w - t, ly + t), at(lx + w - t, mid - t / 2), at(lx + t, mid - t / 2)]
        bottom = [at(lx + t, mid + t / 2), at(lx + w - t, mid + t / 2), at(lx + w - t, ly + h - t), at(lx + t, ly + h - t)]
        # The counters the other way round: holes
        return [outer, top[::-1], bottom[::-1]]

    stroke = 3 * k
    canvas.rect(*at(31, 24), 9 * k, 28 * k, fill=BACKGROUND, stroke=TEXT, line=stroke)
    canvas.hatch(*at(45.5, 6), 9 * k, 46 * k, TEXT, spacing=3 * k, width=0.7 * k, background=BACKGROUND)
    canvas.rect(*at(45.5, 6), 9 * k, 46 * k, stroke=TEXT, line=stroke)
    canvas.rect(*at(60, 16), 9 * k, 36 * k, fill=TEXT)
    for polygons in (letter_c(10, 60, 24, 30, 7), letter_b(38, 60, 24, 30, 7), letter_c(66, 60, 24, 30, 7)):
        canvas.path(polygons, TEXT)
    canvas.text(*at(50, 112), RELEASE_DATE, 17 * k, TEXT, anchor="middle", check=False)


def draw_watermark(canvas: Canvas, label: str, x: float, y: float, width: float, height: float) -> None:
    """"Example" diagonally over the whole visual"""
    angle = math.degrees(math.atan2(height, width))
    diagonal = math.hypot(width, height)
    size = max(12, min(diagonal * 0.7 / (len(label) * 0.6), height * 0.5))
    canvas.text(x + width / 2, y + height / 2, label, size, TEXT, anchor="middle", baseline="middle", weight="bold",
                alpha=0.12, rotation=angle, z=50, check=False)


def render(chart, canvas: Canvas, size: float | None = None) -> list[str]:
    """
    Draws the chart on the canvas (the text in this size, else the size that goes with the canvas); returns the problems found
    (overlapping texts). The table view notes in canvas.overflow how much higher the canvas must be for all of its tables.
    """
    width = canvas.width - 2 * INSET
    height = canvas.height - 2 * INSET
    size = size or font_size(width, height, chart.settings.numbers_text_fontsize)
    left = INSET + NAV
    main_width = width - 2 * NAV

    # The header: the title, and the logo of the example on the right
    logo_width = round(size * 4.6) if chart.example else 0
    title_width = main_width - (logo_width + 4 + 8 if logo_width else 0)
    show_title = not chart._no_title() and height >= 140
    title_lines, shortened = title_with_filter(chart, canvas, title_width, size) if show_title else ([], False)
    wrapped_title = [piece for line in title_lines for piece in wrap(canvas, line, title_width, size)]
    title_height = (len(wrapped_title) * LINE_HEIGHT * size + 4) if wrapped_title else 0
    header_height = max(title_height, logo_width * 1.16) if (wrapped_title or logo_width) else 0

    # The footer: the footnote (and a shortened filter in full), then the notes in italics
    foot_size = round(size * 0.85) if chart.settings.footnote_size == "smaller" else size
    footnote = [piece for text in chart.footnote_lines(shortened) for piece in wrap(canvas, [(text, False)], main_width, foot_size)]
    notes = [piece for piece in wrap(canvas, [(" ".join(chart.notes), False)], main_width, size)] if chart.notes else []
    ascent, descent = canvas.ascent_descent(size)
    note_line = ascent + descent
    footer_height = 2 + len(footnote) * LINE_HEIGHT * foot_size + (len(notes) * note_line + 2 if notes else 0)

    body_top = INSET + header_height
    body_height = max(0.0, height - header_height - footer_height)
    content_left = 0.0
    if chart.message:
        # An error in place of the chart: bold, with some room around it
        message = wrap(canvas, [(chart.message, True)], main_width - 16, size)
        draw_lines(canvas, message, left + 8, body_top + 12, size, 1.4 * size)
    elif chart.view == "table":
        # The table and the title start at the text of the first column (the cell padding of the visual)
        from ._draw_table import TEXT_LEFT, draw_tables
        bottom = draw_tables(chart, canvas, left, body_top, main_width, size)
        canvas.overflow = max(0.0, bottom - (body_top + body_height))
        content_left = TEXT_LEFT
    else:
        from ._draw_column import draw_body
        content_left = draw_body(chart, canvas, left, body_top, main_width, body_height, size)

    draw_lines(canvas, wrapped_title, left + content_left, INSET, size, LINE_HEIGHT * size)
    if logo_width:
        draw_logo(canvas, INSET + width - NAV - 4 - logo_width, INSET, logo_width)
    footer_top = body_top + body_height + 2
    bottom = draw_lines(canvas, footnote, left + content_left, footer_top, foot_size, LINE_HEIGHT * foot_size)
    draw_lines(canvas, notes, left + content_left, bottom, size, note_line, style="italic", alpha=0.8)
    if chart.example:
        draw_watermark(canvas, chart._text("Example_Watermark"), INSET, INSET, width, height)
    return canvas.overlapping_texts()
