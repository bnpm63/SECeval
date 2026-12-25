"""Small hand-made data, so every expected answer can be checked by eye."""

import pandas as pd


def make_facts(rows):
    """rows: (company, field, period_end, filed, value)"""
    facts = pd.DataFrame(rows, columns=["company", "field", "period_end", "filed", "value"])
    facts["period_end"] = pd.to_datetime(facts["period_end"])
    facts["filed"] = pd.to_datetime(facts["filed"])
    facts["available"] = facts["filed"]
    facts["accession"] = [f"{i:04d}" for i in range(len(facts))]
    return facts
