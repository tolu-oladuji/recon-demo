"""The memory layer.

This is the part that answers the question "how do you think about memory and context for recons".

The rule: the agent never sees the whole ledger. Each run it is handed two things, and only two.
  1. the exceptions that are still open this month
  2. how the same vendor-and-account pair was resolved the last time it broke

Everything else lives here, in the store, and is never put in front of the model. The store is a
flat JSON file in this demo. In a real deployment it is a table, and the point is identical: the
history is state, not prompt. That keeps the token cost flat as the ledger grows, it keeps the
explanations consistent from close to close, and it leaves an audit trail a human can read.
"""
import json, os, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "data", "disposition_history.json")


def _load():
    if not os.path.exists(PATH):
        return {"dispositions": []}
    with open(PATH, encoding="utf-8") as f:
        return json.load(f)


def _save(db):
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2)


def key(vendor, account):
    return f"{vendor}|{account}"


def recall(vendor, account, limit=3):
    """What the agent is allowed to see about this pair. Nothing else.

    A break that cleared the bank with nothing booked against it has no account yet, by definition.
    For those we fall back to the vendor, which is the only key we actually have.
    """
    db = _load()
    if account in (None, "", "?"):
        hits = [d for d in db["dispositions"] if d["vendor"] == vendor]
    else:
        hits = [d for d in db["dispositions"] if d["key"] == key(vendor, account)]
    hits.sort(key=lambda d: d["closed_on"], reverse=True)
    return hits[:limit]


def remember(vendor, account, break_type, resolution, resolved_by, amount=None):
    db = _load()
    db["dispositions"].append({
        "key": key(vendor, account),
        "vendor": vendor,
        "account": account,
        "break_type": break_type,
        "resolution": resolution,
        "resolved_by": resolved_by,
        "amount": amount,
        "closed_on": datetime.date.today().isoformat(),
    })
    _save(db)


def context_for(exception):
    """Builds the exact context one exception gets. Deliberately small."""
    prior = recall(exception["vendor"], exception["account"])
    return {
        "exception": exception,
        "prior_dispositions": prior,
        "note": "no prior break on this vendor and account" if not prior else
                f"{len(prior)} prior break(s) on this pair, newest first",
    }


def seed_history():
    """Last month's closed breaks, so the demo has something to recall."""
    if os.path.exists(PATH):
        os.remove(PATH)
    for v, a, bt, res, who in [
        ("Pelham CDN", "6400", "IN_BANK_NOT_IN_LEDGER",
         "Direct debit on the CDN contract. AP does not raise an invoice for it. Book to 6400 on sight.", "a.mensah"),
        ("Linden Facilities", "6900", "IN_BANK_NOT_IN_LEDGER",
         "Quarterly service charge taken by direct debit. Expected. Book to 6900.", "a.mensah"),
        ("Quarry Payroll Services", "6000", "REFERENCE_MISMATCH",
         "Payroll clears under a PAYRUN reference, never our invoice number. Match on amount and date.", "r.okafor"),
        ("Veritas Cloud", "6400", "AMOUNT_MISMATCH",
         "Billed in USD, settled in GBP. Difference is FX, not a pricing error. Post to FX account.", "r.okafor"),
        ("Castleford Studios", "6100", "IN_LEDGER_NOT_IN_BANK",
         "Licensing accrual. Clears the following month on the signed delivery date.", "t.oladuji"),
    ]:
        remember(v, a, bt, res, who)


if __name__ == "__main__":
    seed_history()
    print(f"seeded {len(_load()['dispositions'])} prior dispositions -> {PATH}")
