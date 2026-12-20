"""Generates the synthetic ledger, bank feed and budget. Seeded, so every run is identical.

Nothing here comes from any employer. The vendors, accounts and amounts are invented to look like
a mid-size media company's November: content licensing, cloud, marketing, payroll, facilities.

Each account is built to a target actual spend and a target quantity, so the variance split has
real units behind it rather than a count of invoices.
"""
import csv, random, datetime, os

random.seed(1904)
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)


def d(day):
    return datetime.date(2026, 11, max(1, min(28, day))).isoformat()


# account, name, unit name, budget qty, budget rate, actual qty, actual rate, invoice count
PLAN = [
    ("6000", "Payroll",              "headcount-months",  96,  4_291.67,   98,  4_380.00,  4),
    ("6100", "Content licensing",    "titles",            31, 59_677.42,   27, 61_900.00, 11),
    ("6400", "Cloud infrastructure", "compute-units",  2_020,    250.00, 2_310,    248.00,  8),
    ("6700", "Marketing",            "campaigns",         16, 40_000.00,   16, 47_800.00,  9),
    ("6800", "Professional fees",    "matters",           19,  5_000.00,   17,  5_150.00,  6),
    ("6900", "Facilities",           "sites",              6, 30_000.00,    6, 30_400.00,  3),
]

VENDORS = {
    "6000": ["Quarry Payroll Services"],
    "6100": ["Harbour Lane Media", "Northwind Post", "Castleford Studios"],
    "6400": ["Veritas Cloud", "Pelham CDN"],
    "6700": ["Brightmark Agency", "Orchard Media Buying"],
    "6800": ["Ashgrove Legal"],
    "6900": ["Linden Facilities"],
}

ledger = []
eid = 10400
ref = 48200
for acct, name, unit, bq, br, aq, ar, n in PLAN:
    total = aq * ar
    # split the quantity across n invoices, then carry the amount with it
    cuts = sorted(random.sample(range(1, aq), n - 1)) if aq > n else list(range(1, n))
    bounds = [0] + cuts + [aq]
    for i in range(n):
        q = bounds[i + 1] - bounds[i]
        amt = round(total * q / aq, 2)
        eid += 1
        ref += random.randint(1, 4)
        ledger.append({
            "entry_id": f"JE-{eid}", "post_date": d(random.randint(1, 27)),
            "account": acct, "account_name": name,
            "vendor": random.choice(VENDORS[acct]),
            "reference": f"INV-{ref}", "quantity": q, "unit": unit,
            "amount": f"{amt:.2f}",
        })

# bank feed starts as a mirror of the ledger, then reality is applied to it
bank = []
txn = 90100
for r in ledger:
    txn += 1
    bank.append({"txn_id": f"BK-{txn}", "value_date": r["post_date"],
                 "counterparty": r["vendor"], "reference": r["reference"], "amount": r["amount"]})

# --- the exceptions. these are the only interesting rows in the files. ---

# 1. timing: four payments cleared a few days after the GL post date
for i in (2, 9, 21, 33):
    nd = datetime.date.fromisoformat(bank[i]["value_date"]) + datetime.timedelta(days=random.randint(2, 5))
    bank[i]["value_date"] = nd.isoformat()

# 2. amount: three cleared short or long (FX, partial settlement, a fee netted off)
for i, delta in ((6, -412.55), (18, 1_190.00), (29, -77.40)):
    bank[i]["amount"] = f"{float(bank[i]['amount']) + delta:.2f}"

# 3. reference: two cleared under the vendor's own reference, and late enough that the
#    date window will not quietly absorb them
for i, newref in ((13, "BACS-5521"), (26, "ACH-0099431")):
    bank[i]["reference"] = newref
    nd = datetime.date.fromisoformat(bank[i]["value_date"]) + datetime.timedelta(days=11)
    bank[i]["value_date"] = nd.isoformat()

# 4. in bank, not in ledger: two direct debits nobody booked
bank.append({"txn_id": "BK-90901", "value_date": d(19), "counterparty": "Pelham CDN",
             "reference": "DD-77120", "amount": "23850.00"})
bank.append({"txn_id": "BK-90902", "value_date": d(26), "counterparty": "Linden Facilities",
             "reference": "DD-77155", "amount": "9400.00"})

# 5. in ledger, not in bank: a licensing accrual that will not clear until December.
#    this is the timing leg of the content licensing variance.
ACCRUAL = 142_000.00
ledger.append({"entry_id": "JE-10999", "post_date": d(30), "account": "6100",
               "account_name": "Content licensing", "vendor": "Castleford Studios",
               "reference": "INV-ACCR-01", "quantity": 2, "unit": "titles",
               "amount": f"{ACCRUAL:.2f}"})

# 6. a duplicate: the same invoice keyed twice
ledger.append(dict(ledger[20], entry_id="JE-11001"))
DUPLICATE = float(ledger[20]["amount"])


def write(name, rows, cols):
    with open(os.path.join(DATA, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)


write("ledger.csv", ledger,
      ["entry_id", "post_date", "account", "account_name", "vendor", "reference", "quantity", "unit", "amount"])
write("bank_feed.csv", bank, ["txn_id", "value_date", "counterparty", "reference", "amount"])
write("budget.csv",
      [{"account": a, "account_name": n, "unit": u, "budget_amount": f"{bq*br:.2f}",
        "budget_units": bq, "budget_rate": f"{br:.2f}"} for a, n, u, bq, br, _, _, _ in PLAN],
      ["account", "account_name", "unit", "budget_amount", "budget_units", "budget_rate"])

print(f"wrote {len(ledger)} ledger rows, {len(bank)} bank rows, {len(PLAN)} budget rows")
print(f"planted: 4 timing, 3 amount, 2 reference, 2 unbooked, 1 accrual ({ACCRUAL:,.0f}), 1 duplicate ({DUPLICATE:,.2f})")
