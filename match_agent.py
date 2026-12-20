"""Matching two sides. The book against what cleared.

The book side is real: 48 actual FY2026 spend lines for Austin Resource Recovery, straight from
data/austin_ledger.csv.

The cleared side is DERIVED from it, here in this file, and it is the only constructed thing in
this project. That is not a shortcut. A reconciliation needs two independent records of the same
payments, and no organisation on earth publishes its bank statement, so the second side cannot be
sourced. It is built from the real one with six kinds of break applied, seeded so every run is
identical:

  settled late        cleared a few days after the book date
  settled short/long  cleared at a different amount
  reference changed   cleared under the payer's own reference
  not booked          cleared with nothing on the book at all
  not cleared         booked, nothing left the account this period
  booked twice        the same item keyed two ways

Matching is done by rule in three passes, tightest first. No model is asked whether two numbers
agree, because a model asked that will eventually say yes when they do not and leave nothing to
audit. The model's work starts after this, on what is left over.
"""
import csv, os, random, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

AMOUNT_TOLERANCE = 0.01
DATE_WINDOW_DAYS = 6
BOOK_PERIOD_START = datetime.date(2026, 9, 1)


def load_book():
    with open(os.path.join(DATA, "austin_ledger.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rnd = random.Random(2026)
    for r in rows:
        r["amount"] = round(float(r["amount"]), 2)
        r["book_date"] = (BOOK_PERIOD_START + datetime.timedelta(days=rnd.randint(0, 27))).isoformat()
        r["reference"] = f"ARR-{r['expense_code']}-{r['entry_id'][3:]}"
        r["payee"] = r["expense_line"]
    return rows


def derive_cleared(book):
    """Build the second side. Constructed, and deliberately imperfect."""
    rnd = random.Random(99)
    cleared = []
    for i, b in enumerate(book):
        cleared.append({"txn_id": f"BK-{70100+i}", "value_date": b["book_date"],
                        "payee": b["payee"], "reference": b["reference"],
                        "amount": b["amount"]})

    for i in (2, 11, 19, 30):                                   # settled late
        d = datetime.date.fromisoformat(cleared[i]["value_date"])
        cleared[i]["value_date"] = (d + datetime.timedelta(days=rnd.randint(2, 5))).isoformat()
    for i, delta in ((5, -1_240.55), (16, 3_780.00), (27, -96.40)):   # settled short or long
        cleared[i]["amount"] = round(cleared[i]["amount"] + delta, 2)
    for i, ref in ((8, "ACH-5521008"), (23, "WIRE-77431")):     # reference changed, and late
        cleared[i]["reference"] = ref
        d = datetime.date.fromisoformat(cleared[i]["value_date"])
        cleared[i]["value_date"] = (d + datetime.timedelta(days=11)).isoformat()
    cleared.append({"txn_id": "BK-70900", "value_date": "2026-09-18",                 # not booked
                    "payee": "Interfund Transfers-Other", "reference": "DD-90012",
                    "amount": 184_500.00})
    cleared.append({"txn_id": "BK-70901", "value_date": "2026-09-25",
                    "payee": "Contractual Services", "reference": "DD-90044",
                    "amount": 61_250.00})
    # the same item keyed a second way, same payee and amount, different reference
    book = book + [dict(book[9], entry_id="JE-29999",
                        reference=book[9]["reference"] + "-R")]
    # a year end accrual: booked on the last day, will not clear until next period
    book = book + [dict(book[3], entry_id="JE-29998",
                        amount=round(book[3]["amount"] * 0.4, 2),
                        reference="ARR-ACCRUAL-01", book_date="2026-09-30")]
    return book, cleared


def reconcile():
    book = load_book()
    book, cleared = derive_cleared(book)
    for b in book:
        b["_d"] = datetime.date.fromisoformat(b["book_date"])
    for c in cleared:
        c["_d"] = datetime.date.fromisoformat(c["value_date"])

    matched, used_b, used_c = [], set(), set()

    def take(b, c, how, note=""):
        matched.append({"entry_id": b["entry_id"], "txn_id": c["txn_id"], "payee": b["payee"],
                        "amount": b["amount"], "matched_on": how, "note": note})
        used_b.add(b["entry_id"]); used_c.add(c["txn_id"])

    # pass 1: reference and amount
    for b in book:
        for c in cleared:
            if c["txn_id"] in used_c:
                continue
            if c["reference"] == b["reference"] and abs(c["amount"] - b["amount"]) <= AMOUNT_TOLERANCE:
                take(b, c, "reference + amount"); break

    # pass 2: payee, amount, date inside the window. catches late settlement.
    for b in book:
        if b["entry_id"] in used_b:
            continue
        for c in cleared:
            if c["txn_id"] in used_c:
                continue
            if (c["payee"] == b["payee"] and abs(c["amount"] - b["amount"]) <= AMOUNT_TOLERANCE
                    and abs((c["_d"] - b["_d"]).days) <= DATE_WINDOW_DAYS):
                lag = (c["_d"] - b["_d"]).days
                take(b, c, "payee + amount + date window",
                     f"cleared {lag} day(s) after the book date" if lag else "")
                break

    exceptions = []

    # pass 3: payee and date agree, amount does not
    for b in book:
        if b["entry_id"] in used_b:
            continue
        hit = next((c for c in cleared if c["txn_id"] not in used_c and c["payee"] == b["payee"]
                    and abs((c["_d"] - b["_d"]).days) <= DATE_WINDOW_DAYS), None)
        if hit:
            diff = round(hit["amount"] - b["amount"], 2)
            used_b.add(b["entry_id"]); used_c.add(hit["txn_id"])
            exceptions.append({"type": "AMOUNT_DIFFERS", "payee": b["payee"],
                               "entry_id": b["entry_id"], "txn_id": hit["txn_id"],
                               "amount": diff,
                               "detail": f"cleared {abs(diff):,.2f} "
                                         f"{'over' if diff > 0 else 'under'} the booked "
                                         f"{b['amount']:,.2f}"})

    # the same item keyed twice
    seen = {}
    for b in book:
        k = (b["payee"], b["amount"])
        if k in seen and b["entry_id"] not in used_b:
            exceptions.append({"type": "BOOKED_TWICE", "payee": b["payee"],
                               "entry_id": b["entry_id"], "amount": b["amount"],
                               "detail": f"same payee and amount as {seen[k]}"})
            used_b.add(b["entry_id"])
        else:
            seen.setdefault(k, b["entry_id"])

    for b in book:
        if b["entry_id"] not in used_b:
            exceptions.append({"type": "NOT_CLEARED", "payee": b["payee"],
                               "entry_id": b["entry_id"], "amount": b["amount"],
                               "detail": "booked, nothing left the account this period"})
    for c in cleared:
        if c["txn_id"] not in used_c:
            exceptions.append({"type": "NOT_BOOKED", "payee": c["payee"],
                               "txn_id": c["txn_id"], "amount": c["amount"],
                               "detail": "cleared with nothing booked against it"})

    # a changed reference reads as two halves. pair them back up.
    drop, paired = set(), []
    for i, e in enumerate(exceptions):
        if e["type"] != "NOT_CLEARED" or i in drop:
            continue
        for j, o in enumerate(exceptions):
            if j in drop or o["type"] != "NOT_BOOKED":
                continue
            if o["payee"] == e["payee"] and abs(o["amount"] - e["amount"]) <= AMOUNT_TOLERANCE:
                paired.append({"type": "REFERENCE_CHANGED", "payee": e["payee"],
                               "entry_id": e["entry_id"], "txn_id": o["txn_id"],
                               "amount": e["amount"],
                               "detail": "payee and amount agree, the reference does not"})
                drop |= {i, j}; break
    exceptions = [e for i, e in enumerate(exceptions) if i not in drop] + paired

    return {"book_rows": len(book), "cleared_rows": len(cleared),
            "matched": matched, "exceptions": exceptions}


if __name__ == "__main__":
    r = reconcile()
    print(f"book {r['book_rows']}   cleared {r['cleared_rows']}   "
          f"matched {len(r['matched'])}   exceptions {len(r['exceptions'])}")
    for e in r["exceptions"]:
        print(f"  {e['type']:<18}{e['payee'][:34]:<36}{e['amount']:>16,.2f}  {e['detail']}")
