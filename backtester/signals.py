"""Turn accounting numbers into one score per company per date."""

import pandas as pd

from backtester.asof import get_value_as_of


def score_company(facts, company, date, signal):
    """Return (score, period_end) for one company on one date, or None if data is missing."""
    bottom = get_value_as_of(facts, company, signal["denominator"], date)
    if bottom is None or bottom["value"] <= 0:
        return None
    for option in signal["numerator_options"]:
        top = add_fields(facts, company, date, option, bottom["period_end"])
        if top is not None:
            return top / bottom["value"], bottom["period_end"]
    return None


def add_fields(facts, company, date, option, period_end):
    """Add up weight * value. Every number must describe the same fiscal year."""
    total = 0
    for field, weight in option.items():
        row = get_value_as_of(facts, company, field, date)
        if row is None or row["period_end"] != period_end:
            return None
        total += weight * row["value"]
    return total


def build_signal_table(facts, companies, dates, signal):
    """One row per date, one column per company, NaN where there is no usable score."""
    table = pd.DataFrame(index=dates, columns=companies, dtype=float)
    for company, company_facts in facts.groupby("company"):
        rows_known_before = 0
        latest = None
        for date in dates:
            # A score can only change when something new became available.
            rows_known = (company_facts["available"] < date).sum()
            if rows_known != rows_known_before:
                latest = score_company(company_facts, company, date, signal)
                rows_known_before = rows_known
            if latest is None:
                continue
            score, period_end = latest
            if (date - period_end).days <= signal["max_age_days"]:
                table.loc[date, company] = score
    return table
