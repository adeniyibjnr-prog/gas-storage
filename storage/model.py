"""A price model for the cavern to plan against, and the plan it produces.

Gas prices are seasonal and mean reverting: cold months cost more, and a
price far from its usual level tends to come back. That is enough structure
to work out an operating policy, and little enough to be honest about.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

from .facility import MONTHS_IN_YEAR, Cavern
from .prices import monthly

STATES = 25
SPAN = 3.5          # how many standard deviations the price grid covers
GAS_YEAR = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]


@dataclass(frozen=True)
class PriceModel:
    level: float                # average log price
    season: np.ndarray          # twelve offsets, January first, centred on zero
    pull: float                 # AR(1) coefficient of the deviation
    shock: float                # standard deviation of the monthly surprise

    @property
    def resting_spread(self):
        """Standard deviation the deviation settles down to."""
        return self.shock / np.sqrt(1 - self.pull**2)

    def price(self, month, deviation):
        """Month is 1 to 12. Deviation is in log space."""
        return np.exp(self.level + self.season[month - 1] + deviation)


def calibrate(series=None):
    series = monthly() if series is None else series
    logs = np.log(series.to_numpy())
    months = series.index.month.to_numpy()
    level = logs.mean()
    season = np.array([logs[months == m].mean() - level for m in range(1, 13)])
    season -= season.mean()
    deviation = logs - level - season[months - 1]
    before, after = deviation[:-1], deviation[1:]
    pull = float(before @ after / (before @ before))
    shock = float((after - pull * before).std(ddof=1))
    return PriceModel(level=float(level), season=season, pull=pull, shock=shock)


def price_states(model, states=STATES, span=SPAN):
    """Tauchen's method: a grid of prices and the chances of moving between them."""
    edge = span * model.resting_spread
    grid = np.linspace(-edge, edge, states)
    half = (grid[1] - grid[0]) / 2
    transition = np.empty((states, states))
    for i, here in enumerate(grid):
        centre = model.pull * here
        upper = norm.cdf((grid + half - centre) / model.shock)
        lower = norm.cdf((grid - half - centre) / model.shock)
        row = upper - lower
        row[0], row[-1] = upper[0], 1 - lower[-1]
        transition[i] = row / row.sum()
    return grid, transition


def resting_chances(transition, rounds=500):
    """Where the price spends its time in the long run."""
    spread = np.full(len(transition), 1 / len(transition))
    for _ in range(rounds):
        spread = spread @ transition
    return spread


def solve_policy(model, cavern=Cavern(), states=STATES):
    """Work backwards through the gas year for the best plan under the model.

    Returns the plan itself and what the model reckons the cavern is worth,
    starting empty in April, averaged over where the price might be.
    """
    grid, transition = price_states(model, states)
    prices = np.array([model.price(m, grid) for m in GAS_YEAR])   # month, state
    levels = cavern.levels
    value = np.zeros((MONTHS_IN_YEAR + 1, levels, states))
    value[MONTHS_IN_YEAR] = cavern.handback(
        np.arange(levels)[:, None], prices[-1][None, :]
    )
    plan = np.zeros((MONTHS_IN_YEAR, levels, states), dtype=int)

    for month in range(MONTHS_IN_YEAR - 1, -1, -1):
        future = value[month + 1] @ transition.T        # level, state
        for level in range(levels):
            options = cavern.moves(level)
            volume = (options - level) * cavern.step()
            # money now: one row per option, one column per price state
            now = -volume[:, None] * prices[month][None, :] - np.abs(volume)[:, None] * cavern.cost
            totals = now + future[options]
            best = np.argmax(totals, axis=0)
            plan[month, level] = options[best]
            value[month, level] = totals[best, np.arange(states)]

    worth = float(value[0, 0] @ resting_chances(transition))
    return plan, worth, grid


def to_states(model, year_prices, grid):
    """Which price state each month of a real year sat closest to."""
    deviations = [
        np.log(price) - model.level - model.season[month - 1]
        for price, month in zip(year_prices, GAS_YEAR)
    ]
    return [int(np.argmin(np.abs(grid - d))) for d in deviations]


def follow(model, year_prices, plan, grid, cavern=Cavern()):
    """Run the model's plan through a real year at the prices that happened."""
    states = to_states(model, year_prices, grid)
    level, total, path = 0, 0.0, [0]
    for month in range(MONTHS_IN_YEAR):
        nxt = int(plan[month, level, states[month]])
        total += cavern.cash(level, nxt, year_prices[month])
        level = nxt
        path.append(level)
    total += cavern.handback(level, year_prices[-1])
    return total, path
