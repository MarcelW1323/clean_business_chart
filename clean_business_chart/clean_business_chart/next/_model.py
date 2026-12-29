"""
The model of the column chart: 12 month slots with the base, the reference, the variance and the waterfall, the
totals, the context and the versions. The same arithmetic as the Power BI column chart (buildModel).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ._data import SCENARIOS, ModelInput, empty_values
from ._numbers import SIGNIFICANT_DIGITS, Multiplier, choose_multiplier, decimals_for

# What happened (or was made) earlier stands more to the left
TIME_ORDER = ("PP", "PL2", "PL", "FC2", "AC2", "FC", "AC")


@dataclass(frozen=True)
class Comparison:
    key: str
    main: str
    # Only for AC: in "whole year" mode the months after the last-closed month are completed with the first of these
    fillers: tuple[str, ...]
    reference: str
    # Version comparison AC1&FC1 vs AC2&FC2: the reference is AC2 up to the month before the last-closed month, then FC2
    reference_fillers: tuple[str, ...] | None = None


COMPARISONS = {
    "ACFC_PL": Comparison("ACFC_PL", "AC", ("FC", "PL"), "PL"),
    "ACFC_PP": Comparison("ACFC_PP", "AC", ("FC", "PL"), "PP"),
    "ACFC_FC2": Comparison("ACFC_FC2", "AC", ("FC",), "FC2"),
    "AC_FC": Comparison("AC_FC", "AC", ("FC",), "FC"),
    "FC_PL": Comparison("FC_PL", "FC", (), "PL"),
    "PL_PP": Comparison("PL_PP", "PL", (), "PP"),
    "PL_PL2": Comparison("PL_PL2", "PL", (), "PL2"),
    "FC_FC2": Comparison("FC_FC2", "FC", (), "FC2"),
    "AC_AC2": Comparison("AC_AC2", "AC", ("FC",), "AC2", ("FC2",)),
}
VERSION_BRIDGE_NEEDS = ("AC", "AC2", "FC", "FC2")


@dataclass
class YtdColumn:
    ac: float
    fc: float
    ac_first: int | None
    ac_last: int | None
    fc_first: int | None


@dataclass
class MonthPoint:
    index: int
    has_data: bool
    values: dict[str, float | None]
    base: float | None = None
    base_scenario: str | None = None
    # A month after the last-closed month with actuals as well as a forecast: the actuals in it
    actual_part: float | None = None
    # With an actual part: the forecast above it when stacked (None when they overlap)
    forecast_part: float | None = None
    reference: float | None = None
    reference_scenario: str | None = None
    included: bool = False
    # Completed with the reference scenario itself (e.g. AC&PL vs PL): no variance, no waterfall bar
    filled: bool = False
    delta: float | None = None
    delta_percent: float | None = None
    waterfall_start: float | None = None
    waterfall_end: float | None = None
    # The waterfall in two parts: a realized month once more in the second waterfall (transparent)
    ghost_start: float | None = None
    ghost_end: float | None = None
    context_delta: float | None = None
    context_delta_percent: float | None = None
    ytd: YtdColumn | None = None


@dataclass
class TotalPart:
    scenario: str
    value: float
    # A part of a split column: its first and last month (0..11) and its months
    range: dict[str, int] | None = None
    months: list[int] | None = None


@dataclass
class ContextComparison:
    scenario: str
    total: float
    # The storytelling variance runs from the earlier to the later scenario: delta = to - from
    from_: float
    to: float
    target: float
    delta: float
    delta_percent: float | None
    monthly: bool


@dataclass
class PartsComparison:
    reference: TotalPart
    base: TotalPart
    delta: float


@dataclass
class Totals:
    base: float
    base_parts: list[TotalPart]
    reference: float
    target: float
    reference_parts: list[TotalPart]
    delta: float
    delta_percent: float | None
    parts: PartsComparison | None
    context: ContextComparison | None
    per_scenario: dict[str, float | None]


@dataclass
class Decimals:
    details: int
    totals: int
    percent: int


@dataclass
class Period:
    first: int
    last: int
    complete: bool


@dataclass
class ChartModel:
    year: str | None
    multiple_years: bool
    invalid_months: list[str]
    months: list[MonthPoint]
    data_month_count: int
    available: list[str]
    names: dict[str, str]
    estimate_names: dict[str, str | None]
    comparison: Comparison
    comparison_available: bool
    error: str | None
    error_args: list[str]
    year_unchecked: bool
    compared_month_count: int
    period: Period
    last_closed: int
    totals: Totals
    multiplier: Multiplier
    decimals: Decimals
    measure_name: str
    data_unit: str
    previous_period: str
    plan_year_only: float | None
    plan_spread: bool
    # PL in month 0 and per month, the annual value differing from the sum of the months: {"annual", "monthly"}
    plan_year_conflict: dict[str, float] | None
    warnings: list[str] = field(default_factory=list)


@dataclass
class ModelOptions:
    comparison: str
    period: str
    context: str
    previous_period: str
    spread_plan_year: bool
    split_waterfall: bool
    ac_fc: str
    max_decimals: int
    max_percent_decimals: int
    names: dict[str, str]
    base_name: str | None
    reference_name: str | None
    # Small multiples: the period of the whole, the same in every chart (months 0..11 and the last-closed index)
    common_period: tuple[list[int], int] | None = None
    # Small multiples: the same multiplier and decimals in every chart
    shared: tuple[Multiplier, Decimals] | None = None
    # The months put together in quarters (Q1..Q4)
    quarters: bool = False
    # Ratios (percentages): they do not add up; with quarters periods 1..4 of the data are the quarters themselves, and a
    # running period (actuals and forecast) shows the forecast only
    ratio: bool = False


def percent_of(delta: float, reference: float) -> float | None:
    return None if reference == 0 else delta / abs(reference) * 100


def _sum(values) -> float:
    return sum(v or 0 for v in values)


def _max_abs(values) -> float:
    return max((abs(v) for v in values if v is not None), default=0)


def scenario_names(available: list[str], names: dict[str, str], previous_period: str) -> dict[str, str]:
    """The names shown: the codes, or the names given; with versions AC1, PL1 or FC1 for the newest"""
    def pick(key: str, code: str) -> str:
        return (names.get(key) or "").strip() or code
    return {
        "AC": pick("AC1", "AC1") if "AC2" in available else pick("AC", "AC"),
        "AC2": pick("AC2", "AC2"),
        "PP": pick("PY", "PM" if previous_period == "month" else "PY"),
        "PL": pick("PL1", "PL1") if "PL2" in available else pick("PL", "PL"),
        "PL2": pick("PL2", "PL2"),
        "FC": pick("FC1", "FC1") if "FC2" in available else pick("FC", "FC"),
        "FC2": pick("FC2", "FC2"),
    }


def _spread_plan_year(input: ModelInput) -> ModelInput:
    """PL only as an annual value (month 0): one twelfth in every month"""
    from dataclasses import replace

    from ._data import MonthInput
    annual = input.plan_year_only or 0
    months = []
    for i in range(12):
        source = next((m for m in input.months if m.month == i + 1), None)
        values = dict(source.values) if source else empty_values()
        values["PL"] = annual / 12
        months.append(MonthInput(i + 1, values))
    return replace(input, months=months, plan_year_only=None)


def _fill_comparison(months: list[MonthPoint], comparison: Comparison, period: str, last_closed_month: int | None,
                     available: list[str], base_without_reference: bool, no_monthly_reference: bool, ac_fc: str, ratio: bool = False) -> int:
    """
    Per month the base, the reference and the variance. For AC the actuals run up to the last-closed month (the
    given one, else the last month with an actual other than 0); in "whole year" mode the months after it are
    completed with FC, else PL. Returns the index (0..11) of the last-closed month, -1 when there is none.
    """
    last_closed = -1
    if comparison.main == "AC":
        if last_closed_month is not None:
            last_closed = last_closed_month - 1
        else:
            for i, m in enumerate(months):
                if m.values["AC"] is not None and m.values["AC"] != 0:
                    last_closed = i

    for i, m in enumerate(months):
        if comparison.main == "AC":
            if i <= last_closed:
                # A closed month without an actual counts as 0; a month without any data keeps its empty slot
                m.base = (m.values["AC"] if m.values["AC"] is not None else 0) if "AC" in available and m.has_data else None
                m.base_scenario = "AC"
            elif period == "year":
                filler = next((s for s in comparison.fillers if s in available and m.values[s] is not None), None)
                if filler:
                    m.base = m.values[filler]
                    m.base_scenario = filler
                    # The running month: actuals so far as well as the forecast (ratios: the forecast only, the month is
                    # not finished)
                    actual = m.values["AC"] if "AC" in available else None
                    if not ratio and filler == "FC" and actual is not None and actual != 0 and m.base is not None:
                        m.actual_part = actual
                        m.forecast_part = m.base if ac_fc == "stacked" else None
                        m.base = actual + m.base if ac_fc == "stacked" else max(actual, m.base)
        else:
            m.base = m.values[comparison.main]
            m.base_scenario = comparison.main
        if m.base is None:
            m.base_scenario = None

        # Version comparison: the previous closing had actuals up to the month before the last-closed month
        reference_scenario = comparison.reference_fillers[0] if comparison.reference_fillers and i >= last_closed else comparison.reference
        # Like AC, a closed month without AC2 counts as 0
        if reference_scenario == "AC2" and m.has_data:
            m.reference = m.values["AC2"] if m.values["AC2"] is not None else 0
        else:
            m.reference = m.values[reference_scenario]
        # PM only exists in the months with actuals; PL as an annual value has no monthly values
        if no_monthly_reference or (base_without_reference and i > last_closed):
            m.reference = None
        m.reference_scenario = None if m.reference is None else reference_scenario
        if base_without_reference and m.base is not None and m.reference is None:
            m.included = True
        if m.base is not None and m.reference is not None:
            m.included = True
            if m.base_scenario == reference_scenario:
                m.filled = True
            else:
                m.delta = m.base - m.reference
                m.delta_percent = percent_of(m.delta, m.reference)
    return last_closed


def build_model(delivered: ModelInput, options: ModelOptions) -> ChartModel:
    plan_spread = options.spread_plan_year and delivered.plan_year_only is not None
    input = _spread_plan_year(delivered) if plan_spread else delivered
    available = input.available
    common = options.common_period
    months: list[MonthPoint] = []
    # Ratios per quarter: periods 1..4 of the data are Q1..Q4; periods 5..12 are left out (with a note when they have data)
    ratio_quarters = options.ratio and options.quarters
    ratio_quarter_extra = ratio_quarters and any(m.month > 4 and any(v is not None for v in m.values.values()) for m in input.months)
    for i in range(12):
        source = None if ratio_quarters and i >= 4 else next((m for m in input.months if m.month == i + 1), None)
        values = dict(source.values) if source else empty_values()
        # The common period of the small multiples: a month in it without data counts as 0
        in_common = common is not None and i in common[0]
        if in_common:
            for s in available:
                if values[s] is None:
                    values[s] = 0
        months.append(MonthPoint(index=i, has_data=in_common or any(values[s] is not None for s in available), values=values))

    comparison = COMPARISONS[options.comparison]
    warnings = list(input.warnings)
    bridge_missing = comparison.reference_fillers is not None and any(s not in available for s in VERSION_BRIDGE_NEEDS)
    actual_only_reference = comparison.reference == "PP" and options.previous_period == "month" and comparison.main == "AC"
    annual_reference = comparison.reference == "PL" and comparison.main != "PL" and input.plan_year_only is not None
    last_closed_month = input.last_closed_month
    if last_closed_month is None and common and common[1] >= 0:
        last_closed_month = common[1] + 1
    last_closed = -1 if bridge_missing else _fill_comparison(
        months, comparison, options.period, last_closed_month, available,
        actual_only_reference or annual_reference, annual_reference, options.ac_fc, options.ratio)

    # Version comparison: AC1 equal to AC2 in all months before the last-closed month shows no variance there
    if comparison.reference_fillers:
        earlier = [m for m in months if m.index < last_closed and m.reference_scenario == "AC2"]
        if earlier and all(m.delta is None or m.delta == 0 for m in earlier):
            for m in earlier:
                m.delta = None
                m.delta_percent = None

    # Quarters: the months put together (Q1..Q4); a quarter is closed when all its months are. Ratios do not add up: their
    # periods 1..4 are the quarters already
    if ratio_quarters:
        del months[4:]
        if ratio_quarter_extra:
            warnings.append("Note_RatioQuarterPeriods")
    elif options.quarters:
        months[:] = to_quarters(months)
        last_closed = (last_closed + 1) // 3 - 1

    included = [m for m in months if m.included]
    compared = [m for m in included if m.delta is not None]

    def part_of_month(m: MonthPoint, scenario: str) -> float:
        # A running month counts its actuals in the AC part and the rest in the FC part
        actual = m.actual_part or 0
        if scenario == "AC":
            return ((m.base or 0) if m.base_scenario == "AC" else 0) + actual
        return ((m.base or 0) - (actual if scenario == "FC" else 0)) if m.base_scenario == scenario else 0

    base_parts: list[TotalPart] = []
    for scenario in (comparison.main, *comparison.fillers):
        part = [m for m in included if m.base_scenario == scenario or (scenario == "AC" and m.actual_part is not None)]
        if part:
            base_parts.append(TotalPart(scenario, _sum(part_of_month(m, scenario) for m in part)))
    if len(base_parts) > 1:
        non_zero = [p for p in base_parts if p.value != 0]
        base_parts = non_zero if non_zero else base_parts[:1]
    base_total = _sum(m.base for m in included)
    reference_total = (input.plan_year_only or 0) if annual_reference else _sum(m.reference for m in included)
    # With PM the comparison is about the actual part only
    actual_part = _sum(((m.base or 0) if m.base_scenario == "AC" else 0) + (m.actual_part or 0) for m in included)
    target = actual_part if actual_only_reference else base_total
    total_delta = target - reference_total

    reference_parts: list[TotalPart] = [TotalPart("PL", reference_total)] if annual_reference else []
    for scenario in (comparison.reference, *(comparison.reference_fillers or ())):
        part = [m for m in included if m.reference_scenario == scenario]
        if part:
            reference_parts.append(TotalPart(scenario, _sum(m.reference for m in part)))
    if len(reference_parts) > 1:
        non_zero = [p for p in reference_parts if p.value != 0]
        reference_parts = non_zero if non_zero else reference_parts[:1]

    parts = None
    base_actual = next((p for p in base_parts if p.scenario == "AC"), None)
    reference_actual = next((p for p in reference_parts if p.scenario == "AC2"), None)
    if comparison.reference_fillers and base_actual and reference_actual:
        parts = PartsComparison(reference_actual, base_actual, base_actual.value - reference_actual.value)

    # The reference column split at the last-closed month: always when months are completed with the reference
    # itself (AC&PL vs PL), else when chosen (split_waterfall)
    filled_months = [m for m in included if m.filled]
    realized_months = [m for m in included if m.index <= last_closed and m.reference is not None]
    rest_months = [m for m in included if m.index > last_closed and m.reference is not None]
    rest_deltas = any(m.delta is not None for m in rest_months)
    split = comparison.main == "AC" and not comparison.reference_fillers and not annual_reference and \
        len(realized_months) > 0 and len(rest_months) > 0 and (len(filled_months) > 0 or options.split_waterfall)
    waterfall_start = reference_total
    if split:
        def part_of(group: list[MonthPoint]) -> TotalPart:
            return TotalPart(comparison.reference, _sum(m.reference for m in group), {"first": group[0].index, "last": group[-1].index},
                             [m.index for m in group])
        realized_part = part_of(realized_months)
        reference_parts = [realized_part, part_of(rest_months)]
        waterfall_start = realized_part.value
        if base_actual:
            parts = PartsComparison(realized_part, base_actual, base_actual.value - realized_part.value)

    cumulative = waterfall_start
    for m in compared:
        if split and m.index > last_closed:
            continue
        m.waterfall_start = cumulative
        cumulative += m.delta or 0
        m.waterfall_end = cumulative
    if split and rest_deltas:
        whole = reference_total
        for m in compared:
            if m.index <= last_closed:
                m.ghost_start = whole
                whole += m.delta or 0
                m.ghost_end = whole
            else:
                m.waterfall_start = whole
                whole += m.delta or 0
                m.waterfall_end = whole

    data_month_count = len([m for m in months if m.has_data])
    period_complete = len(included) >= data_month_count

    # Context: PL (or the previous period, or FC) when there and not part of the comparison
    used = {comparison.reference, comparison.main, *(p.scenario for p in reference_parts), *(p.scenario for p in base_parts)}
    candidates = ("PL", "PP", "FC") if options.context == "auto" else ("PP", "PL", "FC") if options.context == "pp" else ()

    def annual_plan(s: str) -> bool:
        return s == "PL" and input.plan_year_only is not None

    if "PL" in candidates and input.plan_year_only is not None and "PL" not in used and not period_complete:
        warnings.append("Note_PlanYearOnlyPeriod")
    context_scenario = next((s for s in candidates if s in available and s not in used and
                             (period_complete if annual_plan(s) else any(m.values[s] not in (None, 0) for m in included))), None)
    context = None
    if context_scenario and included:
        month_context = context_scenario == "PP" and options.previous_period == "month" and comparison.main == "AC"
        context_months = [m for m in included if m.index <= last_closed] if month_context else included
        if annual_plan(context_scenario):
            context_total = input.plan_year_only or 0
        else:
            context_total = _sum(m.values[context_scenario] for m in context_months)
        context_target = actual_part if month_context else base_total
        later = TIME_ORDER.index(context_scenario) > TIME_ORDER.index(comparison.main)
        from_ = context_target if later else context_total
        to = context_total if later else context_target
        context = ContextComparison(context_scenario, context_total, from_, to, context_target, to - from_,
                                    percent_of(to - from_, from_), not annual_plan(context_scenario))
        for m in context_months:
            value = m.values[context_scenario]
            if m.base is not None and value is not None:
                m.context_delta = value - m.base if later else m.base - value
                m.context_delta_percent = percent_of(m.context_delta, m.base if later else value)

    if input.plan_year_only is not None and comparison.main == "PL":
        warnings.append("Note_PlanYearOnlyComparison")
    if annual_reference and not period_complete:
        warnings.append("Note_PlanYearOnlyPeriod")

    error = "Error_VersionsNeedFields" if bridge_missing else None
    error_args: list[str] = []
    if input.year_not_found:
        error = "Error_YearNotFound"
        error_args = [input.year_not_found[0], ", ".join(input.year_not_found[1])]
    if comparison.key == "ACFC_FC2" and ("FC" not in available or "FC2" not in available):
        error = "Error_ForecastVersionsNeedFields"
    if comparison.key == "AC_FC" and not any(m.index <= last_closed and m.values["AC"] != 0 and m.values["FC"] != 0 for m in compared):
        error = "Error_AcFcNoOverlap"

    per_scenario = empty_values()
    for s in available:
        per_scenario[s] = _sum(m.values[s] for m in months)
    if input.plan_year_only is not None:
        per_scenario["PL"] = input.plan_year_only

    detail_values = [m.values[s] for m in months for s in available]
    multiplier = options.shared[0] if options.shared else choose_multiplier(_max_abs(detail_values))

    def scale(v: float | None) -> float | None:
        return None if v is None else v / multiplier.denominator

    scaled_details = [scale(v) for v in [*detail_values, *(m.delta for m in months), *(m.context_delta for m in months)]]
    scaled_totals = [scale(v) for v in [base_total, reference_total, total_delta, context.total if context else None,
                                        context.delta if context else None, parts.delta if parts else None,
                                        *(per_scenario[s] for s in available)]]
    percentages = [*(m.delta_percent for m in months), *(m.context_delta_percent for m in months),
                   percent_of(total_delta, reference_total), context.delta_percent if context else None]
    decimals = options.shared[1] if options.shared else Decimals(
        decimals_for(_max_abs(scaled_details), options.max_decimals, SIGNIFICANT_DIGITS),
        decimals_for(_max_abs(scaled_totals), options.max_decimals, SIGNIFICANT_DIGITS),
        decimals_for(_max_abs(percentages), options.max_percent_decimals, SIGNIFICANT_DIGITS),
    )
    versions = comparison.reference_fillers is not None
    model = ChartModel(
        year=input.year,
        multiple_years=input.multiple_years,
        invalid_months=input.invalid_months,
        months=months,
        data_month_count=data_month_count,
        available=available,
        names=scenario_names(available, options.names, options.previous_period),
        estimate_names={
            "base": options.base_name.strip() if versions and options.base_name and options.base_name.strip() else None,
            "reference": options.reference_name.strip() if versions and options.reference_name and options.reference_name.strip() else None,
        },
        comparison=comparison,
        comparison_available=len(included) > 0 and error is None and not (annual_reference and not period_complete),
        error=error,
        error_args=error_args,
        year_unchecked=input.year_unchecked,
        compared_month_count=len(compared),
        period=Period(included[0].index if included else 0, included[-1].index if included else 11, period_complete),
        last_closed=last_closed,
        totals=Totals(base_total, base_parts, reference_total, target, reference_parts, total_delta,
                      percent_of(total_delta, reference_total), parts, context, per_scenario),
        multiplier=multiplier,
        decimals=decimals,
        measure_name=input.field_names.get(comparison.main) or input.field_names.get("AC") or input.measure_name,
        data_unit=input.data_unit,
        previous_period=options.previous_period,
        plan_year_only=input.plan_year_only,
        plan_spread=plan_spread,
        plan_year_conflict=None if input.plan_year_conflict is None else
        {"annual": input.plan_year_conflict[0], "monthly": input.plan_year_conflict[1]},
        warnings=warnings,
    )
    ytd = ytd_columns(model)
    for i, m in enumerate(months):
        m.ytd = ytd[i] if ytd else None
    return model


def to_quarters(months: list[MonthPoint]) -> list[MonthPoint]:
    """
    The months put together in quarters: the values, the base, the reference and the variance added up. A quarter with
    actuals and forecast (the last-closed month in it, or a running month) has its actuals as its actual part, like a
    running month, so it is drawn and its variance split in the same way.
    """
    def add(values) -> float | None:
        values = list(values)
        return sum(v or 0 for v in values) if any(v is not None for v in values) else None

    quarters = []
    for q in range(4):
        group = months[q * 3:q * 3 + 3]
        values = {s: add(m.values[s] for m in group) for s in empty_values()}
        with_forecast = any(m.base_scenario == "FC" or m.actual_part is not None for m in group)
        actual = add([m.base if m.base_scenario == "AC" else None for m in group] + [m.actual_part for m in group])
        delta = add(m.delta for m in group)
        compared_reference = add(m.reference for m in group if m.delta is not None)
        included = [m for m in group if m.included]
        base = add(m.base for m in group)
        # The forecast months add up above the actuals, unless a running month in it overlaps
        stacked = not any(m.actual_part is not None and m.forecast_part is None for m in group)
        quarters.append(MonthPoint(
            index=q,
            has_data=any(m.has_data for m in group),
            values=values,
            base=base,
            base_scenario="FC" if with_forecast else next((m.base_scenario for m in group if m.base_scenario is not None), None),
            actual_part=actual if with_forecast and actual is not None and actual != 0 else None,
            forecast_part=base - actual if with_forecast and actual is not None and actual != 0 and stacked else None,
            reference=add(m.reference for m in group),
            reference_scenario=next((m.reference_scenario for m in group if m.reference_scenario is not None), None),
            included=len(included) > 0,
            filled=len(included) > 0 and all(m.filled for m in included),
            delta=delta,
            delta_percent=percent_of(delta, compared_reference) if delta is not None and compared_reference is not None else None,
        ))
    return quarters


def ytd_columns(model: ChartModel) -> list[YtdColumn | None] | None:
    """The base cumulated from the first included month, split into actuals and forecast (only with AC as base)"""
    if model.comparison.main != "AC" or not model.comparison_available:
        return None
    used = [m for m in model.months if m.included and m.base is not None]
    if not used or any(m.base_scenario not in ("AC", "FC") for m in used):
        return None
    ac = fc = 0.0
    ac_first = ac_last = fc_first = None
    result: list[YtdColumn | None] = []
    for m in model.months:
        if not m.included or m.base is None:
            result.append(None)
            continue
        actual = m.base if m.base_scenario == "AC" else (m.actual_part or 0)
        forecast = m.base - actual
        ac += actual
        fc += forecast
        if actual != 0:
            ac_first = m.index if ac_first is None else ac_first
            ac_last = m.index
        if forecast != 0:
            fc_first = m.index if fc_first is None else fc_first
        result.append(YtdColumn(ac, fc, ac_first, ac_last, fc_first))
    return result


__all__ = ["SCENARIOS", "ChartModel", "ModelOptions", "build_model"]
