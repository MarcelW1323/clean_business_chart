"""
The example data of the notebook of cbc.next.ColumnChart: the net sales of ECME Cycles inc. (ECME: the European Company
that Makes Everything) in 2026, per month, product line and region, in EUR. The last-closed month is August.

    python tools/make_example_data.py      writes ../example_data/ecme_cycles.csv (next to the notebooks)

The columns use business terms; the notebook translates them with columns={...}:

    Last year (PY), Budget (PL), Actual (AC, Jan..Aug), Forecast (FC, Sep..Dec),
    Actual July close (AC2, Jan..Jul) and Forecast July close (FC2, Aug..Dec): the previous version

The new actuals of January to July are those of the July close. August came in lower than the July forecast (dealers
postponed deliveries); that difference moves to September: Forecast(Sep) = Forecast July close(Sep) + Forecast July
close(Aug) - Actual(Aug). October to December are forecast again per product line.
"""

from __future__ import annotations

import pathlib
import random

import pandas as pd

OUT = pathlib.Path(__file__).parents[2] / "example_data" / "ecme_cycles.csv"
YEAR = 2026
LAST_CLOSED = 8

# The season of bikes (spring and summer), and of kids bikes (with a peak in December: presents)
SEASON = [0.050, 0.055, 0.085, 0.100, 0.110, 0.110, 0.105, 0.095, 0.085, 0.075, 0.060, 0.070]
KIDS_SEASON = [0.040, 0.045, 0.080, 0.100, 0.105, 0.100, 0.095, 0.090, 0.080, 0.070, 0.075, 0.120]

# Per product line: last year in EUR, the budget growth, actual vs budget, the July forecast vs budget, and the new forecast
# of October to December vs the July forecast
PRODUCTS = {
    "E-bikes":     {"py": 45_000_000, "budget": 1.12, "actual": 1.12, "july": 1.08, "new": 1.18},
    "City bikes":  {"py": 30_000_000, "budget": 1.04, "actual": 1.00, "july": 1.00, "new": 0.99},
    "Kids bikes":  {"py": 15_000_000, "budget": 1.06, "actual": 0.90, "july": 0.92, "new": 0.95},
    "Accessories": {"py": 10_000_000, "budget": 1.05, "actual": 1.04, "july": 1.03, "new": 1.04},
}
# The share of each region, and how its actuals run compared with the budget
REGIONS = {"North": (0.30, 0.96), "South": (0.35, 1.00), "West": (0.35, 1.04)}
# Kids bikes: a supply problem in April and May
DIP = {("Kids bikes", 4): 0.70, ("Kids bikes", 5): 0.75}
# August below the July forecast: dealers postponed deliveries
AUGUST = 0.90


def thousands(value: float) -> int:
    return int(round(value / 1000) * 1000)


def make() -> pd.DataFrame:
    rng = random.Random(2026)
    rows = []
    for product, p in PRODUCTS.items():
        season = KIDS_SEASON if product == "Kids bikes" else SEASON
        for region, (share, region_factor) in REGIONS.items():
            for month in range(1, 13):
                base = p["py"] * share * season[month - 1]
                last_year = base * rng.uniform(0.95, 1.05)
                budget = base * p["budget"]
                actual = budget * p["actual"] * region_factor * DIP.get((product, month), 1) * rng.uniform(0.96, 1.04)
                july = budget * p["july"] * region_factor
                rows.append({"Year": YEAR, "Month": month, "Product": product, "Region": region,
                             "Last year": thousands(last_year), "Budget": thousands(budget),
                             "actual": actual, "july": july, "new": p["new"]})
    frame = pd.DataFrame(rows)
    # The versions: the actuals up to July are the same in both closes
    frame["Actual"] = [thousands(r.actual) if r.Month <= LAST_CLOSED else None for r in frame.itertuples()]
    frame["Actual July close"] = [thousands(r.actual) if r.Month < LAST_CLOSED else None for r in frame.itertuples()]
    frame["Forecast July close"] = [thousands(r.july) if r.Month >= LAST_CLOSED else None for r in frame.itertuples()]
    # August came in lower than the July forecast
    august = frame["Month"] == LAST_CLOSED
    frame.loc[august, "Actual"] = [thousands(v * AUGUST * rng.uniform(0.97, 1.03)) for v in frame.loc[august, "Forecast July close"]]
    # The new forecast: September gets what August missed, October to December are forecast again
    forecast = []
    for r in frame.itertuples():
        if r.Month <= LAST_CLOSED:
            forecast.append(None)
            continue
        july = frame.loc[(frame.Product == r.Product) & (frame.Region == r.Region)].set_index("Month")
        if r.Month == LAST_CLOSED + 1:
            missed = july.loc[LAST_CLOSED, "Forecast July close"] - july.loc[LAST_CLOSED, "Actual"]
            forecast.append(int(july.loc[r.Month, "Forecast July close"] + missed))
        else:
            forecast.append(thousands(july.loc[r.Month, "Forecast July close"] * r.new))
    frame["Forecast"] = forecast
    columns = ["Year", "Month", "Product", "Region", "Last year", "Budget", "Actual", "Forecast", "Actual July close",
               "Forecast July close"]
    return frame[columns].astype({c: "Int64" for c in columns[4:]})


def check(frame: pd.DataFrame) -> None:
    """The rules of the versions"""
    for _, group in frame.groupby(["Product", "Region"]):
        g = group.set_index("Month")
        assert (g.loc[1:7, "Actual"] == g.loc[1:7, "Actual July close"]).all()
        assert g.loc[1:7, "Forecast July close"].isna().all() and g.loc[8:12, "Actual July close"].isna().all()
        assert g.loc[9:12, "Actual"].isna().all() and g.loc[1:8, "Forecast"].isna().all()
        missed = g.loc[8, "Forecast July close"] - g.loc[8, "Actual"]
        assert g.loc[9, "Forecast"] == g.loc[9, "Forecast July close"] + missed
        assert (g.loc[10:12, "Forecast"] != g.loc[10:12, "Forecast July close"]).all()


def main() -> None:
    frame = make()
    check(frame)
    OUT.parent.mkdir(exist_ok=True)
    frame.to_csv(OUT, index=False)
    millions = frame.groupby("Product")[["Last year", "Budget", "Actual", "Forecast", "Actual July close", "Forecast July close"]].sum() / 1e6
    millions.loc["Total"] = millions.sum()
    millions["AC&FC"] = millions["Actual"] + millions["Forecast"]
    millions["Δ Budget %"] = (millions["AC&FC"] / millions["Budget"] - 1) * 100
    millions["Δ Last year %"] = (millions["AC&FC"] / millions["Last year"] - 1) * 100
    print(millions.round(1).to_string())
    print(f"\n{len(frame)} rows written to {OUT}")


if __name__ == "__main__":
    main()
