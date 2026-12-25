# SECeval: how much does look-ahead bias help a backtest?

A backtest cheats if it uses numbers that were not public yet. This project runs the same
strategy twice, changing only one thing:

- **Point-in-time (honest):** on each date, use only 10-K and 10-K/A filings made *before* that date.
- **Cheating:** use the final restated numbers, starting from the day the fiscal year ended.

The strategy ranks large US companies by gross profitability (gross profit / total assets). Each
month it buys the top 20% and shorts the bottom 20%, with equal weights and 10 bps cost per dollar traded.

## Results

Every number in this section is written by `run_all.py`.

<!-- RESULTS START -->
<!-- RESULTS END -->

![Growth of $1](results/growth.png)

![Random signals](results/random_signals.png)

## What I conclude

- Cheating looked better in both periods, but the gap was small and could be luck. With one slow
  signal and about seventy companies, this test cannot prove that look-ahead bias matters here.
- The strategy worked in the years used for development and lost badly afterwards. The loss came
  mainly from shorting low-margin companies, such as steel makers and manufacturers, that then rose a lot.
- Choosing the best settings on the early years did not rescue it later.
- Being wrong about the strategy mattered far more than the cheating did.

The rules were committed to git before the 2019+ data was first run.

## How to rerun

Needs Python 3.13. The first run downloads the data, which takes a few minutes. Later runs use the saved copy.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then add your name and email; the SEC asks for them
python run_all.py           # every table, both charts and the results above
python -m pytest            # tests
```

While developing, use `python run_all.py --train-only`, which stops at the end of 2018.
Delete `data/raw` to download everything again.

## How it works

| File | Job |
|---|---|
| `config.yaml` | Every setting: dates, XBRL tags, signal, costs |
| `backtester/download.py` | Download from the SEC and Yahoo, and cache |
| `backtester/universe.py` | Choose the companies using only filings made before 2012 |
| `backtester/clean.py` | Raw JSON to one table; keeps every filed version of a number |
| `backtester/asof.py` | `get_value_as_of`: what was public on a given day? |
| `backtester/cheating.py` | The deliberate mistake |
| `backtester/signals.py` | Scores for each company and month |
| `backtester/prices.py`, `portfolio.py`, `metrics.py` | Prices, holdings, returns, performance |
| `backtester/experiment.py` | Settings search, honest against cheating, random signals |
| `backtester/quality.py`, `charts.py`, `report.py` | Data report, charts, README numbers |

**Timing:** the signal uses filings from before the last trading day of the month. The trade happens at
the next day's close, so the first return earned is the day after that.

**A new signal** needs only new `fields` and `signal` entries in `config.yaml`. For example, return on
assets is `numerator_options: [{net_income: 1}]` plus a `net_income` field with the tag `NetIncomeLoss`.

## Limitations

- **Survivorship bias.** Companies were chosen with 2011 information, including ones that later died, but
  Yahoo has no prices for most of those. They are listed in `data/universe.csv` without a ticker and are
  never traded.
- **Choice of companies.** They are the largest by tagged revenue. Exxon and General Motors are missing
  because they had no usable standard revenue tag before 2012.
- **Missing gross profit.** Utilities, airlines, railroads and others do not report a cost of revenue, so
  they get no score. From 2019 some companies split the number in a way this SEC data does not include.
- **Hand-made corrections.** `data/manual_fixes.csv`, `data/partial_costs.csv` and `data/price_fixes.csv`
  each give a reason for every row. They apply to both versions.
- **"Restated" is broad.** It includes companies rewriting old years after a spin-off, not only corrected
  errors. Sometimes only revenue or only cost was rewritten, and then the cheating version mixes the two.
- **Costs are simple.** There is no fee for borrowing shares to short, no market impact and no interest on
  cash. Sharpe ratios do not subtract a risk-free rate.
- **Few stocks.** Each side holds about a dozen companies, so single stocks matter a lot.
- **Data can change.** Yahoo and the SEC can revise their data, so a fresh download may differ slightly.
