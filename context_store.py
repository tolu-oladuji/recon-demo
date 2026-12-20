"""The memory layer.

The rule: the agent never sees the table. For one exception it is handed two things, and only two.

  1. the exception itself
  2. how the same region's same break was dispositioned in an earlier quarter

Everything else stays here. In this demo the store is a JSON file; in a real deployment it is a
table, and the point does not change. The history is state, not prompt. The context an exception
carries stays the same size whether the company has four regions or four hundred cost centres,
the wording stays consistent from quarter to quarter because it is recalled rather than
regenerated, and every automatic clear points back at a person who made that call once.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "data", "disposition_history.json")


def reset():
    if os.path.exists(PATH):
        os.remove(PATH)


def _load():
    if not os.path.exists(PATH):
        return []
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def _save(db):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2)


def recall(region, break_type, before_period, limit=2):
    """Only dispositions made in an EARLIER quarter. The agent cannot see its own future."""
    hits = [d for d in _load()
            if d["region"] == region and d["break_type"] == break_type
            and d["period"] < before_period]
    hits.sort(key=lambda d: d["period"], reverse=True)
    return hits[:limit]


def remember(region, break_type, period, resolution, resolved_by):
    db = _load()
    db.append({"region": region, "break_type": break_type, "period": period,
               "resolution": resolution, "resolved_by": resolved_by})
    _save(db)


def context_for(exc):
    """The entire input one exception gets. Deliberately small."""
    prior = recall(exc["region"], exc["type"], exc["period"])
    return {
        "exception": exc,
        "prior_dispositions": prior,
        "note": "no earlier disposition for this region and break type" if not prior
                else f"{len(prior)} earlier disposition(s), newest first",
    }
