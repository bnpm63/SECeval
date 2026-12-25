"""The deliberate mistake this project measures."""


def make_cheating_facts(facts):
    """Keep only the final version of each number and pretend it was known at period end.

    The table keeps its shape, so the rest of the engine runs unchanged.
    """
    ordered = facts.sort_values(["filed", "accession"])
    final = ordered.drop_duplicates(["company", "field", "period_end"], keep="last").copy()
    final["available"] = final["period_end"]
    return final.reset_index(drop=True)
