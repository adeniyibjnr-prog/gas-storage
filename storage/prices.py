"""Henry Hub prices, by month and by gas year."""
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "henry_hub_daily.csv"
MONTHS = ("Apr", "May", "Jun", "Jul", "Aug", "Sep",
          "Oct", "Nov", "Dec", "Jan", "Feb", "Mar")


def load_daily(path=DEFAULT_PATH):
    daily = pd.read_csv(path, parse_dates=["Date"], index_col="Date")["Price"]
    return daily.sort_index().dropna()


def monthly(daily=None):
    """Average price for each calendar month, in dollars per million Btu."""
    daily = load_daily() if daily is None else daily
    return daily.resample("MS").mean().dropna()


def gas_years(series=None):
    """Split into gas years, which run April to March, keeping whole ones only.

    A storage lease is written over a gas year: fill through the summer,
    empty through the winter, hand it back empty.
    """
    series = monthly() if series is None else series
    years = {}
    for start in range(series.index[0].year, series.index[-1].year + 1):
        window = series[f"{start}-04-01":f"{start + 1}-03-01"]
        if len(window) == 12:
            years[start] = window.to_numpy()
    return years
