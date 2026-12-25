import pandas as pd
import pytest

from backtester.cheating import make_cheating_facts
from backtester.signals import build_signal_table
from helpers import make_facts

SIGNAL = {
    "numerator_options": [{"gross_profit": 1}, {"revenue": 1, "cost_of_revenue": -1}],
    "denominator": "total_assets",
    "max_age_days": 550,
}


def score(facts, day, signal=SIGNAL):
    table = build_signal_table(facts, ["X"], [pd.Timestamp(day)], signal)
    value = table.iloc[0, 0]
    return None if pd.isna(value) else value


def year(field, value, end="2010-12-31", filed="2011-02-01"):
    return ("X", field, end, filed, value)


def test_gross_profit_over_assets():
    facts = make_facts([year("gross_profit", 40), year("total_assets", 200)])
    assert score(facts, "2011-03-01") == pytest.approx(0.2)


def test_falls_back_to_revenue_minus_cost():
    facts = make_facts([year("revenue", 100), year("cost_of_revenue", 70), year("total_assets", 200)])
    assert score(facts, "2011-03-01") == pytest.approx(0.15)


def test_numbers_from_different_years_are_never_mixed():
    facts = make_facts([
        year("gross_profit", 40, end="2009-12-31", filed="2010-02-01"),
        year("total_assets", 200),
    ])
    assert score(facts, "2011-03-01") is None


def test_old_accounts_are_ignored():
    facts = make_facts([year("gross_profit", 40), year("total_assets", 200)])
    assert score(facts, "2013-01-01") is None


def test_a_new_signal_needs_only_new_settings():
    signal = {"numerator_options": [{"net_income": 1}], "denominator": "total_assets", "max_age_days": 550}
    facts = make_facts([year("net_income", 10), year("total_assets", 200)])
    assert score(facts, "2011-03-01", signal) == pytest.approx(0.05)


def test_cheating_sees_the_final_number_before_it_was_filed():
    facts = make_facts([
        year("gross_profit", 40),
        year("total_assets", 200),
        year("gross_profit", 60, filed="2012-02-01"),  # restated a year later
    ])
    assert score(facts, "2011-01-15") is None
    assert score(facts, "2011-03-01") == pytest.approx(0.2)

    cheating = make_cheating_facts(facts)
    assert score(cheating, "2011-01-15") == pytest.approx(0.3)
    assert len(facts) == 3  # the honest table was not touched


def test_table_updates_only_after_each_filing():
    facts = make_facts([
        year("gross_profit", 40), year("total_assets", 200),
        year("gross_profit", 60, end="2011-12-31", filed="2012-02-01"),
        year("total_assets", 200, end="2011-12-31", filed="2012-02-01"),
    ])
    dates = [pd.Timestamp(d) for d in ["2011-01-31", "2011-02-28", "2012-01-31", "2012-02-29", "2013-12-31"]]
    table = build_signal_table(facts, ["X"], dates, SIGNAL)
    assert list(table["X"].fillna(-1)) == pytest.approx([-1, 0.2, 0.2, 0.3, -1])
