# Gas Storage

A salt cavern holds natural gas. Fill it through the cheap summer, empty it through the expensive winter, hand it back empty in March. Working out the best way to do that is a clean dynamic programming problem with a definite answer.

Then you run the answer through twenty-four real gas years.

**[Try it live](https://adeniyibjnr-prog.github.io/gas-storage/)**: change the cavern's speed and running costs and watch every number recompute.

[![The live page: year by year results for a gas storage cavern](docs/preview.png)](https://adeniyibjnr-prog.github.io/gas-storage/)

## What it found

Dollars per MMBtu of working capacity per gas year, 2002–03 to 2025–26. The price model is refitted every April on prices that had already happened, so no plan has seen the year it is trading.

| How the cavern is run | Earned a year | 95% range for the gain over doing nothing |
|---|---:|---|
| Leave it shut | $0.00 | — |
| Fill in summer, sell in winter | $0.10 | −$0.46 to +$0.57 |
| Plan from a price model | $0.27 | −$0.12 to +$0.65 |
| Perfect foresight | $1.18 | clears zero comfortably |

**1. The model's promise held up.** Before each year it said the cavern was worth $0.30 on average; over the 24 years the plan actually earned $0.27. That is rarer than it sounds, and it is the one place in this portfolio where a fitted model did roughly what it claimed.

**2. And it still cannot be shown to beat an empty cavern.** It lost money in 9 of the 24 years, from −$1.54 to +$2.12, and resampling whole years puts the true average somewhere between −$0.12 and +$0.65. Twenty-four years is a sample of twenty-four.

**3. The rule of thumb is dangerous, not just worse.** Filling every summer regardless of price earned $0.10 on average, but lost $4.00 in 2008–09 and $2.80 in 2022–23, when gas was dear in summer and cheap by spring. A rule with no prices in it cannot refuse a bad trade.

**4. Most of the theoretical value needs a crystal ball.** Perfect foresight earns four times as much. That gap is not a modelling failure to be closed; it is the part of the spread that is only visible afterwards.

## Run it

Needs Python 3.10 or newer.

```sh
git clone https://github.com/adeniyibjnr-prog/gas-storage
cd gas-storage
pip install -e '.[dev]'
python -m storage     # every number above, in about a second
pytest
```

`python -m storage --export docs/data.js` rebuilds the web page's data, and `python scripts/update_data.py` refetches prices.

## How it works

**The cavern.** Working capacity is 1, tracked on 21 levels. By default it fills in six months, empties in three, and costs 5 cents per MMBtu each way for fuel and handling. Gas left in at the end is sold back at half price, so failing to empty it is a loss rather than a windfall.

**The price model.** Monthly log price equals a constant, plus a twelve-month seasonal shape, plus a mean-reverting deviation fitted as an AR(1). The deviation is discretised onto 25 states by Tauchen's method, which turns it into a Markov chain the planner can take expectations over.

**The plan.** Backward induction over month, fill level and price state. At each point, take the decision maximising money now plus expected value later.

**The honest part.** For the gas year starting April 2015, the model is fitted on monthly prices up to March 2015 and nothing after. A test changes every price from 2015 onwards and checks that no earlier year's plan or valuation moves by a cent.

**Is any of it real?** Differences between strategies are resampled over whole gas years, 5,000 times, keeping each year's outcomes paired.

**The page.** It redoes the same dynamic programme in the browser when you move a slider, working from the exported price grids and transition matrices. It agrees with the Python to within a twentieth of a cent.

| File | Contents |
|---|---|
| `storage/prices.py` | Henry Hub prices, monthly and by gas year |
| `storage/facility.py` | the cavern, the seasonal rule, perfect foresight |
| `storage/model.py` | price model, Tauchen discretisation, the plan |
| `storage/study.py` | walk-forward backtest and resampling |

## Limits

- **Spot prices only.** Real storage is valued and hedged against the forward curve, where a good share of the spread can be locked in on day one. Everything here is the part you cannot lock in, which is why the numbers are modest and the uncertainty is large.
- **A monthly decision.** Real operators act daily and can catch cold snaps this misses entirely.
- **No ratchets.** Real caverns inject more slowly when nearly full and withdraw more slowly when nearly empty. Both limits are flat here.
- **One price, no basis.** Henry Hub is not the price at any particular cavern.
- **Twenty-four years spans several different gas markets** — pre-shale, the glut, and the export era. A model fitted across all of them is fitted to an average of regimes that no longer exist.

## Data

Daily Henry Hub spot prices from the US Energy Information Administration, public domain, via the [DataHub copy](https://github.com/datasets/natural-gas). Prices run from 1997 to December 2026.

## License

MIT
