"""Write the numbers into README.md, so nothing there is typed by hand."""

from pathlib import Path

START, END = "<!-- RESULTS START -->", "<!-- RESULTS END -->"
NAMES = {
    "point_in_time": "Point-in-time (honest)",
    "cheating": "Cheating",
    "benchmark": "SPY",
}


def results_table(summaries, titles):
    lines = [
        "| Period | Version | Annual return | Volatility | Sharpe | Max drawdown | Turnover per year | Beta to SPY |",
        "|---|---|--:|--:|--:|--:|--:|--:|",
    ]
    for period, summary in summaries.items():
        for version, row in summary.iterrows():
            lines.append(
                f"| {titles[period]} | {NAMES[version]} | {row['annual_return']:.1%} | {row['volatility']:.1%} "
                f"| {row['sharpe']:.2f} | {row['max_drawdown']:.1%} | {row['annual_turnover']:.1f}x | {row['beta']:.2f} |"
            )
    return lines


def key_facts(gaps, beaten, tuned, coverage, titles):
    lines = []
    for period, gap in gaps.items():
        lines.append(
            f"- **{titles[period]}:** cheating added {gap['gap_per_year']:+.1%} per year "
            f"(t-statistic {gap['t_statistic']:.1f}; about 2 is needed to rule out luck). "
            f"{gap['share_of_scores_that_differ']:.0%} of scores differed. "
            f"The honest signal beat {beaten[period]:.0%} of random signals."
        )
    honest = tuned[tuned["version"] == "point_in_time"].set_index("period")
    first = honest.iloc[0]
    results = ", ".join(f"{row.sharpe:.2f} in {titles[period]}" for period, row in honest.iterrows())
    lines.append(
        f"- **Best training settings** (top and bottom {first['fraction']:.0%}, "
        f"trading every {first['rebalance_months']} months): honest Sharpe {results}."
    )
    lines.append(
        f"- **Data:** {coverage['in_universe'].iloc[0]} companies chosen, {coverage['has_price'].min()} to "
        f"{coverage['has_price'].max()} with prices, {coverage['usable'].min()} to {coverage['usable'].max()} "
        f"usable each year."
    )
    return lines


def update_readme(lines, path="README.md"):
    readme = Path(path)
    text = readme.read_text()
    before, rest = text.split(START)
    after = rest.split(END)[1]
    readme.write_text(before + START + "\n" + "\n".join(lines) + "\n" + END + after)
