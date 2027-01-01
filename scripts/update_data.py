"""Refetch daily Henry Hub natural gas prices (US EIA, public domain)."""
from pathlib import Path
from urllib.request import urlopen

SOURCE = "https://raw.githubusercontent.com/datasets/natural-gas/main/data/daily.csv"
OUT = Path(__file__).resolve().parent.parent / "data" / "henry_hub_daily.csv"

if __name__ == "__main__":
    OUT.write_bytes(urlopen(SOURCE).read())
    print(f"{OUT} updated from {SOURCE}")
