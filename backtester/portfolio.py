"""Turn scores into holdings and holdings into daily returns."""

import numpy as np
import pandas as pd


def get_signal_dates(days, every_months=1):
    """The last trading day of each month (or of every third month, and so on)."""
    days = pd.Series(days, index=days)
    month_ends = days.groupby([days.dt.year, days.dt.month]).max()
    return list(month_ends)[::every_months]


def choose_weights(scores, fraction):
    """Long the highest scores, short the lowest, equal weights. Each side adds up to 1."""
    ranked = scores.dropna().sort_values(kind="stable")
    count = int(len(ranked) * fraction)
    weights = pd.Series(0.0, index=scores.index)
    if count == 0:
        return weights
    weights[ranked.index[-count:]] = 1 / count
    weights[ranked.index[:count]] = -1 / count
    return weights


def hold(weights, returns):
    """Buy once and let the positions drift. Returns daily returns and the final weights."""
    growth = np.cumprod(1 + returns, axis=0)
    positions = weights * growth
    profit = (positions - weights).sum(axis=1)
    value = 1 + profit  # we start with 1 dollar
    previous_value = np.concatenate([[1.0], value[:-1]])
    return value / previous_value - 1, positions[-1] / value[-1]


def run_portfolio(signal_table, prices, fraction, cost_bps):
    """Follow the signal through time.

    The signal is computed after the close on day t. We trade at the close of
    day t+1, so the first return we earn is the one on day t+2.
    """
    days = prices.index
    returns = prices.pct_change(fill_method=None).fillna(0).to_numpy()
    trade_rows = [days.get_loc(date) + 1 for date in signal_table.index]
    period_ends = trade_rows[1:] + [len(days) - 1]

    old_weights = np.zeros(len(prices.columns))
    daily, turnover = [], []
    for date, start, end in zip(signal_table.index, trade_rows, period_ends):
        if start >= end:
            continue  # no days left to hold the portfolio
        has_price = prices.loc[date].notna()
        scores = signal_table.loc[date].where(has_price)
        new_weights = choose_weights(scores, fraction).to_numpy()

        traded = np.abs(new_weights - old_weights).sum()
        gross, old_weights = hold(new_weights, returns[start + 1:end + 1])
        net = gross.copy()
        net[0] -= traded * cost_bps / 10_000

        turnover.append((days[start], traded))
        daily.append(np.column_stack([gross, net]))

    daily = np.concatenate(daily)
    first_day = trade_rows[0] + 1
    held_days = days[first_day:first_day + len(daily)]
    return pd.DataFrame(daily, index=held_days, columns=["gross", "net"]), pd.Series(dict(turnover))
