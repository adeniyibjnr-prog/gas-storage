import numpy as np
import pandas as pd
import pytest

from storage.facility import (
    MONTHS_IN_YEAR, Cavern, perfect_foresight, run_plan, seasonal_plan,
)
from storage.model import (
    PriceModel, calibrate, price_states, resting_chances, solve_policy,
)
from storage.prices import gas_years, monthly
from storage.study import STRATEGIES, paired_difference, walk_forward

FLAT = np.full(MONTHS_IN_YEAR, 4.0)
SEASONAL = np.array([2.0] * 7 + [6.0] * 5)      # cheap April to October, dear after


def test_the_cavern_respects_its_rate_limits():
    cavern = Cavern(injection_limit=1 / 5, withdrawal_limit=1 / 2)
    step = cavern.step()
    for level in range(cavern.levels):
        options = cavern.moves(level)
        assert options.min() >= 0 and options.max() <= cavern.levels - 1
        assert (options - level).max() * step <= cavern.injection_limit + 1e-9
        assert (level - options).max() * step <= cavern.withdrawal_limit + 1e-9


def test_buying_costs_and_selling_earns():
    cavern = Cavern()
    assert cavern.cash(0, 1, 4.0) < 0          # filling up pays out
    assert cavern.cash(1, 0, 4.0) > 0          # emptying takes money in
    # A round trip at one price must lose exactly the handling cost, twice.
    there = cavern.cash(0, 1, 4.0)
    back = cavern.cash(1, 0, 4.0)
    assert there + back == pytest.approx(-2 * cavern.step() * cavern.cost)


def test_nothing_beats_perfect_foresight():
    cavern = Cavern()
    prices = np.array([3.0, 2.4, 2.8, 5.2, 4.1, 2.2, 3.3, 7.9, 6.0, 4.4, 3.1, 2.9])
    best = perfect_foresight(prices, cavern)[0]
    rng = np.random.default_rng(0)
    plans = [seasonal_plan(cavern)]
    for _ in range(30):
        plan = np.zeros((MONTHS_IN_YEAR, cavern.levels), dtype=int)
        for month in range(MONTHS_IN_YEAR):
            for level in range(cavern.levels):
                plan[month, level] = rng.choice(cavern.moves(level))
        plans.append(plan)
    for plan in plans:
        assert run_plan(prices, plan, cavern)[0] <= best + 1e-9


def test_a_flat_price_is_worth_nothing():
    """With no spread to capture, the best plan is to leave it shut."""
    assert perfect_foresight(FLAT, Cavern())[0] == pytest.approx(0.0, abs=1e-9)


def test_a_clean_spread_is_worth_what_it_should_be():
    """Free to run, able to fill and empty fully: the whole $4 spread, once."""
    cavern = Cavern(injection_limit=1.0, withdrawal_limit=1.0, cost=0.0)
    assert perfect_foresight(SEASONAL, cavern)[0] == pytest.approx(4.0, abs=1e-9)
    dear = Cavern(injection_limit=1.0, withdrawal_limit=1.0, cost=3.0)
    assert dear.cost * 2 > 4.0 and perfect_foresight(SEASONAL, dear)[0] == pytest.approx(0.0)


def test_calibration_finds_parameters_it_was_given():
    rng = np.random.default_rng(3)
    months = pd.date_range("1990-01-01", periods=1200, freq="MS")
    season = np.array([0.2, 0.1, 0, -0.1, -0.2, -0.2, -0.1, -0.1, 0, 0.1, 0.1, 0.2])
    season = season - season.mean()
    deviation, values = 0.0, []
    for when in months:
        deviation = 0.9 * deviation + rng.normal(0, 0.1)
        values.append(np.exp(1.5 + season[when.month - 1] + deviation))
    found = calibrate(pd.Series(values, index=months))
    assert found.level == pytest.approx(1.5, abs=0.1)
    assert found.pull == pytest.approx(0.9, abs=0.05)
    assert found.shock == pytest.approx(0.1, abs=0.02)
    np.testing.assert_allclose(found.season, season, atol=0.05)


def test_the_price_grid_is_a_proper_set_of_chances():
    model = calibrate()
    grid, transition = price_states(model)
    np.testing.assert_allclose(transition.sum(axis=1), 1.0)
    assert (transition >= 0).all()
    resting = resting_chances(transition)
    np.testing.assert_allclose(resting @ transition, resting, atol=1e-8)
    assert grid[0] < 0 < grid[-1]


def test_the_plan_is_worth_more_than_doing_nothing():
    model = calibrate()
    plan, worth, _ = solve_policy(model, Cavern())
    assert worth > 0
    assert plan.shape == (MONTHS_IN_YEAR, Cavern().levels, len(price_states(model)[0]))


def test_each_year_is_planned_without_seeing_the_future():
    """Change the prices from 2015 on; every earlier year's plan must not move."""
    series = monthly()
    changed = series.copy()
    changed["2015-01-01":] *= 1.8
    before = walk_forward(series=series)
    after = walk_forward(series=changed)
    for year in before:
        if year < 2014:     # the 2014 gas year runs into March 2015
            assert before[year]["promised"] == pytest.approx(after[year]["promised"])
            assert before[year][STRATEGIES[2]] == pytest.approx(after[year][STRATEGIES[2]])
    assert before[2015]["promised"] != pytest.approx(after[2015]["promised"])


def test_the_interval_brackets_the_average():
    rows = walk_forward()
    gap = paired_difference(rows, STRATEGIES[2], STRATEGIES[0])
    assert gap["low"] < gap["mean"] < gap["high"]
    assert gap["years"] == len(rows)


def test_gas_years_are_whole_and_start_in_april():
    years = gas_years()
    assert all(len(prices) == 12 for prices in years.values())
    assert len(years) > 20
