"""The experiments: choose settings, compare honest with cheating, compare with luck."""

from multiprocessing import Pool

import numpy as np
import pandas as pd

from backtester.metrics import sharpe_ratio, summarize
from backtester.portfolio import get_signal_dates, run_portfolio


def backtest(scores, prices, start, end, fraction, rebalance_months, cost_bps):
    """Run one portfolio between two dates. The first signal is the month-end before `start`."""
    month_ends = get_signal_dates(prices.loc[:end].index)
    first = max(i for i, day in enumerate(month_ends) if day < pd.Timestamp(start))
    dates = month_ends[first::rebalance_months]
    return run_portfolio(scores.loc[dates, prices.columns], prices.loc[:end], fraction, cost_bps)


def try_settings(scores, prices, start, end, config):
    """Test every combination of settings, best Sharpe first."""
    rows = []
    for fraction in config["settings_to_try"]["fraction"]:
        for months in config["settings_to_try"]["rebalance_months"]:
            cost = config["portfolio"]["cost_bps"]
            daily, _ = backtest(scores, prices, start, end, fraction, months, cost)
            rows.append({
                "fraction": fraction,
                "rebalance_months": months,
                "net_sharpe": sharpe_ratio(daily["net"]),
            })
    return pd.DataFrame(rows).sort_values("net_sharpe", ascending=False).reset_index(drop=True)


def compare_versions(versions, prices, benchmark, start, end, portfolio):
    """Same engine, same settings, same dates. Only the scores differ."""
    market = benchmark.pct_change(fill_method=None)
    summary, daily_returns = {}, {}
    for name, scores in versions.items():
        daily, turnover = backtest(scores, prices, start, end, **portfolio)
        summary[name] = summarize(daily["net"], turnover, market)
        daily_returns[name] = daily["net"]
    market = market.reindex(daily["net"].index)
    summary["benchmark"] = summarize(market, pd.Series([0.0]), market)
    daily_returns["benchmark"] = market
    return pd.DataFrame(summary).T, pd.DataFrame(daily_returns)


def measure_gap(daily_returns):
    """Is the cheating advantage bigger than its own noise?"""
    gap = daily_returns["cheating"] - daily_returns["point_in_time"]
    t_stat = gap.mean() / (gap.std() / np.sqrt(len(gap)))
    return {"gap_per_year": gap.mean() * 252, "t_statistic": t_stat}


def share_different(versions, prices, start, end):
    """Share of scores where cheating changes the value by more than 1%, or creates or removes it."""
    honest = versions["point_in_time"].loc[start:end, prices.columns]
    cheating = versions["cheating"].loc[start:end, prices.columns]
    exists = honest.notna() | cheating.notna()
    same = (cheating / honest - 1).abs() <= 0.01
    return (exists & ~same).sum().sum() / exists.sum().sum()


def one_random_sharpe(job):
    """Give every company a random score that never changes, like a signal with no meaning."""
    seed, scores, prices, start, end, portfolio = job
    random_scores = np.random.default_rng(seed).random(len(scores.columns))
    fake = scores.notna() * random_scores
    fake = fake.where(scores.notna())  # only companies the real signal could also pick
    daily, _ = backtest(fake, prices, start, end, **portfolio)
    return sharpe_ratio(daily["net"])


def random_sharpes(scores, prices, start, end, portfolio, count, seed):
    jobs = [(seed + i, scores, prices, start, end, portfolio) for i in range(count)]
    with Pool() as pool:
        return np.array(pool.map(one_random_sharpe, jobs, chunksize=25))
