"""The memory layer. Shared by all three sections of the demo.

The rule, everywhere: the agent never sees the dataset. For one exception it is handed two
things, and only two.

  1. the exception itself
  2. how the same kind of break, on the same thing, was dispositioned before

"Before" means two different things depending on the problem, and both are in here:

  across time    Netflix, where Q2's currency break is answered by what someone wrote in Q1
  across peers   Austin, where one call on an expense line answers every other department
                 that has the same line

Everything else stays in the store. In a real deployment this is a table. The point does not
change: the history is state, not prompt. The context an exception carries is the same size
whether the book has forty lines or four hundred thousand, the wording stays consistent because
it is recalled rather than written again, and every automatic clear points back at a named
person who made that call once.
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


def remember(section, scope, break_type, resolution, resolved_by, seq=None, where=None):
    """scope is what the call is about: a region, an expense line, a payee.
    seq orders dispositions in time so recall can refuse to look forward."""
    db = _load()
    db.append({"section": section, "scope": scope, "break_type": break_type,
               "resolution": resolution, "resolved_by": resolved_by,
               "seq": seq, "where": where})
    _save(db)


def recall(section, scope, break_type, before_seq=None, limit=2):
    hits = [d for d in _load()
            if d["section"] == section and d["scope"] == scope and d["break_type"] == break_type]
    if before_seq is not None:
        hits = [d for d in hits if d["seq"] is not None and d["seq"] < before_seq]
    hits.sort(key=lambda d: (d["seq"] or ""), reverse=True)
    return hits[:limit]


def context_for(section, exc, scope, before_seq=None):
    """The entire input one exception gets."""
    prior = recall(section, scope, exc["type"], before_seq)
    return {
        "exception": exc,
        "prior_dispositions": [
            {k: v for k, v in d.items() if k != "section"} for d in prior
        ],
        "note": "nothing on record for this one" if not prior
                else f"{len(prior)} earlier disposition(s), newest first",
    }


def count():
    return len(_load())
