"""
A drawing surface in layout pixels, as the visuals draw in the browser: x to the right, y downwards, texts on their
baseline. The layout is made at a width of 1280 layout pixels (the page of a Power BI report) and the picture is made
at the resolution that is asked for: everything is scaled, so every resolution looks the same, only sharper. A line is
never thinner than one real pixel.
"""

from __future__ import annotations

import functools
from contextlib import contextmanager
from dataclasses import dataclass

from matplotlib import patheffects
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.patches import Ellipse, PathPatch, Rectangle
from matplotlib.path import Path

LAYOUT_WIDTH = 1280
DPI = 100
FONTS = ("Segoe UI", "Arial", "Liberation Sans", "DejaVu Sans")
MIN_RESOLUTION = (800, 450)
MAX_RESOLUTION = (7680, 4320)
# The height of the box the browser gives a text (getBBox: the whole line of the font), above and below the baseline,
# in sizes: the font of the Power BI previews (Nimbus Sans; Segoe UI in Power BI is about as high). The visual leaves out
# some numbers where they touch another text by these boxes; with them, Python leaves out the same numbers.
BROWSER_ASCENT = 1.075
BROWSER_DESCENT = 0.299
BACKGROUND_COLOR = "#FFFFFF"


@functools.cache
def font_family() -> str:
    """The first of the fonts that is on this computer"""
    for name in FONTS:
        try:
            findfont(FontProperties(family=name), fallback_to_default=False)
            return name
        except ValueError:
            continue
    return "DejaVu Sans"


@functools.cache
def _font_metrics(family: str, weight: str) -> tuple[float, float]:
    """Ascent and descent of the font, as parts of the font size"""
    from matplotlib.ft2font import FT2Font
    font = FT2Font(findfont(FontProperties(family=family, weight=weight)))
    return font.ascender / font.units_per_EM, -font.descender / font.units_per_EM


@dataclass
class TextBox:
    """Where a text was drawn (layout pixels), for the check on overlapping texts"""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    # Top and bottom of the whole line of the font (ascent and descent), the box the browser gives a text (getBBox)
    top: float = 0
    bottom: float = 0


class Canvas:
    """One picture: `width` x `height` layout pixels, drawn `scale` times as large"""

    def __init__(self, width: float, height: float, scale: float):
        self.width = width
        self.height = height
        self.scale = scale
        self.family = font_family()
        self.figure = Figure(figsize=(width * scale / DPI, height * scale / DPI), dpi=DPI)
        self.figure.patch.set_facecolor("white")
        self._renderer = FigureCanvasAgg(self.figure).get_renderer()
        self.ax = self.figure.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(height, 0)
        self.ax.set_axis_off()
        self.texts: list[TextBox] = []
        # Every text per chart (the chart's group: "chart", or the number of a small multiple), as the visual has it in
        # its svg; the texts around the charts (title, footnote, names) have no group
        self.group: object = None
        self.written: dict[object, list[str]] = {}
        self._order = 0
        # The leftmost x of what is drawn since mark_left() (the title lines up with the chart)
        self.left_edge = float("inf")
        # Everything drawn is this much transparent (e.g. the realized months once more in a second waterfall)
        self.opacity = 1.0
        # The table view: the texts of every table drawn, row by row; how much more height the tables need
        self.tables: list[list[list[str]]] = []
        self.overflow = 0.0

    @classmethod
    def for_resolution(cls, resolution: tuple[int, int]) -> Canvas:
        """The layout at 1280 wide (the height in the same proportion), drawn at the resolution asked for"""
        width, height = resolution
        if not (MIN_RESOLUTION[0] <= width <= MAX_RESOLUTION[0] and MIN_RESOLUTION[1] <= height <= MAX_RESOLUTION[1]):
            raise ValueError(f"resolution {width}x{height}: the width must be {MIN_RESOLUTION[0]} to {MAX_RESOLUTION[0]} and the height "
                             f"{MIN_RESOLUTION[1]} to {MAX_RESOLUTION[1]} pixels")
        scale = width / LAYOUT_WIDTH
        return cls(LAYOUT_WIDTH, height / scale, scale)

    # ---- sizes ----

    def points(self, layout_pixels: float) -> float:
        """A size in layout pixels as matplotlib points"""
        return layout_pixels * self.scale * 72 / DPI

    def line_points(self, layout_pixels: float) -> float:
        """A line width in points, never thinner than one real pixel"""
        return max(layout_pixels * self.scale, 1.0) * 72 / DPI

    def weight(self, weight: str) -> str:
        """Semibold (as the title of the visual) where the font has it, else bold"""
        return weight if weight != "semibold" or self.family == "Segoe UI" else "bold"

    def font(self, size: float, weight: str = "normal", style: str = "normal") -> FontProperties:
        return FontProperties(family=self.family, size=self.points(size), weight=self.weight(weight), style=style)

    def measure(self, text: str, size: float, weight: str = "normal") -> float:
        """The width of a text in layout pixels, as it is drawn at this resolution (small texts are hinted a little wider)"""
        return _measure(self._renderer, self.family, self.weight(weight), text, self.points(size)) / self.scale

    def ascent_descent(self, size: float, weight: str = "normal") -> tuple[float, float]:
        ascent, descent = _font_metrics(self.family, self.weight(weight))
        return ascent * size, descent * size

    def _z(self, z: float | None) -> float:
        """Later drawn things come on top, as in the browser"""
        self._order += 1
        return (z or 0) + self._order * 1e-6

    # ---- shapes ----

    def mark_left(self) -> None:
        self.left_edge = float("inf")

    def rect(self, x: float, y: float, w: float, h: float, fill: str | None = None, stroke: str | None = None,
             line: float = 1, alpha: float = 1, z: float | None = None, clip: Rectangle | None = None, dash: str | None = None) -> Rectangle:
        self.left_edge = min(self.left_edge, x - (line / 2 if stroke else 0))
        patch = Rectangle((x, y), w, h, facecolor=fill or "none", edgecolor=stroke or "none",
                          linewidth=self.line_points(line) if stroke else 0, alpha=alpha * self.opacity, zorder=self._z(z), joinstyle="miter")
        if dash:
            on, off = (float(v) for v in dash.split(","))
            patch.set_linestyle((0, (on / line, off / line)))
        self.ax.add_patch(patch)
        if clip is not None:
            patch.set_clip_path(clip)
        return patch

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1, alpha: float = 1,
             z: float | None = None, dash: tuple[float, float] | None = None) -> None:
        self.left_edge = min(self.left_edge, x1, x2)
        (artist,) = self.ax.plot([x1, x2], [y1, y2], color=color, linewidth=self.line_points(width), alpha=alpha * self.opacity,
                                 zorder=self._z(z), solid_capstyle="butt", dash_capstyle="butt")
        if dash:
            artist.set_dashes([d * self.scale * 72 / DPI / self.line_points(width) for d in dash])

    def hatch(self, x: float, y: float, w: float, h: float, color: str, spacing: float, width: float, background: str | None = None,
              z: float | None = None) -> None:
        """Diagonal lines (from bottom left to top right) in a rectangle, as the IBCS notation of a forecast"""
        clip = self.rect(x, y, w, h, fill=background, z=z)
        step = spacing * 2 ** 0.5
        start = -h
        k = 0
        while start + k * step < w + h:
            x0 = x + start + k * step
            (artist,) = self.ax.plot([x0, x0 + h], [y + h, y], color=color, linewidth=self.line_points(width), zorder=self._z(z),
                                     solid_capstyle="butt", alpha=self.opacity)
            artist.set_clip_path(clip)
            k += 1

    def circle(self, cx: float, cy: float, d: float, fill: str | None = None, stroke: str | None = None, line: float = 1,
               z: float | None = None, hatch: tuple[str, float, float] | None = None) -> None:
        """A circle of diameter d; hatched: diagonal lines (color, spacing, width) inside it"""
        patch = Ellipse((cx, cy), d, d, facecolor=fill or "none", edgecolor=stroke or "none", linewidth=self.line_points(line) if stroke else 0,
                        alpha=self.opacity, zorder=self._z(z))
        self.ax.add_patch(patch)
        if hatch:
            color, spacing, width = hatch
            step = spacing * 2 ** 0.5
            x, y = cx - d / 2, cy - d / 2
            k = 0
            while -d + k * step < 2 * d:
                x0 = x - d + k * step
                (artist,) = self.ax.plot([x0, x0 + d], [y + d, y], color=color, linewidth=self.line_points(width), zorder=self._z(z),
                                         solid_capstyle="butt", alpha=self.opacity)
                artist.set_clip_path(patch)
                k += 1

    def path(self, polygons: list[list[tuple[float, float]]], fill: str, z: float | None = None, stroke: str | None = None,
             line: float = 1) -> None:
        """Filled polygons (with an edge in the stroke color); a polygon inside another one is a hole (when drawn the other way round)"""
        vertices, codes = [], []
        for polygon in polygons:
            vertices += [*polygon, polygon[0]]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(polygon) - 1) + [Path.CLOSEPOLY]
        self.ax.add_patch(PathPatch(Path(vertices, codes), facecolor=fill, edgecolor=stroke or "none", linewidth=self.line_points(line) if stroke else 0,
                                    joinstyle="miter", alpha=self.opacity, zorder=self._z(z)))

    def ellipse_around(self, box: TextBox, color: str) -> None:
        """A blue ellipse around a drawn text (annotation), as the visual draws it around the box of the text"""
        h = box.bottom - box.top
        self.circle_xy((box.x0 + box.x1) / 2, (box.top + box.bottom) / 2, (box.x1 - box.x0) / 2 + h * 0.45, h * 0.6, None, color, 1.5, z=8)

    def circle_xy(self, cx: float, cy: float, rx: float, ry: float, fill: str | None, stroke: str | None, line: float = 1,
                  z: float | None = None) -> None:
        """An ellipse with radii rx and ry"""
        self.ax.add_patch(Ellipse((cx, cy), 2 * rx, 2 * ry, facecolor=fill or "none", edgecolor=stroke or "none",
                                  linewidth=self.line_points(line) if stroke else 0, alpha=self.opacity, zorder=self._z(z)))

    def marker(self, x: float, y: float, n: int, size: float, color: str, open_: bool = False) -> None:
        """A numbered marker: a blue dot with a white number, or open: a white dot in a blue circle with a blue number"""
        radius = size * 0.75
        self.circle_xy(x, y, radius, radius, BACKGROUND_COLOR if open_ else color, color if open_ else None, 1.5, z=9)
        self.text(x, y, str(n), size * 0.95, color if open_ else BACKGROUND_COLOR, "middle", "central", weight="bold", z=9, check=False)

    # ---- texts ----

    def baseline_of(self, y: float, size: float, baseline: str, weight: str = "normal") -> float:
        """The alphabetic baseline for a y with the baseline of SVG: "middle" is half the x-height above it, "hanging" 80% of the ascent"""
        if baseline == "middle":
            return y + 0.26 * size
        if baseline == "hanging":
            return y + 0.8 * self.ascent_descent(size, weight)[0]
        if baseline == "central":
            # The middle of the em box of the font
            ascent, descent = self.ascent_descent(size, weight)
            return y + (ascent - descent) / 2
        return y

    def text_box(self, x: float, y: float, text: str, size: float, anchor: str = "start", baseline: str = "alphabetic",
                 weight: str = "normal") -> TextBox:
        """The box of the characters of a text (capitals and digits are 0.72 of the size high)"""
        width = self.measure(text, size, weight)
        base = self.baseline_of(y, size, baseline, weight)
        left = x - {"start": 0, "middle": width / 2, "end": width}[anchor]
        return TextBox(text, left, base - 0.72 * size, left + width, base + 0.21 * size,
                       base - BROWSER_ASCENT * size, base + BROWSER_DESCENT * size)

    def text(self, x: float, y: float, text: str, size: float, color: str = "black", anchor: str = "start",
             baseline: str = "alphabetic", weight: str = "normal", style: str = "normal", alpha: float = 1,
             rotation: float = 0, z: float | None = None, check: bool = True, halo: float = 0, halo_width: float = 5,
             solid: bool | None = None) -> float:
        """
        A text with its start, middle or end at x and its baseline at y (alphabetic, or as SVG: "middle", "hanging"); a
        halo is a white edge (halo_width pixels, this opacity) that keeps it readable over lines and columns. Returns its width.
        """
        if not text:
            return 0
        ha = {"start": "left", "middle": "center", "end": "right"}[anchor]
        base = y if rotation else self.baseline_of(y, size, baseline, weight)
        va = "center_baseline" if rotation else "baseline"
        layer = z if z is not None else 5
        if halo:
            # The white edge as a text of its own under the text (a text with an effect is drawn as shapes: heavier); as in
            # the browser it covers the texts drawn before it
            edge = self.ax.text(x, base, text, fontproperties=self.font(size, weight, style), color="white", ha=ha, va=va,
                                alpha=halo * self.opacity, rotation=rotation, rotation_mode="anchor", zorder=self._z(layer))
            edge.set_path_effects([patheffects.withStroke(linewidth=self.points(halo_width), foreground="white")])
        self.ax.text(x, base, text, fontproperties=self.font(size, weight, style), color=color, ha=ha, va=va, alpha=alpha * self.opacity,
                     rotation=rotation, rotation_mode="anchor", zorder=self._z(layer))
        if self.group is not None:
            self.written.setdefault(self.group, []).append(text)
        box = self.text_box(x, y, text, size, anchor, baseline, weight)
        if rotation == 0:
            self.left_edge = min(self.left_edge, box.x0)
        # A see-through text (e.g. the watermark) is no obstacle for other texts, unless it is meant to be one (solid)
        if check and rotation == 0 and (alpha > 0.5 if solid is None else solid):
            self.texts.append(box)
        return box.x1 - box.x0

    @contextmanager
    def one_text(self):
        """Texts drawn as pieces (more lines) that the visual draws as one text with parts (svg tspans): one text per chart"""
        written = self.written.setdefault(self.group, [])
        start = len(written)
        yield
        if len(written) > start:
            written[start:] = ["".join(written[start:])]
        if self.group is None:
            self.written.pop(None, None)

    def is_free(self, box: TextBox, left: float, top: float, right: float, bottom: float) -> bool:
        """
        A text inside an area and at least 1 pixel away from every text drawn so far, as the visual checks it (keepIfFree): with
        the boxes of the browser, as high as the whole line of the font
        """
        inside = box.x0 >= left and box.x1 <= right and box.top >= top and box.bottom <= bottom
        return inside and not any(o.x0 < box.x1 + 1 and box.x0 < o.x1 + 1 and o.top < box.bottom + 1 and box.top < o.bottom + 1
                                  for o in self.texts)

    def overlapping_texts(self) -> list[str]:
        """Pairs of texts that overlap clearly (more than a sliver), as a check of the drawing"""
        found = []
        for i, a in enumerate(self.texts):
            for b in self.texts[i + 1:]:
                w = min(a.x1, b.x1) - max(a.x0, b.x0)
                h = min(a.y1, b.y1) - max(a.y0, b.y0)
                if w > 0.5 and h > 0.5:
                    found.append(f"Texts overlap: {a.text!r} and {b.text!r}")
        return found

    def save(self, target, format: str | None = None) -> None:
        self.figure.savefig(target, dpi=DPI, format=format, facecolor="white")

    def dry(self) -> DryCanvas:
        """A canvas of the same size that measures but draws nothing (a chart drawn once to learn the room it needs)"""
        return DryCanvas(self)


class DryCanvas(Canvas):
    """Measures as its canvas does, draws nothing: the small multiples first lay out every chart, then draw it"""

    def __init__(self, canvas: Canvas):
        self.width, self.height, self.scale = canvas.width, canvas.height, canvas.scale
        self.family = canvas.family
        self._renderer = canvas._renderer
        self.texts = []
        self.group = None
        self.written = {}
        self._order = 0
        self.left_edge = float("inf")
        self.opacity = 1.0
        self.tables = []
        self.overflow = 0.0

    def rect(self, x, y, w, h, fill=None, stroke=None, line=1, alpha=1, z=None, clip=None, dash=None):
        return None

    def line(self, *args, **kwargs) -> None:
        return None

    def hatch(self, *args, **kwargs) -> None:
        return None

    def path(self, *args, **kwargs) -> None:
        return None

    def circle(self, *args, **kwargs) -> None:
        return None

    def circle_xy(self, *args, **kwargs) -> None:
        return None

    def text(self, x, y, text, size, color="black", anchor="start", baseline="alphabetic", weight="normal", style="normal", alpha=1,
             rotation=0, z=None, check=True, halo=0, halo_width=5, solid=None) -> float:
        if not text:
            return 0
        box = self.text_box(x, y, text, size, anchor, baseline, weight)
        if check and rotation == 0 and (alpha > 0.5 if solid is None else solid):
            self.texts.append(box)
        return box.x1 - box.x0

    def save(self, target, format=None) -> None:
        raise TypeError("a dry canvas has no picture")


@functools.lru_cache(maxsize=50000)
def _measure(renderer, family: str, weight: str, text: str, points: float) -> float:
    """The width in real pixels; between two bars, so spaces at the start or the end count too"""
    prop = FontProperties(family=family, weight=weight, size=points)
    with_bars, _, _ = renderer.get_text_width_height_descent(f"|{text}|", prop, ismath=False)
    bars, _, _ = renderer.get_text_width_height_descent("||", prop, ismath=False)
    return with_bars - bars
