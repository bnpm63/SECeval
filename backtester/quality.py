"""Data quality report: what do we have, what is missing, what looks odd?"""

import pandas as pd

from backtester.asof import get_value_as_of


def coverage_by_year(universe, facts, scores, prices, signal):
    """How many companies are usable at the end of June each year."""
    main_field = list(signal["numerator_options"][0])[0]
    rows = []
    for year in sorted(set(scores.index.year)):
        dates = [d for d in scores.index if d.year == year and d.month == 6]
        if not dates:
            continue
        date = dates[0]
        has_signal = scores.loc[date].dropna().index
        priced = prices.loc[date].dropna().index
        usable = [c for c in has_signal if c in priced]
        direct = [c for c in usable if uses_first_formula(facts, c, main_field, signal["denominator"], date)]
        rows.append({
            "year": year,
            "in_universe": len(universe),
            "has_price": len(priced),
            "has_signal": len(has_signal),
            "usable": len(usable),
            "first_formula": len(direct),
            "fallback_formula": len(usable) - len(direct),
        })
    return pd.DataFrame(rows)


def uses_first_formula(facts, company, field, denominator, date):
    """True if the first formula was used, not the fallback."""
    top = get_value_as_of(facts, company, field, date)
    bottom = get_value_as_of(facts, company, denominator, date)
    return top is not None and top["period_end"] == bottom["period_end"]


def restatements(facts):
    """How often does the last filed version differ from the first one?"""
    ordered = facts.sort_values(["filed", "accession"])
    groups = ordered.groupby(["field", "company", "period_end"])["value"]
    table = pd.DataFrame({"first": groups.first(), "last": groups.last(), "filings": groups.size()})
    table = table[table["filings"] > 1]
    table["change"] = (table["last"] / table["first"] - 1).abs()
    return table.groupby("field").agg(
        numbers_filed_more_than_once=("change", "size"),
        share_changed=("change", lambda c: (c > 0).mean()),
        share_changed_over_1pct=("change", lambda c: (c > 0.01).mean()),
        share_changed_over_10pct=("change", lambda c: (c > 0.10).mean()),
    ).reset_index()


def filing_delay(facts):
    """Days between the end of the year and the first filing."""
    first = facts.groupby(["company", "period_end"])["filed"].min().reset_index()
    newest_known = first.groupby("company")["period_end"].cummax()
    first = first[first["period_end"] == newest_known]
    delay = (first["filed"] - first["period_end"]).dt.days
    return delay[delay < 366]  # the first XBRL filing also contains older years

