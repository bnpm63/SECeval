"""Reproduce every result:  python run_all.py

Use  python run_all.py --train-only  while developing, so that nobody looks at 2019+ early.
"""

import sys
from pathlib import Path

import pandas as pd

from backtester import charts, experiment, quality, report
from backtester.cheating import make_cheating_facts
from backtester.clean import build_facts
from backtester.config import load_config
from backtester.download import download_companies
from backtester.metrics import sharpe_ratio
from backtester.portfolio import get_signal_dates
from backtester.prices import load_prices
from backtester.signals import build_signal_table

RESULTS = Path("results")
PROCESSED = Path("data/processed")


def save(table, name, **options):
    table.to_csv(RESULTS / f"{name}.csv", float_format="%.4f", **options)
    print(f"\n--- {name} ---\n{table.round(3).to_string()}")


def load_data(config):
    universe = pd.read_csv("data/universe.csv", keep_default_na=False)
    ciks = [int(cik) for text in universe["ciks"].astype(str) for cik in text.split(";")]
    download_companies(ciks)
    facts = build_facts(universe, config)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    facts.to_parquet(PROCESSED / "facts.parquet")
    prices, benchmark = load_prices(universe, config)
    return universe, facts, prices, benchmark


def report_quality(universe, facts, scores, prices, config):
    coverage = quality.coverage_by_year(universe, facts, scores, prices, config["signal"])
    save(coverage, "coverage", index=False)
    save(quality.restatements(facts), "restatements", index=False)
    save(quality.filing_delay(facts).describe().to_frame("days_from_year_end_to_filing"), "filing_delay")
    return coverage


def run_period(name, versions, prices, benchmark, start, end, config):
    portfolio = config["portfolio"]
    summary, daily = experiment.compare_versions(versions, prices, benchmark, start, end, portfolio)
    gap = experiment.measure_gap(daily)
    gap["share_of_scores_that_differ"] = experiment.share_different(versions, prices, start, end)
    save(summary, f"summary_{name}")
    save(pd.Series(gap).to_frame("value"), f"gap_{name}")
    daily.to_csv(RESULTS / f"daily_{name}.csv", float_format="%.8f")

    settings = config["random_signals"]
    sharpes = experiment.random_sharpes(
        versions["point_in_time"], prices, start, end, portfolio, settings["count"], settings["seed"]
    )
    pd.Series(sharpes, name="sharpe").to_csv(RESULTS / f"random_{name}.csv", index=False, float_format="%.4f")
    beaten = (sharpes < summary.loc["point_in_time", "sharpe"]).mean()
    print(f"\n{name}: the honest signal beats {beaten:.1%} of random signals")
    return {"summary": summary, "daily": daily, "gap": gap, "random": sharpes, "beaten": beaten}


def check_tuned_settings(best, versions, prices, periods, config):
    """Take the best training settings and see how they do in each period."""
    settings = {
        "fraction": best["fraction"],
        "rebalance_months": int(best["rebalance_months"]),
        "cost_bps": config["portfolio"]["cost_bps"],
    }
    rows = []
    for name, (start, end) in periods.items():
        for version, scores in versions.items():
            daily, _ = experiment.backtest(scores, prices, start, end, **settings)
            rows.append({"period": name, "version": version, **settings, "sharpe": sharpe_ratio(daily["net"])})
    table = pd.DataFrame(rows)
    save(table, "tuned_settings", index=False)
    return table


def write_report(results, tuned, coverage, periods):
    """Charts and README. `results` has one entry per period."""
    titles = {name: f"{start.year}\u2013{end.year}" for name, (start, end) in periods.items()}

    def pick(key):
        return {name: result[key] for name, result in results.items()}

    honest = {name: s.loc["point_in_time", "sharpe"] for name, s in pick("summary").items()}
    charts.plot_growth(pick("daily"), titles, RESULTS / "growth.png")
    charts.plot_random(pick("random"), honest, titles, RESULTS / "random_signals.png")
    lines = report.results_table(pick("summary"), titles)
    lines += [""] + report.key_facts(pick("gap"), pick("beaten"), tuned, coverage, titles)
    report.update_readme(lines)


def main():
    train_only = "--train-only" in sys.argv
    config = load_config()
    dates = config["dates"]
    RESULTS.mkdir(exist_ok=True)

    universe, facts, prices, benchmark = load_data(config)
    signal_dates = get_signal_dates(prices.index)
    companies = list(universe["company"])
    versions = {
        "point_in_time": build_signal_table(facts, companies, signal_dates, config["signal"]),
        "cheating": build_signal_table(make_cheating_facts(facts), companies, signal_dates, config["signal"]),
    }
    coverage = report_quality(universe, facts, versions["point_in_time"], prices, config)

    grid = experiment.try_settings(versions["point_in_time"], prices, dates["start"], dates["train_end"], config)
    save(grid, "settings_grid", index=False)

    periods = {"train": (dates["start"], dates["train_end"])}
    if not train_only:
        periods["test"] = (dates["test_start"], dates["end"])

    results = {}
    for name, (start, end) in periods.items():
        results[name] = run_period(name, versions, prices, benchmark, start, end, config)
    tuned = check_tuned_settings(grid.iloc[0], versions, prices, periods, config)
    if not train_only:
        write_report(results, tuned, coverage, periods)


if __name__ == "__main__":
    main()
