import pandas as pd

from backtester.asof import get_value_as_of
from helpers import make_facts

# These are Apple's real numbers (in millions). The 2009 year was restated in a 10-K/A.
FACTS = make_facts([
    ("AAPL", "gross_profit", "2009-09-26", "2009-10-27", 13140),
    ("AAPL", "gross_profit", "2009-09-26", "2010-01-25", 17222),
    ("AAPL", "gross_profit", "2010-09-25", "2010-10-27", 25684),
])


def value_on(day, company="AAPL", field="gross_profit"):
    row = get_value_as_of(FACTS, company, field, pd.Timestamp(day))
    return None if row is None else row["value"]


def test_before_filing_nothing_is_known():
    # The year is over, but the report is not out yet.
    assert value_on("2009-10-01") is None


def test_filing_day_itself_is_too_early():
    assert value_on("2009-10-27") is None


def test_after_filing_the_number_is_known():
    assert value_on("2009-10-28") == 13140


def test_restatement_only_counts_once_filed():
    assert value_on("2010-01-25") == 13140
    assert value_on("2010-01-26") == 17222


def test_newer_year_replaces_older_year():
    assert value_on("2010-10-28") == 25684


def test_late_correction_of_an_old_year_does_not_hide_the_new_year():
    facts = make_facts([
        ("X", "total_assets", "2010-12-31", "2011-02-01", 100),
        ("X", "total_assets", "2009-12-31", "2011-06-01", 90),
    ])
    assert get_value_as_of(facts, "X", "total_assets", pd.Timestamp("2012-01-01"))["value"] == 100


def test_missing_data_returns_none():
    assert value_on("2015-01-01", company="NOPE") is None
    assert value_on("2015-01-01", field="total_assets") is None
