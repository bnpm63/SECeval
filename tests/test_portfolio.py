import numpy as np
import pandas as pd
import pytest

from backtester.portfolio import choose_weights, get_signal_dates, hold, run_portfolio


def test_long_top_short_bottom_equal_weights():
    scores = pd.Series({"A": 5, "B": 4, "C": 3, "D": 2, "E": 1, "F": np.nan}, dtype=float)
    weights = choose_weights(scores, 0.4)
    assert weights.to_dict() == {"A": 0.5, "B": 0.5, "C": 0, "D": -0.5, "E": -0.5, "F": 0}


def test_signal_dates_are_last_trading_days():
    days = pd.bdate_range("2020-01-01", "2020-03-31")
    assert get_signal_dates(days) == [pd.Timestamp(d) for d in ["2020-01-31", "2020-02-28", "2020-03-31"]]


def test_hold_long_short():
    # Long gains 10%, short falls 10%: profit is 20 cents on 1 dollar.
    daily, final = hold(np.array([1.0, -1.0]), np.array([[0.10, -0.10]]))
    assert daily[0] == pytest.approx(0.20)
    assert final == pytest.approx([1.1 / 1.2, -0.9 / 1.2])


def make_prices(jump_day):
    """Stock A doubles on one day. Everything else is flat."""
    days = pd.bdate_range("2020-01-27", periods=10)
    prices = pd.DataFrame(100.0, index=days, columns=["A", "B"])
    prices.loc[prices.index >= days[jump_day], "A"] = 200.0
    return prices


@pytest.mark.parametrize("jump_day, expected", [
    (4, 0.0),  # signal day: too late to profit from it
    (5, 0.0),  # trade day: we buy at this day's close, after the jump
    (6, 1.0),  # first day we actually hold the stock
])
def test_no_profit_before_the_trade(jump_day, expected):
    prices = make_prices(jump_day)
    signal = pd.DataFrame({"A": [2.0], "B": [1.0]}, index=[prices.index[4]])
    daily, _ = run_portfolio(signal, prices, fraction=0.5, cost_bps=0)
    assert daily["net"].sum() == pytest.approx(expected)


def test_costs_are_charged_on_every_dollar_traded():
    prices = make_prices(jump_day=0)
    signal = pd.DataFrame({"A": [2.0], "B": [1.0]}, index=[prices.index[4]])
    daily, turnover = run_portfolio(signal, prices, fraction=0.5, cost_bps=10)
    assert turnover.iloc[0] == pytest.approx(2.0)          # 1 dollar long, 1 dollar short
    assert daily["net"].sum() == pytest.approx(-0.002)     # 2 dollars * 0.10%


def test_stock_without_a_price_is_not_bought():
    prices = make_prices(jump_day=0).assign(C=np.nan)
    signal = pd.DataFrame({"A": [2.0], "B": [1.0], "C": [9.0]}, index=[prices.index[4]])
    _, turnover = run_portfolio(signal, prices, fraction=0.5, cost_bps=0)
    daily, _ = run_portfolio(signal[["A", "B"]], prices[["A", "B"]], fraction=0.5, cost_bps=0)
    assert turnover.iloc[0] == pytest.approx(2.0)
    assert len(daily) == 4
