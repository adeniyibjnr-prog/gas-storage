"""A gas cavern: what it can do, and what a plan is worth on known prices."""
from dataclasses import dataclass

import numpy as np

MONTHS_IN_YEAR = 12


@dataclass(frozen=True)
class Cavern:
    """Everything is a fraction of working capacity, per month.

    Defaults are in the usual range for a salt cavern: it can be filled in
    about six months and emptied in about three, and a little gas is burned
    or lost each time it moves.
    """
    injection_limit: float = 1 / 6
    withdrawal_limit: float = 1 / 3
    cost: float = 0.05          # dollars per MMBtu moved, either direction
    levels: int = 21            # how finely the inventory is tracked
    handback_share: float = 0.5  # what is paid for gas left in at the end

    @property
    def grid(self):
        return np.linspace(0, 1, self.levels)

    def step(self):
        return 1 / (self.levels - 1)

    def moves(self, level):
        """Inventory levels reachable next month from this one, as indices."""
        step = self.step()
        lowest = max(0, level - int(round(self.withdrawal_limit / step + 1e-9)))
        highest = min(self.levels - 1, level + int(round(self.injection_limit / step + 1e-9)))
        return np.arange(lowest, highest + 1)

    def cash(self, level, nxt, price):
        """Money in this month: selling earns, buying costs, moving costs."""
        volume = (nxt - level) * self.step()
        return -volume * price - abs(volume) * self.cost

    def handback(self, level, price):
        """The lease says hand it back empty. Gas still in it is sold at a
        penalty, so leaving gas behind is a loss rather than a free gift."""
        return np.asarray(level) * self.step() * price * self.handback_share


def perfect_foresight(prices, cavern=Cavern()):
    """The best possible plan if the whole year's prices were known in advance.

    An upper bound nobody can reach, worked out by dynamic programming
    backwards from an empty cavern.
    """
    levels = cavern.levels
    value = np.empty((MONTHS_IN_YEAR + 1, levels))
    value[MONTHS_IN_YEAR] = cavern.handback(np.arange(levels), prices[-1])
    choice = np.zeros((MONTHS_IN_YEAR, levels), dtype=int)
    for month in range(MONTHS_IN_YEAR - 1, -1, -1):
        for level in range(levels):
            options = cavern.moves(level)
            totals = cavern.cash(level, options, prices[month]) + value[month + 1, options]
            best = int(np.argmax(totals))
            value[month, level] = totals[best]
            choice[month, level] = options[best]
    return value[0, 0], choice


def seasonal_plan(cavern=Cavern()):
    """What the industry does without any model: fill in summer, sell in winter."""
    choice = np.zeros((MONTHS_IN_YEAR, cavern.levels), dtype=int)
    for month in range(MONTHS_IN_YEAR):
        for level in range(cavern.levels):
            options = cavern.moves(level)
            choice[month, level] = options[-1] if month < 7 else options[0]
    return choice


def run_plan(prices, choice, cavern=Cavern(), start=0):
    """Follow a plan through one year and add up the money."""
    level, total, path = start, 0.0, [start]
    for month in range(MONTHS_IN_YEAR):
        nxt = int(choice[month, level])
        total += cavern.cash(level, nxt, prices[month])
        level = nxt
        path.append(level)
    total += cavern.handback(level, prices[-1])
    return total, path
