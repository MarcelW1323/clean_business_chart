"""
Reading the data of the column chart, as the Power BI visual reads its data view.

The data is a pandas DataFrame with a row per month: ``Year`` and ``Month`` (or a ``Date`` column), the scenarios
``PY``, ``PL``, ``AC``, ``FC`` and for versions ``PL2``, ``AC2``, ``FC2``, optionally a column for the small
multiples and a ``Unit`` column. Other names can be translated with ``columns={"Omzet": "AC"}``.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field

import pandas as pd

# The scenarios in the order of the visual; PP is the previous period (shown as PY or PM)
SCENARIOS = ("PP", "PL2", "PL", "AC2", "AC", "FC2", "FC")
# The column names of the data: PY is the previous period
COLUMN_OF = {"PP": "PY", "PL": "PL", "PL2": "PL2", "AC": "AC", "AC2": "AC2", "FC": "FC", "FC2": "FC2"}
BLANK = "(blank)"


def empty_values() -> dict[str, float | None]:
    return {s: None for s in SCENARIOS}


@dataclass
class MonthInput:
    month: int
    values: dict[str, float | None]


@dataclass
class ModelInput:
    """The data of one chart (or of several small multiples together)"""

    year: str | None
    field_names: dict[str, str]
    data_unit: str
    last_closed_month: int | None
    multiple_years: bool
    year_not_found: tuple[str, list[str]] | None
    year_unchecked: bool
    months: list[MonthInput]
    available: list[str]
    measure_name: str
    invalid_months: list[str]
    plan_year_only: float | None
    plan_year_conflict: tuple[float, float] | None
    warnings: list[str] = field(default_factory=list)


def _plain(value: object) -> object:
    """A value of the DataFrame as a plain Python value; empty (None, NaN, NaT) as None"""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if value is pd.NaT:
        return None
    if isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, numbers.Real) and not isinstance(value, bool):
        number = float(value)
        return int(number) if number.is_integer() else number
    return value


def _to_number(value: object) -> float | None:
    value = _plain(value)
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def parse_month(value: object) -> int | None:
    """The numbers 1..12 and the texts "01".."12" (also "1".."12"); anything else is None"""
    value = _plain(value)
    number = None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = value
    elif isinstance(value, str) and value.strip().isdigit() and len(value.strip()) <= 2:
        number = int(value.strip())
    if number is not None and float(number).is_integer() and 1 <= number <= 12:
        return int(number)
    return None


def _is_month_zero(value: object) -> bool:
    value = _plain(value)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value == 0
    return isinstance(value, str) and value.strip() in ("0", "00")


def _compare_years(a: object, b: object) -> int:
    """Numbers as numbers, else as texts"""
    na, nb = _to_number(a), _to_number(b)
    if na is not None and nb is not None:
        return (na > nb) - (na < nb)
    sa, sb = str(a), str(b)
    return (sa > sb) - (sa < sb)


def same_year(value: object, chosen: str) -> bool:
    value = _plain(value)
    if value is None:
        return False
    a = _to_number(value.strip() if isinstance(value, str) else value)
    b = _to_number(chosen.strip())
    if str(value).strip() != "" and chosen.strip() != "" and a is not None and b is not None:
        return a == b
    return str(value).strip() == chosen.strip()


def is_year_value(value: object) -> bool:
    """A whole number from 1900 to 2100 (also as text, e.g. "2024")"""
    value = _plain(value)
    if isinstance(value, str) and value.strip().isdigit() and len(value.strip()) == 4:
        value = int(value.strip())
    return isinstance(value, int) and not isinstance(value, bool) and 1900 <= value <= 2100


def multiple_label(value: object) -> str:
    value = _plain(value)
    return BLANK if value is None else str(value)


def same_rounded(a: float, b: float) -> bool:
    """Equal when rounded to 3 significant digits (as the totals are shown)"""
    return float(f"{a:.3g}") == float(f"{b:.3g}")


# The names a column of the data can get with columns={...}
COLUMN_TARGETS = ("Year", "Month", "Date", "Unit", "Scaling", "PY", "PL", "PL2", "AC", "AC2", "FC", "FC2")


def check_columns(data: pd.DataFrame, columns: object) -> dict:
    """The translation of the column names: each from a column of the data, to a name of the chart, never two the same"""
    if columns is None:
        return {}
    if not isinstance(columns, dict):
        raise TypeError(f'columns must be a dict, e.g. columns={{"Omzet": "AC"}}; not {columns!r} ({type(columns).__name__})')
    for old, new in columns.items():
        if old not in data.columns:
            raise ValueError(f"columns: the data has no column {old!r}")
        if new not in COLUMN_TARGETS:
            raise ValueError(f"columns: {old!r} cannot become {new!r}; choose from {', '.join(COLUMN_TARGETS)}")
    seen: dict[str, object] = {}
    for old, new in columns.items():
        if new in seen:
            raise ValueError(f"columns: {seen[new]!r} and {old!r} both become {new!r}")
        seen[new] = old
        if new in data.columns and new != old and new not in columns:
            raise ValueError(f"columns: {old!r} becomes {new!r}, but the data already has a column {new!r}")
    return dict(columns)


class Data:
    """The DataFrame of a chart, prepared once: the scenario columns found, the rows as plain values"""

    def __init__(self, data: pd.DataFrame, columns: dict[str, str] | None = None, multiples: str | None = None):
        if not isinstance(data, pd.DataFrame):
            raise TypeError(f"data must be a pandas DataFrame, not {type(data).__name__}")
        renames = check_columns(data, columns)
        frame = data.rename(columns=renames)
        # The name of each scenario as the data calls it (for the title: "Werkelijke kosten" rather than "AC")
        original = {new: old for old, new in renames.items()}
        self.scenario_columns: dict[str, str] = {}
        self.field_names: dict[str, str] = {}
        for scenario in SCENARIOS:
            name = COLUMN_OF[scenario]
            if name in frame.columns:
                self.scenario_columns[scenario] = name
                self.field_names[scenario] = str(original.get(name, name))
        if not self.scenario_columns:
            raise ValueError("The data has no scenario column: give at least one of PY, PL, AC, FC (or translate with columns=...)")
        if "Month" not in frame.columns and "Date" in frame.columns:
            # pandas 2 and newer read each date by itself only with format="mixed" (pandas 1 always did)
            mixed = {"format": "mixed"} if int(pd.__version__.split(".")[0]) >= 2 else {}
            dates = pd.to_datetime(frame["Date"], **mixed)
            frame = frame.assign(Year=dates.dt.year, Month=dates.dt.month)
        if "Month" not in frame.columns:
            raise ValueError("The data needs a Month column (1..12) or a Date column")
        if multiples is not None and multiples not in frame.columns:
            raise ValueError(f"multiples: the data has no column {multiples!r}")
        # The Year column as small multiples (a chart per year) is not the Year of the data
        self.has_year = "Year" in frame.columns and multiples != "Year"
        self.has_unit = "Unit" in frame.columns
        # A Scaling column: the value of the scaling band (as in the data), the first number in it
        scaling = [v for v in (frame["Scaling"].tolist() if "Scaling" in frame.columns else []) if _to_number(v) is not None]
        self.scaling: float | None = _to_number(scaling[0]) if scaling else None
        self.multiples = multiples
        wanted = list(dict.fromkeys(["Month"] + (["Year"] if self.has_year else []) + (["Unit"] if self.has_unit else []) +
                                    ([multiples] if multiples else []) + list(self.scenario_columns.values())))
        self.rows: list[dict[str, object]] = [{k: _plain(v) for k, v in row.items()} for row in frame[wanted].to_dict(orient="records")]

    def multiple_labels(self) -> tuple[list[str], bool]:
        """The values of the multiples column in the order of the data; years in the order of the years"""
        labels: list[str] = []
        for row in self.rows:
            label = multiple_label(row[self.multiples])
            if label not in labels:
                labels.append(label)
        values = [row[self.multiples] for row in self.rows if row[self.multiples] is not None]
        years = len(values) > 0 and all(is_year_value(v) for v in values)
        if years:
            labels.sort(key=lambda label: float(label) if label != BLANK else math.inf)
        return labels, years


def read_input(data: Data, chosen_year: object = None, last_closed_month: int | None = None,
               labels: list[str] | None = None, average: bool = False) -> ModelInput:
    """
    The data of one chart: one year (the chosen one, else the latest), the months 1..12 (others are left out with a
    note; month 0 is an annual PL), added up per month. With ``labels`` only the rows of these small multiples
    (added up, or their ``average``).
    """
    available = [s for s in SCENARIOS if s in data.scenario_columns]
    chosen = "" if chosen_year is None else str(chosen_year).strip()
    year_values = [row["Year"] for row in data.rows] if data.has_year else []

    year: object = None
    multiple_years = False
    for value in year_values:
        if value is None:
            continue
        if year is None:
            year = value
        elif _compare_years(value, year) != 0:
            multiple_years = True
            if _compare_years(value, year) > 0:
                year = value
    year_not_found = None
    if chosen and data.has_year:
        match = next((v for v in year_values if same_year(v, chosen)), None)
        if match is not None:
            year = match
            multiple_years = False
        else:
            years: list[object] = []
            for v in year_values:
                if v is not None and not any(_compare_years(y, v) == 0 for y in years):
                    years.append(v)
            years.sort(key=lambda v: (_to_number(v) if _to_number(v) is not None else math.inf, str(v)))
            year_not_found = (chosen, [str(v) for v in years])
            year = chosen
            multiple_years = False
    # A year as small multiple (the Year column as multiples): each chart has its own year
    multiple_values = [row[data.multiples] for row in data.rows] if data.multiples else []
    multiples_are_years = bool(data.multiples) and any(v is not None for v in multiple_values) and \
        all(v is None or is_year_value(v) for v in multiple_values)
    if not data.has_year and multiples_are_years and labels is not None and len(labels) == 1 and not average:
        year = labels[0]
    year_unchecked = chosen != "" and not data.has_year and not (multiples_are_years and labels is not None)
    if year_unchecked:
        year = chosen

    by_month: dict[int, MonthInput] = {}
    invalid: list[str] = []
    data_unit = ""
    plan_year: float | None = None
    month_zero_ignored = False
    for row in data.rows:
        if year_not_found:
            break
        if data.has_year and year is not None and _compare_years(row["Year"], year) != 0:
            continue
        if data.multiples and labels is not None and multiple_label(row[data.multiples]) not in labels:
            continue
        unit = row.get("Unit")
        if not data_unit and unit is not None and str(unit).strip():
            data_unit = str(unit).strip()
        month = parse_month(row["Month"])
        if month is None and _is_month_zero(row["Month"]):
            plan = _to_number(row[data.scenario_columns["PL"]]) if "PL" in data.scenario_columns else None
            if plan is not None:
                plan_year = (plan_year or 0) + plan
            if any(s != "PL" and _to_number(row[data.scenario_columns[s]]) for s in available):
                month_zero_ignored = True
            continue
        if month is None:
            text = BLANK if row["Month"] is None else str(row["Month"])
            if text not in invalid:
                invalid.append(text)
            continue
        values = empty_values()
        for s in available:
            values[s] = _to_number(row[data.scenario_columns[s]])
        existing = by_month.get(month)
        if existing:
            # The same month twice (e.g. 1 and "01"), or several small multiples together: added up
            for s in available:
                if values[s] is not None:
                    existing.values[s] = (existing.values[s] or 0) + values[s]
            continue
        by_month[month] = MonthInput(month, values)

    warnings = ["Note_MonthZeroOnlyPlan"] if month_zero_ignored else []
    plan_year_only = None
    plan_year_conflict = None
    # PL either as an annual value (month 0) or per month; with both the monthly values win. An annual 0 is no value.
    if plan_year is not None and plan_year != 0:
        if any(m.values["PL"] not in (None, 0) for m in by_month.values()):
            monthly = sum(m.values["PL"] or 0 for m in by_month.values())
            if not same_rounded(plan_year, monthly):
                plan_year_conflict = (plan_year, monthly)
        else:
            plan_year_only = plan_year
            for m in by_month.values():
                m.values["PL"] = None
    if average and labels is not None and len(labels) > 1:
        for m in by_month.values():
            for s in available:
                if m.values[s] is not None:
                    m.values[s] = m.values[s] / len(labels)
        if plan_year_only is not None:
            plan_year_only = plan_year_only / len(labels)

    main = "AC" if "AC" in available else available[0]
    return ModelInput(
        year=None if year is None else str(year),
        field_names=dict(data.field_names),
        data_unit=data_unit,
        last_closed_month=last_closed_month,
        multiple_years=multiple_years,
        year_not_found=year_not_found,
        year_unchecked=year_unchecked,
        months=list(by_month.values()),
        available=available,
        measure_name=data.field_names[main],
        invalid_months=invalid,
        plan_year_only=plan_year_only,
        plan_year_conflict=plan_year_conflict,
        warnings=warnings,
    )
