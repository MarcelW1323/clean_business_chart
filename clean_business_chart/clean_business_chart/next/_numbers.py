"""
Numbers as the Clean Business Chart visuals show them.

- One multiplier (1, k, m, b) for a whole chart, chosen on the largest detail (monthly) value, so the details stay
  below 1000.
- At most 3 significant digits; digits before the decimal point are never rounded away (a total of 1234 keeps its
  4 digits). Decimals only fill up the significant digits, never more than the maximum that is allowed (0, 1 or 2).
- One number of decimals per group (details, totals, percentages), so the numbers line up.
- Thousands are separated by a narrow no-break space (ISO 80000-1) from 4 digits on: 1 234, but 999.
- The minus is the typographic minus sign (−); a variance always has a sign, also +0.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

MINUS = "\u2212"
THOUSANDS_SEPARATOR = "\u202f"
SIGNIFICANT_DIGITS = 3


@dataclass(frozen=True)
class Multiplier:
    """The multiplier of a chart: "m" with 1 000 000 shows 15 000 000 as 15 (in mUSD)"""

    symbol: str
    denominator: float


MULTIPLIERS = (Multiplier("", 1), Multiplier("k", 1e3), Multiplier("m", 1e6), Multiplier("b", 1e9))


def choose_multiplier(biggest_detail: float) -> Multiplier:
    """The largest multiplier that keeps the biggest detail value at 1 or above"""
    index = 0
    value = abs(biggest_detail)
    while value >= 1000 and index < len(MULTIPLIERS) - 1:
        value /= 1000
        index += 1
    return MULTIPLIERS[index]


def _integer_digits(value: float) -> int:
    integer_part = math.floor(abs(value))
    return 1 if integer_part == 0 else len(str(int(integer_part)))


def decimals_for(biggest_scaled_value: float, max_decimals: int, significant_digits: int = SIGNIFICANT_DIGITS) -> int:
    """Decimals for a group of (scaled) values: up to the significant digits of the biggest one, at most max_decimals"""
    available = significant_digits - _integer_digits(biggest_scaled_value)
    return max(0, min(max_decimals, available))


def round_half_up(value: float, decimals: int) -> float:
    """Rounds like the visuals (JavaScript Math.round: a half goes up)"""
    factor = 10**decimals
    return math.floor(value * factor + 0.5) / factor


class NumberFormatter:
    """Formats values, variances and percentages; Dutch uses a decimal comma"""

    def __init__(self, language: str = "en"):
        self.decimal_mark = "," if language == "nl" else "."

    def _digits(self, value: float, decimals: int) -> str:
        text = f"{abs(value):.{decimals}f}".replace(".", self.decimal_mark)
        # "12345,6" becomes "12 345,6"; fewer than 4 digits before the decimal mark stay as they are
        return re.sub(r"\d{4,}", lambda m: re.sub(r"\B(?=(\d{3})+$)", THOUSANDS_SEPARATOR, m.group(0)), text, count=1)

    def value(self, value: float | None, decimals: int) -> str:
        if value is None or not math.isfinite(value):
            return ""
        rounded = round_half_up(value, decimals)
        text = self._digits(rounded, decimals)
        return MINUS + text if rounded < 0 else text

    def delta(self, value: float | None, decimals: int) -> str:
        """A variance always has a sign, from the value itself: +4, −3, +0 for 0, −0.0 for −0.04"""
        if value is None or not math.isfinite(value):
            return ""
        text = self._digits(round_half_up(value, decimals), decimals)
        return (MINUS if value < 0 else "+") + text

    def percent(self, value: float | None, decimals: int) -> str:
        text = self.delta(value, decimals)
        return "" if text == "" else text + "%"
