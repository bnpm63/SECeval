"""Choose the companies using only what was filed before the start date.

Run once with:  python -m backtester.universe
It writes data/universe.csv, which is committed to git.
"""

import pandas as pd

from backtester.asof import get_value_as_of
from backtester.clean import clean_company
from backtester.config import load_config
from backtester.download import download_companies, get_frame, get_submissions

MIN_CANDIDATE_REVENUE = 10e9
FRAME_YEARS = ["CY2010", "CY2011"]


def find_candidates(revenue):
    """Every US filer with large revenue in 2010 or 2011, alive today or not."""
    ciks = set()
    for tag in revenue["tags"] + revenue["parts"]:
        if tag.startswith("RevenueFromContract"):
            continue  # this tag did not exist before 2018
        for year in FRAME_YEARS:
            for item in get_frame(tag, year):
                is_us = (item.get("loc") or "").startswith("US-")
                if is_us and item["val"] >= MIN_CANDIDATE_REVENUE:
                    ciks.add(item["cik"])
    return sorted(ciks)


def is_financial(sic):
    """SIC codes 6000-6999 are banks, insurers and real estate."""
    return str(sic).startswith("6")


def rank_by_revenue(ciks, config):
    """Latest revenue that was public before the universe date, largest first."""
    date = pd.Timestamp(config["dates"]["universe"])
    oldest_allowed = date - pd.Timedelta(days=config["signal"]["max_age_days"])
    rows = []
    for cik in ciks:
        info = get_submissions(cik)
        if is_financial(info["sic"]):
            continue
        facts = clean_company(str(cik), [cik], {"revenue": config["fields"]["revenue"]})
        if facts.empty:
            continue
        facts["available"] = facts["filed"]
        latest = get_value_as_of(facts, str(cik), "revenue", date)
        if latest is None or latest["period_end"] < oldest_allowed:
            continue
        rows.append({
            "cik": cik,
            "name": info["name"],
            "sic": info["sic"],
            "ticker": info["tickers"][0] if info["tickers"] else "",
            "revenue_billions": round(latest["value"] / 1e9, 1),
            "revenue_period_end": latest["period_end"].date(),
            "revenue_filed": latest["filed"].date(),
        })
    return pd.DataFrame(rows).sort_values("revenue_billions", ascending=False)


def apply_manual_fixes(ranked, fixes):
    """Remove non-traded subsidiaries and link companies that changed their SEC number."""
    fixes = fixes.set_index("cik")
    excluded = fixes.index[fixes["action"] == "exclude"]
    ranked = ranked[~ranked["cik"].isin(excluded)].copy()
    ranked["ciks"] = ranked["cik"].astype(str)
    ranked["note"] = ranked["ticker"].map(lambda ticker: "" if ticker else "No longer listed")
    for i, row in ranked.iterrows():
        if row["cik"] not in fixes.index:
            continue
        fix = fixes.loc[row["cik"]]
        ranked.loc[i, "ticker"] = fix["ticker"]
        ranked.loc[i, "note"] = fix["reason"]
        if fix["name"]:
            ranked.loc[i, "name"] = fix["name"]
        if fix["successor_cik"]:
            ranked.loc[i, "ciks"] += ";" + fix["successor_cik"]
    return ranked


def main():
    config = load_config()
    ciks = find_candidates(config["fields"]["revenue"])
    download_companies(ciks)
    ranked = rank_by_revenue(ciks, config)
    fixes = pd.read_csv("data/manual_fixes.csv", dtype=str, keep_default_na=False)
    fixes["cik"] = fixes["cik"].astype(int)
    universe = apply_manual_fixes(ranked, fixes).head(config["universe"]["size"])
    universe.insert(0, "company", universe["ticker"].where(universe["ticker"] != "", universe["name"]))
    universe = universe.drop(columns="cik")
    universe.to_csv("data/universe.csv", index=False)
    print(f"{len(universe)} companies, {(universe['ticker'] != '').sum()} with a ticker today")


if __name__ == "__main__":
    main()
