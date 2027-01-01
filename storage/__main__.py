"""python -m storage [--export docs/data.js]"""
import argparse
import json

import numpy as np

from .facility import Cavern
from .model import GAS_YEAR, calibrate, price_states, solve_policy, to_states
from .prices import MONTHS, monthly
from .study import STRATEGIES, averages, paired_difference, walk_forward


def report(rows):
    means = averages(rows)
    promised = float(np.mean([r["promised"] for r in rows.values()]))
    print(f"{len(rows)} gas years, dollars per MMBtu of working capacity a year\n")
    for name in STRATEGIES:
        print(f"   {name:<32}{means[name]:>7.3f}")
    print(f"\n   the model promised {promised:.3f} and delivered {means[STRATEGIES[2]]:.3f}")
    values = np.array([r[STRATEGIES[2]] for r in rows.values()])
    print(f"   it lost money in {(values < 0).sum()} of {len(values)} years, "
          f"worst {values.min():.2f}, best {values.max():.2f}\n")
    print("Is any of this real? Resampling whole gas years:")
    for better, worse in ((STRATEGIES[2], STRATEGIES[1]), (STRATEGIES[2], STRATEGIES[0]),
                          (STRATEGIES[1], STRATEGIES[0])):
        gap = paired_difference(rows, better, worse)
        verdict = "clear" if gap["low"] > 0 else "not provable with this much data"
        print(f"   {better} beats {worse} by {gap['mean']:+.3f} "
              f"(95% {gap['low']:+.3f} to {gap['high']:+.3f}) in "
              f"{gap['years_better']}/{gap['years']} years: {verdict}")


def export(path, rows, cavern=Cavern()):
    series = monthly()
    years = {}
    for year, row in rows.items():
        model = calibrate(series[: f"{year}-03-31"])
        grid, transition = price_states(model)
        years[str(year)] = {
            "prices": [round(float(p), 3) for p in row["prices"]],
            "gridPrices": [[round(float(model.price(m, d)), 6) for d in grid]
                           for m in GAS_YEAR],
            "transition": [[round(float(v), 9) for v in line] for line in transition],
            "states": to_states(model, row["prices"], grid),
            "promised": round(row["promised"], 3),
        }
    data = {
        "months": list(MONTHS),
        "strategies": list(STRATEGIES),
        "years": years,
        "defaults": {"injection": cavern.injection_limit, "withdrawal": cavern.withdrawal_limit,
                     "cost": cavern.cost, "levels": cavern.levels,
                     "handback": cavern.handback_share},
    }
    with open(path, "w") as handle:
        handle.write("window.STUDY=" + json.dumps(data, separators=(",", ":")) + ";\n")


def main():
    parser = argparse.ArgumentParser(prog="storage", description=__doc__)
    parser.add_argument("--export", metavar="FILE")
    args = parser.parse_args()
    rows = walk_forward()
    report(rows)
    if args.export:
        export(args.export, rows)


if __name__ == "__main__":
    main()
