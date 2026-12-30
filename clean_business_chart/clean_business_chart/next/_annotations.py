"""
Storytelling in the picture, as the Power BI visual has it by clicking (annotations.ts, markers.ts): blue ellipses around
numbers, the percentage after a storytelling variance, the attention of a storytelling variance bar (blue) or none
(light grey), and numbered markers (1 to 9: a blue dot with a white number, or open: a blue circle with a blue number).

The names of what gets an ellipse (months 1..12, or 1..4 with quarters):

- in the chart: "value:3" (the number above March), "ac:9" and "fc:9" (the parts of a running month), "delta:5" (the
  variance of May), "reference:3" (the number of the comparison column), "ytd:8" (the total of the ytd column),
  "delta%:2" and "context%:2" (the variance charts in percent), "context:4" (the waterfall of the context);
- the totals: "total" (above the right total), "total:FC" (a part of it), "left:PL" (above a left total), "part:PL"
  or "part:PL:1" (a part of a left column, from its first month), "delta%:total", "context%:total", "context:total",
  "delta:total" (the total variance of a simpler chart);
- the storytelling variances: "story:main", "story:parts" (the first part of a split waterfall), "story:context";
- in the table: "table:<column>:<month>" and "table:<column>:total", e.g. "table:AC:3" and "table:ΔPL:total".

Small multiples: the name of the multiple and "|" in front, e.g. "Product A|value:3". A marker is (number, where) or
(number, where, x, y): where is a month (1..12), "chart" or a table cell ("table:Month:3"); x and y are the place in
the month or the chart (0..1), by default the middle of the month and halfway up.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MONTH_NAMES = ("value", "ac", "fc", "delta", "reference", "ytd", "delta%", "context%", "context")
TOTAL_NAMES = ("delta%", "context%", "context", "delta")
STORIES = ("main", "parts", "context")
ATTENTIONS = ("normal", "attention", "muted")
STYLES = ("filled", "open")
MAX_MARKERS = 9
SCENARIO = r"(PP|PY|PL|PL2|AC|AC2|FC|FC2)"
EXAMPLE = '"value:3", "delta:5", "total", "left:PY", "story:main" or "table:AC:3"'


def _split(name: str) -> tuple[str | None, str]:
    """The small multiple in front ("Product A|value:3"), and the rest"""
    if "|" in name:
        multiple, rest = name.rsplit("|", 1)
        return multiple, rest
    return None, name


def _canonical(rest: str) -> str | None:
    """The name in one spelling (PY for the previous year is PP inside), or None when it is not known"""
    m = re.fullmatch(r"([a-z%]+):(\d+)", rest)
    if m and m.group(1) in MONTH_NAMES and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}:{int(m.group(2))}"
    m = re.fullmatch(r"([a-z%]+):total", rest)
    if m and m.group(1) in TOTAL_NAMES:
        return rest
    if rest == "total":
        return rest
    m = re.fullmatch(rf"(total|left|part):{SCENARIO}(?::(\d+))?", rest)
    if m and (m.group(3) is None or (m.group(1) == "part" and 1 <= int(m.group(3)) <= 12)):
        scenario = "PP" if m.group(2) == "PY" else m.group(2)
        return f"{m.group(1)}:{scenario}" + (f":{int(m.group(3))}" if m.group(3) else "")
    m = re.fullmatch(r"story:([a-z]+)", rest)
    if m and m.group(1) in STORIES:
        return rest
    m = re.fullmatch(r"table:(.+):(\d+|total)", rest)
    if m and (m.group(2) == "total" or 1 <= int(m.group(2)) <= 12):
        return f"table:{m.group(1)}:{m.group(2) if m.group(2) == 'total' else int(m.group(2))}"
    return None


@dataclass(frozen=True)
class Marker:
    n: int
    # A month 1..12, "chart" or a table cell ("table:Month:3")
    where: int | str
    fx: float
    fy: float


class CellAnnotations:
    """The annotations of one chart (or one small multiple)"""

    def __init__(self, ellipses: set[str], percents: set[str], colors: dict[str, str], markers: list[Marker], open_markers: bool):
        self.ellipses, self.percents, self.colors, self.markers, self.open = ellipses, percents, colors, markers, open_markers

    def ellipse(self, name: str | None) -> bool:
        return name is not None and name in self.ellipses

    def percent(self, story: str) -> bool:
        return story in self.percents

    def attention(self, story: str) -> str:
        return self.colors.get(story, "normal")

    def month_markers(self) -> list[Marker]:
        return [m for m in self.markers if isinstance(m.where, int) or m.where == "chart"]

    def cell_marker(self, header: str, month: int | str) -> Marker | None:
        return next((m for m in self.markers if m.where == f"table:{header}:{month}"), None)


def _in_table(marker: Marker) -> bool:
    return isinstance(marker.where, str) and marker.where.startswith("table:")


class Annotations:
    """The annotations of the settings, checked; per chart (the small multiple by its name) with .of()"""

    def __init__(self, settings):
        s = settings
        self.open = s.annotations_marker_style == "open"
        self.ellipses: dict[str | None, set[str]] = {}
        for name in s.annotations_ellipses or []:
            if not isinstance(name, str):
                raise ValueError(f"annotations_ellipses: a name is a text such as {EXAMPLE}, not {name!r}")
            multiple, rest = _split(name.strip())
            canonical = _canonical(rest.strip())
            if canonical is None:
                raise ValueError(f"annotations_ellipses: {name!r} is not known; names are for example {EXAMPLE} (months 1..12)")
            self.ellipses.setdefault(multiple, set()).add(canonical)
        self.percents: dict[str | None, set[str]] = {}
        for name in s.annotations_story_percent or []:
            multiple, story = _split(str(name).strip())
            if story not in STORIES:
                raise ValueError(f"annotations_story_percent: {name!r} is not known; it is one of {', '.join(STORIES)}")
            self.percents.setdefault(multiple, set()).add(story)
        self.colors: dict[str | None, dict[str, str]] = {}
        for name, color in (s.annotations_story_colors or {}).items():
            multiple, story = _split(str(name).strip())
            if story not in STORIES:
                raise ValueError(f"annotations_story_colors: {name!r} is not known; it is one of {', '.join(STORIES)}")
            if color not in ATTENTIONS:
                raise ValueError(f"annotations_story_colors: {color!r} is not known; it is one of {', '.join(ATTENTIONS)}")
            self.colors.setdefault(multiple, {})[story] = color
        self.markers: dict[str | None, list[Marker]] = {}
        for item in s.annotations_markers or []:
            marker, multiple = self._marker(item)
            same = self.markers.setdefault(multiple, [])
            # The chart and the table each have their numbers 1 to 9
            if any(m.n == marker.n and _in_table(m) == _in_table(marker) for m in same):
                raise ValueError(f"annotations_markers: number {marker.n} is used twice")
            same.append(marker)

    @staticmethod
    def _marker(item) -> tuple[Marker, str | None]:
        example = '(1, 5), (2, "chart", 0.93, 0.5) or (1, "table:Month:3")'
        if not isinstance(item, (tuple, list)) or len(item) not in (2, 4):
            raise ValueError(f"annotations_markers: a marker is (number, where) or (number, where, x, y), e.g. {example}; not {item!r}")
        n, where = item[0], item[1]
        fx, fy = (item[2], item[3]) if len(item) == 4 else (0.5, 0.5)
        if not isinstance(n, int) or not 1 <= n <= MAX_MARKERS:
            raise ValueError(f"annotations_markers: the number is 1 to {MAX_MARKERS}, not {n!r}")
        if not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in (fx, fy)):
            raise ValueError(f"annotations_markers: x and y are 0 to 1, not {fx!r}, {fy!r}")
        multiple, rest = _split(str(where).strip()) if isinstance(where, str) else (None, where)
        if isinstance(rest, str) and rest.isdigit():
            rest = int(rest)
        if isinstance(rest, int) and not isinstance(rest, bool) and 1 <= rest <= 12:
            return Marker(n, rest, float(fx), float(fy)), multiple
        if rest == "chart":
            return Marker(n, rest, float(fx), float(fy)), multiple
        if isinstance(rest, str) and (canonical := _canonical(rest)) and canonical.startswith("table:"):
            return Marker(n, canonical, float(fx), float(fy)), multiple
        raise ValueError(f"annotations_markers: {where!r} is a month (1..12), \"chart\" or a table cell; e.g. {example}")

    def multiples(self) -> set[str]:
        """The small multiples named"""
        return {k for d in (self.ellipses, self.percents, self.colors, self.markers) for k in d if k is not None}

    def of(self, multiple: str | None = None) -> CellAnnotations:
        return CellAnnotations(self.ellipses.get(multiple, set()), self.percents.get(multiple, set()), self.colors.get(multiple, {}),
                               self.markers.get(multiple, []), self.open)
