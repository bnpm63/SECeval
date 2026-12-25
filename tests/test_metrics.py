import numpy as np
import pandas as pd
import pytest

from backtester import metrics
from backtester.prices import fix_known_errors


def test_annual_return_of_one_year():
    returns = pd.Series([0.0] * 251 + [0.10])
    assert metrics.annual_return(returns) == pytest.approx(0.10)


def test_sharpe_is_mean_over_risk():
    returns = pd.Series([0.01, -0.01, 0.02, 0.0])
    expected = 0.005 / np.std(returns, ddof=1) * np.sqrt(252)
    assert metrics.sharpe_ratio(returns) == pytest.approx(expected)


def test_drawdown_counts_a_loss_on_the_first_day():
    assert metrics.max_drawdown(pd.Series([-0.10, 0.05])) == pytest.approx(-0.10)
    assert metrics.max_drawdown(pd.Series([1.0, -0.5, 0.1])) == pytest.approx(-0.5)


def test_beta_of_a_double_market_position_is_two():
    market = pd.Series([0.01, -0.02, 0.03])
    assert metrics.beta(2 * market, market) == pytest.approx(2)


def test_price_fix_changes_only_the_bad_day():
    days = pd.bdate_range("2020-01-01", periods=4)
    prices = pd.DataFrame({"X": [100.0, 110.0, 220.0, 231.0]}, index=days)
    fixes = pd.DataFrame({"ticker": ["X"], "date": [str(days[2].date())], "true_return": [0.10]})
    returns = fix_known_errors(prices, fixes)["X"].pct_change()
    assert list(returns[1:]) == pytest.approx([0.10, 0.10, 0.05])
