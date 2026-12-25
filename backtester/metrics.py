"""Performance numbers. All of them start from a series of daily returns."""

import numpy as np

TRADING_DAYS = 252


def annual_return(returns):
    """The steady yearly rate that gives the same final wealth."""
    growth = (1 + returns).prod()
    return growth ** (TRADING_DAYS / len(returns)) - 1


def annual_volatility(returns):
    return returns.std() * np.sqrt(TRADING_DAYS)


def sharpe_ratio(returns):
    """Average return divided by risk. No risk-free rate is subtracted."""
    return returns.mean() / returns.std() * np.sqrt(TRADING_DAYS)


def max_drawdown(returns):
    """The worst fall from a previous high, as a negative number."""
    wealth = (1 + returns).cumprod()
    peak = wealth.cummax().clip(lower=1)  # the starting dollar also counts as a high
    return (wealth / peak - 1).min()


def beta(returns, market_returns):
    """How much the portfolio tends to move when the market moves 1%."""
    market_returns = market_returns.reindex(returns.index)
    return returns.cov(market_returns) / market_returns.var()


def annual_turnover(turnover, returns):
    """Dollars traded per year for each dollar invested. Buys and sells both count."""
    years = len(returns) / TRADING_DAYS
    return turnover.sum() / years


def summarize(returns, turnover, market_returns):
    return {
        "annual_return": annual_return(returns),
        "volatility": annual_volatility(returns),
        "sharpe": sharpe_ratio(returns),
        "max_drawdown": max_drawdown(returns),
        "annual_turnover": annual_turnover(turnover, returns),
        "beta": beta(returns, market_returns),
    }
