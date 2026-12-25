"""Download raw data once and keep it on disk. Later runs read the saved copy."""

import gzip
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

RAW = Path("data/raw")
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FRAME_URL = "https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{year}.json"
WORKERS = 4
PAUSE = 0.5  # each worker waits this long, so at most 4 / 0.5 = 8 requests per second (SEC limit: 10)


def read_user_agent():
    """Read the SEC contact line from .env, which is never committed."""
    env_file = Path(".env")
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("SEC_USER_AGENT="):
                return line.split("=", 1)[1].strip()
    raise SystemExit("Copy .env.example to .env and add your name and email first.")


def get_sec_json(url, cache_name):
    """Return JSON from the SEC, or from the local cache if we already have it."""
    path = RAW / "sec" / f"{cache_name}.json.gz"
    if path.exists():
        with gzip.open(path, "rt") as f:
            return json.load(f)

    time.sleep(PAUSE)
    response = requests.get(url, headers={"User-Agent": read_user_agent()}, timeout=60)
    response.raise_for_status()

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with gzip.open(temporary, "wt") as f:
        f.write(response.text)
    temporary.rename(path)  # so an interrupted download never looks finished
    return response.json()


def get_company_facts(cik):
    return get_sec_json(FACTS_URL.format(cik=cik), f"facts_{cik}")


def get_submissions(cik):
    return get_sec_json(SUBMISSIONS_URL.format(cik=cik), f"submissions_{cik}")


def download_companies(ciks):
    """Fill the cache for many companies, a few at a time."""
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(get_submissions, ciks))
        list(pool.map(get_company_facts, ciks))


def get_frame(tag, year):
    """One tag for every company in one calendar year, including companies that no longer exist."""
    return get_sec_json(FRAME_URL.format(tag=tag, year=year), f"frame_{tag}_{year}")["data"]


def get_prices(tickers, start, end):
    """Daily adjusted closes: one row per day, one column per ticker."""
    path = RAW / "prices.parquet"
    if path.exists():
        prices = pd.read_parquet(path)
        if set(tickers) <= set(prices.columns):
            return prices[tickers]

    day_after_end = pd.Timestamp(end) + pd.Timedelta(days=1)  # yfinance excludes the end date
    data = yf.download(tickers, start=start, end=day_after_end, auto_adjust=False, progress=False)
    prices = data["Adj Close"].reindex(columns=tickers)
    failed = list(prices.columns[prices.isna().all()])
    if failed:
        raise RuntimeError(f"No prices for {failed}. Yahoo sometimes fails; run it again.")
    path.parent.mkdir(parents=True, exist_ok=True)
    prices.to_parquet(path)
    return prices
