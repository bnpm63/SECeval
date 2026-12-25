from backtester import clean

FIELDS = {
    "revenue": {"period": "year", "tags": ["Revenues", "SalesRevenueNet"], "parts": ["Goods", "Services"]},
    "total_assets": {"period": "instant", "tags": ["Assets"]},
}


def item(value, filed="2011-02-01", form="10-K", accn="a1", start="2010-01-01", end="2010-12-31"):
    row = {"val": value, "filed": filed, "form": form, "accn": accn, "end": end}
    if start:
        row["start"] = start
    return row


def clean_fake(monkeypatch, tags):
    raw = {"facts": {"us-gaap": {tag: {"units": {"USD": items}} for tag, items in tags.items()}}}
    monkeypatch.setattr(clean, "get_company_facts", lambda cik: raw)
    return clean.clean_company("X", [1], FIELDS)


def test_quarters_and_10q_filings_are_dropped(monkeypatch):
    table = clean_fake(monkeypatch, {"Revenues": [
        item(100),
        item(30, start="2010-10-01"),   # fourth quarter, same end date
        item(99, form="10-Q"),
    ]})
    assert list(table["value"]) == [100]


def test_largest_total_wins_inside_one_filing(monkeypatch):
    # P&G's 2014 filing had a small "Revenues" number next to the real total.
    table = clean_fake(monkeypatch, {"Revenues": [item(29)], "SalesRevenueNet": [item(83)]})
    assert list(table["value"]) == [83]


def test_goods_and_services_are_added(monkeypatch):
    table = clean_fake(monkeypatch, {"Goods": [item(60)], "Services": [item(25)]})
    assert list(table["value"]) == [85]


def test_assets_are_kept_only_at_fiscal_year_ends(monkeypatch):
    table = clean_fake(monkeypatch, {
        "Revenues": [item(100)],
        "Assets": [item(500, start=None), item(480, start=None, end="2010-09-30")],
    })
    assert list(table[table["field"] == "total_assets"]["value"]) == [500]


def test_every_filed_version_is_kept(monkeypatch):
    table = clean_fake(monkeypatch, {"Revenues": [
        item(500),
        item(450, filed="2011-06-01", form="10-K/A", accn="a2"),
    ]})
    assert list(table["value"]) == [500, 450]
