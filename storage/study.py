"""Compare the ways of running the cavern, honestly.

The model is refitted at the start of every gas year using only the prices
that had already happened, so the plan for 2015 knows nothing about 2015.
"""
import numpy as np

from .facility import Cavern, perfect_foresight, run_plan, seasonal_plan
from .model import calibrate, follow, solve_policy
from .prices import gas_years, monthly

FIRST_TEST_YEAR = 2002      # leaves five years of history to fit the first model
STRATEGIES = ("do nothing", "fill in summer, sell in winter", "plan from a price model",
              "perfect foresight")


def walk_forward(cavern=Cavern(), first=FIRST_TEST_YEAR, series=None):
    """One gas year at a time, fitting only on what came before it."""
    series = monthly() if series is None else series
    years = gas_years(series)
    rows = {}
    for year, prices in years.items():
        if year < first:
            continue
        past = series[: f"{year}-03-31"]
        model = calibrate(past)
        plan, promised, grid = solve_policy(model, cavern)
        rows[year] = {
            "prices": prices,
            "promised": promised,
            STRATEGIES[0]: 0.0,
            STRATEGIES[1]: run_plan(prices, seasonal_plan(cavern), cavern)[0],
            STRATEGIES[2]: follow(model, prices, plan, grid, cavern)[0],
            STRATEGIES[3]: perfect_foresight(prices, cavern)[0],
            "path": follow(model, prices, plan, grid, cavern)[1],
            "best_path": run_plan(prices, perfect_foresight(prices, cavern)[1], cavern)[1],
        }
    return rows


def averages(rows):
    return {name: float(np.mean([r[name] for r in rows.values()])) for name in STRATEGIES}


def paired_difference(rows, better, worse, draws=5000, seed=0):
    """Is one way of running it really better, or is 20-odd years too few?

    Resamples whole years, keeping each year's pair together.
    """
    gaps = np.array([r[better] - r[worse] for r in rows.values()])
    rng = np.random.default_rng(seed)
    means = gaps[rng.integers(0, len(gaps), size=(draws, len(gaps)))].mean(axis=1)
    return {
        "mean": float(gaps.mean()),
        "low": float(np.percentile(means, 2.5)),
        "high": float(np.percentile(means, 97.5)),
        "years_better": int((gaps > 0).sum()),
        "years": len(gaps),
    }
