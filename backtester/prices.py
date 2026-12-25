"""Load prices and repair the few errors listed in data/price_fixes.csv."""

import pandas as pd

from backtester.download import get_prices

EXTRA_DAYS = 40  # start a little early so the first month has a signal date before it


def fix_known_errors(prices, fixes):
    """Rescale the older prices so the return on the bad day equals the true return."""
    prices = prices.copy()
    for fix in fixes.itertuples():
        day = pd.Timestamp(fix.date)
        if fix.ticker not in prices.columns or day not in prices.index:
            continue
        before = prices.index < day
        previous_price = prices.loc[before, fix.ticker].iloc[-1]
        correct_previous = prices.loc[day, fix.ticker] / (1 + fix.true_return)
        prices.loc[before, fix.ticker] *= correct_previous / previous_price
    return prices


def load_prices(universe, config):
    """Return (stock prices with one column per company, benchmark prices)."""
    listed = universe[universe["ticker"] != ""]
    tickers = list(listed["ticker"])
    benchmark = config["benchmark"]
    start = pd.Timestamp(config["dates"]["start"]) - pd.Timedelta(days=EXTRA_DAYS)
    prices = get_prices(tickers + [benchmark], start, config["dates"]["end"])
    prices = fix_known_errors(prices, pd.read_csv("data/price_fixes.csv"))
    stocks = prices[tickers].set_axis(listed["company"], axis=1)
    return stocks, prices[benchmark]
