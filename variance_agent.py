"""Variance Investigator.

Takes actuals by account against budget and splits the gap into four parts, so the reviewer sees
the why and not just the number:

  price   (rate moved)      = (actual_rate - budget_rate) * budget_units
  volume  (quantity moved)  = (actual_units - budget_units) * budget_rate
  mix     (the cross term)  = (actual_rate - budget_rate) * (actual_units - budget_units)
  timing  (period, not real)= the unreconciled accrual sitting in the account this month

price + volume + mix + timing = the total variance, exactly. The bridge has to tie or it is wrong,
so the agent asserts that before it writes anything.
"""
import csv, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


def read(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def investigate(timing_by_account=None):
    timing_by_account = timing_by_account or {}
    ledger = read("ledger.csv")
    budget = {b["account"]: b for b in read("budget.csv")}

    actual_amt = defaultdict(float)
    actual_units = defaultdict(float)
    for r in ledger:
        actual_amt[r["account"]] += float(r["amount"])
        actual_units[r["account"]] += float(r["quantity"])

    out = []
    for acct, b in budget.items():
        ba = float(b["budget_amount"]); bu = float(b["budget_units"])
        # the budget_rate column is rounded for presentation. derive it, or the bridge will not tie.
        br = ba / bu if bu else 0.0
        aa = round(actual_amt.get(acct, 0.0), 2); au = actual_units.get(acct, 0.0)
        ar = aa / au if au else 0.0

        # strip the timing noise out before splitting price from volume, and take its units with it
        t = timing_by_account.get(acct, {"amount": 0.0, "units": 0.0})
        timing = round(t["amount"], 2)
        aa_real = aa - timing
        au_real = au - t["units"]
        ar_real = aa_real / au_real if au_real else 0.0

        price = round((ar_real - br) * bu, 2)
        volume = round((au_real - bu) * br, 2)
        mix = round((ar_real - br) * (au_real - bu), 2)
        total = round(aa - ba, 2)

        # the bridge must tie to the penny
        bridge = round(price + volume + mix + timing, 2)
        assert abs(bridge - total) < 0.05, f"{acct} bridge {bridge} != variance {total}"

        driver = max((("rate", abs(price)), ("volume", abs(volume)),
                      ("mix", abs(mix)), ("timing", abs(timing))), key=lambda t: t[1])[0]

        out.append({
            "account": acct, "account_name": b["account_name"],
            "budget": ba, "actual": aa, "variance": total,
            "pct": round(total / ba * 100, 1) if ba else 0.0,
            "price": price, "volume": volume, "mix": mix, "timing": timing,
            "unit": b.get("unit", "units"),
            "budget_units": bu, "actual_units": au_real,
            "budget_rate": round(br, 2), "actual_rate": round(ar_real, 2),
            "primary_driver": driver,
        })
    out.sort(key=lambda r: abs(r["variance"]), reverse=True)
    return out


def explain(r):
    """One line a reviewer can read without opening anything."""
    d = r["primary_driver"]
    if d == "timing":
        return (f"{r['account_name']} is {abs(r['variance']):,.0f} "
                f"{'over' if r['variance'] > 0 else 'under'} budget, and {abs(r['timing']):,.0f} of that "
                f"is an accrual that has not cleared the bank. Real spend is close to plan.")
    if d == "rate":
        return (f"{r['account_name']} is {abs(r['variance']):,.0f} "
                f"{'over' if r['variance'] > 0 else 'under'} budget on rate: "
                f"{r['actual_rate']:,.0f} per {r['unit'].rstrip('s')} against {r['budget_rate']:,.0f} planned, "
                f"on {r['actual_units']:,.0f} {r['unit']}.")
    if d == "volume":
        return (f"{r['account_name']} is {abs(r['variance']):,.0f} "
                f"{'over' if r['variance'] > 0 else 'under'} budget on volume: "
                f"{r['actual_units']:,.0f} {r['unit']} against {r['budget_units']:,.0f} planned, "
                f"at roughly the planned rate.")
    return (f"{r['account_name']} is {abs(r['variance']):,.0f} off plan, and no single driver "
            f"explains it. Rate and volume both moved.")


if __name__ == "__main__":
    for r in investigate():
        print(f"{r['account_name']:<22} var {r['variance']:>14,.2f}  "
              f"price {r['price']:>12,.0f}  volume {r['volume']:>12,.0f}  mix {r['mix']:>11,.0f}")
