"""The heart of the project: what did the public know on a given day?"""


def get_value_as_of(facts, company, field, date):
    """Return the newest number that was public before `date`, or None.

    Two steps:
    1. Drop every row that was not available before `date`.
    2. Of what is left, take the latest period. If that period was reported
       more than once, take the version that was filed last.

    The result is one row of the facts table, so the caller can also see the
    period and the filing the number came from.
    """
    rows = facts[
        (facts["company"] == company)
        & (facts["field"] == field)
        & (facts["available"] < date)
    ]
    if rows.empty:
        return None
    return rows.sort_values(["period_end", "filed", "accession"]).iloc[-1]
