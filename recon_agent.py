"""Reconciliation Agent.

Matches the bank feed to the ledger in three passes, tightest first, and flags what is left.
Deterministic rules do the matching. The model is never asked to match a number, because a
model that matches numbers will eventually match the wrong ones and you will not know which.
The model's job starts after this, on the exceptions only.
"""
import csv, os, datetime
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

AMOUNT_TOLERANCE = 0.01     # pennies, not judgement
DATE_TOLERANCE_DAYS = 6     # a payment can clear a few days after it posts


def read(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _dt(s):
    return datetime.date.fromisoformat(s)


def reconcile():
    ledger = read("ledger.csv")
    bank = read("bank_feed.csv")
    for r in ledger:
        r["_amt"] = round(float(r["amount"]), 2)
        r["_dt"] = _dt(r["post_date"])
    for b in bank:
        b["_amt"] = round(float(b["amount"]), 2)
        b["_dt"] = _dt(b["value_date"])

    matched, used_bank, used_ledger = [], set(), set()

    def take(l, b, how, note=""):
        matched.append({"entry_id": l["entry_id"], "txn_id": b["txn_id"], "vendor": l["vendor"],
                        "account": l["account"], "amount": l["_amt"], "matched_on": how, "note": note})
        used_ledger.add(l["entry_id"]); used_bank.add(b["txn_id"])

    # pass 1 - reference and amount. the clean ones.
    byref = defaultdict(list)
    for b in bank:
        byref[(b["reference"], b["_amt"])].append(b)
    for l in ledger:
        c = byref.get((l["reference"], l["_amt"]), [])
        for b in c:
            if b["txn_id"] not in used_bank:
                take(l, b, "reference + amount"); break

    # pass 2 - counterparty, amount, and a date inside tolerance. catches timing.
    for l in ledger:
        if l["entry_id"] in used_ledger:
            continue
        for b in bank:
            if b["txn_id"] in used_bank:
                continue
            if (b["counterparty"] == l["vendor"]
                    and abs(b["_amt"] - l["_amt"]) <= AMOUNT_TOLERANCE
                    and abs((b["_dt"] - l["_dt"]).days) <= DATE_TOLERANCE_DAYS):
                lag = (b["_dt"] - l["_dt"]).days
                take(l, b, "vendor + amount + date window",
                     f"cleared {lag} day(s) after post date" if lag else "")
                break

    # pass 3 - counterparty and date, amount off. an amount break, matched but not clean.
    exceptions = []
    for l in ledger:
        if l["entry_id"] in used_ledger:
            continue
        hit = None
        for b in bank:
            if b["txn_id"] in used_bank:
                continue
            if (b["counterparty"] == l["vendor"]
                    and abs((b["_dt"] - l["_dt"]).days) <= DATE_TOLERANCE_DAYS):
                hit = b; break
        if hit:
            diff = round(hit["_amt"] - l["_amt"], 2)
            used_ledger.add(l["entry_id"]); used_bank.add(hit["txn_id"])
            exceptions.append({
                "type": "AMOUNT_MISMATCH", "vendor": l["vendor"], "account": l["account"],
                "account_name": l["account_name"], "entry_id": l["entry_id"], "txn_id": hit["txn_id"],
                "ledger_amount": l["_amt"], "bank_amount": hit["_amt"], "difference": diff,
                "reference": l["reference"],
                "detail": f"bank cleared {abs(diff):,.2f} {'over' if diff > 0 else 'under'} the booked amount",
            })

    # duplicates inside the ledger itself
    seen = {}
    for l in ledger:
        k = (l["vendor"], l["reference"], l["_amt"])
        if k in seen and l["entry_id"] not in used_ledger:
            exceptions.append({
                "type": "DUPLICATE_IN_LEDGER", "vendor": l["vendor"], "account": l["account"],
                "account_name": l["account_name"], "entry_id": l["entry_id"],
                "ledger_amount": l["_amt"], "reference": l["reference"],
                "detail": f"same vendor, reference and amount as {seen[k]}",
            })
            used_ledger.add(l["entry_id"])
        else:
            seen.setdefault(k, l["entry_id"])

    # whatever is left on each side
    for l in ledger:
        if l["entry_id"] not in used_ledger:
            exceptions.append({
                "type": "IN_LEDGER_NOT_IN_BANK", "vendor": l["vendor"], "account": l["account"],
                "account_name": l["account_name"], "entry_id": l["entry_id"],
                "ledger_amount": l["_amt"], "reference": l["reference"],
                "detail": "booked but nothing cleared the bank this period",
            })
    for b in bank:
        if b["txn_id"] not in used_bank:
            exceptions.append({
                "type": "IN_BANK_NOT_IN_LEDGER", "vendor": b["counterparty"], "account": "?",
                "account_name": "unbooked", "txn_id": b["txn_id"],
                "bank_amount": b["_amt"], "reference": b["reference"],
                "detail": "cleared the bank with no matching entry",
            })

    # reference mismatches read as two halves. pair them back up by vendor and amount.
    paired, drop = [], set()
    for i, e in enumerate(exceptions):
        if e["type"] != "IN_LEDGER_NOT_IN_BANK" or i in drop:
            continue
        for j, o in enumerate(exceptions):
            if j in drop or o["type"] != "IN_BANK_NOT_IN_LEDGER":
                continue
            if o["vendor"] == e["vendor"] and abs(o["bank_amount"] - e["ledger_amount"]) <= AMOUNT_TOLERANCE:
                paired.append({
                    "type": "REFERENCE_MISMATCH", "vendor": e["vendor"], "account": e["account"],
                    "account_name": e["account_name"], "entry_id": e["entry_id"], "txn_id": o["txn_id"],
                    "ledger_amount": e["ledger_amount"], "bank_amount": o["bank_amount"],
                    "reference": e["reference"], "bank_reference": o["reference"],
                    "detail": f"amount and vendor agree, reference does not ({e['reference']} vs {o['reference']})",
                })
                drop.add(i); drop.add(j); break
    exceptions = [e for i, e in enumerate(exceptions) if i not in drop] + paired

    return {"ledger_rows": len(ledger), "bank_rows": len(bank),
            "matched": matched, "exceptions": exceptions}


if __name__ == "__main__":
    r = reconcile()
    print(f"{r['ledger_rows']} ledger rows, {r['bank_rows']} bank rows")
    print(f"matched automatically: {len(r['matched'])}")
    print(f"exceptions for review:  {len(r['exceptions'])}")
    for e in r["exceptions"]:
        print(f"  {e['type']:<24} {e['vendor']:<26} {e['detail']}")
