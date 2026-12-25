"""Turn raw SEC JSON into one tidy table: one row per number per filing.

We never overwrite a number. If a company reports the same period in three
filings, the table has three rows with three filed dates.
"""

from datetime import date

import pandas as pd

from backtester.download import get_company_facts

FORMS = ["10-K", "10-K/A"]
MIN_YEAR_DAYS, MAX_YEAR_DAYS = 350, 380  # fiscal years have 52 or 53 weeks
ONE_NUMBER = ["field", "period_end", "filed", "form", "accession"]


def is_full_year(item):
    """10-Ks also contain quarters that end on the same day as the year."""
    days = (date.fromisoformat(item["end"]) - date.fromisoformat(item["start"])).days
    return MIN_YEAR_DAYS <= days <= MAX_YEAR_DAYS


def read_tag(raw, tag, period):
    """All 10-K values of one XBRL tag."""
    tag_data = raw["facts"].get("us-gaap", {}).get(tag, {})
    rows = []
    for item in tag_data.get("units", {}).get("USD", []):
        if item["form"] not in FORMS:
            continue
        if period == "year" and not is_full_year(item):
            continue
        rows.append({
            "period_end": item["end"],
            "filed": item["filed"],
            "form": item["form"],
            "accession": item["accn"],
            "tag": tag,
            "value": float(item["val"]),
        })
    return rows


def read_field(raw, field, settings):
    """One value per filing and period: the largest total, or the sum of the parts."""
    totals = []
    for tag in settings["tags"]:
        totals += read_tag(raw, tag, settings["period"])
    parts = []
    for tag in settings.get("parts", []):
        parts += read_tag(raw, tag, settings["period"])

    table = pd.DataFrame(totals + add_parts(parts))
    if table.empty:
        return table
    table.insert(0, "field", field)
    return table.sort_values("value").drop_duplicates(ONE_NUMBER, keep="last")


def add_parts(parts):
    """Sum goods and services reported separately in the same filing."""
    if not parts:
        return []
    table = pd.DataFrame(parts).drop_duplicates(["period_end", "accession", "tag"])
    keys = ["period_end", "filed", "form", "accession"]
    summed = table.groupby(keys).agg(tag=("tag", " + ".join), value=("value", "sum"))
    return summed.reset_index().to_dict("records")


def keep_fiscal_year_ends(table, fields):
    """Some 10-Ks show assets on other days too. Keep only days that end a fiscal year."""
    is_yearly = table["field"].map(lambda field: fields[field]["period"] == "year")
    year_ends = set(table.loc[is_yearly, "period_end"])
    return table[table["period_end"].isin(year_ends)]


def clean_company(company, ciks, fields):
    """All rows for one company. A company has several CIKs if it reorganised."""
    tables = []
    for cik in ciks:
        raw = get_company_facts(cik)
        tables += [read_field(raw, field, settings) for field, settings in fields.items()]
    table = pd.concat(tables, ignore_index=True)
    if table.empty:
        return table

    table = keep_fiscal_year_ends(table, fields)
    table.insert(0, "company", company)
    table["period_end"] = pd.to_datetime(table["period_end"])
    table["filed"] = pd.to_datetime(table["filed"])

    # A number cannot be filed before its period ends. If it is, the data is wrong.
    table = table[table["filed"] > table["period_end"]]
    return table.sort_values(["field", "period_end", "filed", "accession"])


def drop_partial_costs(facts, partial):
    """Remove cost numbers that cover only a slice of the real costs (see the CSV for reasons)."""
    for row in partial.itertuples():
        bad = (
            (facts["company"] == row.company)
            & (facts["field"] == "cost_of_revenue")
            & (facts["period_end"] >= pd.Timestamp(row.from_period))
        )
        facts = facts[~bad]
    return facts


def build_facts(universe, config):
    """Clean every company and stack the results."""
    tables = []
    for row in universe.itertuples():
        ciks = [int(cik) for cik in str(row.ciks).split(";")]
        tables.append(clean_company(row.company, ciks, config["fields"]))
    facts = pd.concat(tables, ignore_index=True)
    facts = facts[facts["filed"] <= pd.Timestamp(config["dates"]["end"])]
    facts = drop_partial_costs(facts, pd.read_csv("data/partial_costs.csv"))
    facts = facts.copy()
    facts["available"] = facts["filed"]  # the day the public could first see the number
    return facts.reset_index(drop=True)
