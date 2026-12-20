"""Numbers against plan. City of Austin, FY2026 operating budget versus actual, through Q4.

Real published budget and real actuals: 1,133 department-and-expense-line combinations worth
250,000 dollars or more of budget. The question this answers is the one a planner is asked at
year end: of everything that missed, which misses mean something.

Four classifications, in the order they are tested:

  NOTHING_SPENT      budget was set, nothing was drawn at all
  FULLY_DRAWN        actual equals budget to the dollar, which is a transfer or an allocation
                     rather than a spending decision, and should not be read as "on plan"
  OVERSPEND          actual above budget by more than the thresholds
  UNDERSPEND         actual below budget by more than the thresholds

Thresholds are both-or-nothing: a miss has to be worth at least 500,000 dollars AND at least
10 percent of the line. A large percentage on a small line is noise, and a large number on a
huge line often is too.
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MATERIAL_DOLLARS = 500_000
MATERIAL_PERCENT = 0.10


def load():
    with open(os.path.join(DATA, "austin_plan_actual.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["budget"] = float(r["budget"])
        r["actual"] = float(r["actual"])
        r["variance"] = round(r["actual"] - r["budget"], 2)
        r["variance_pct"] = r["variance"] / r["budget"] if r["budget"] else 0.0
    return rows


def classify(rows=None):
    rows = rows if rows is not None else load()
    totals = {"budget": sum(r["budget"] for r in rows), "actual": sum(r["actual"] for r in rows)}
    exceptions = []

    for r in rows:
        v, pct = r["variance"], r["variance_pct"]
        kind = None
        if r["actual"] == 0 and r["budget"] > 0:
            kind = "NOTHING_SPENT"
        elif abs(v) < 0.01:
            kind = "FULLY_DRAWN"
        elif abs(v) >= MATERIAL_DOLLARS and abs(pct) >= MATERIAL_PERCENT:
            kind = "OVERSPEND" if v > 0 else "UNDERSPEND"
        if not kind:
            continue
        exceptions.append({
            "type": kind, "department": r["department"], "expense_line": r["expense_line"],
            "budget": r["budget"], "actual": r["actual"],
            "variance": v, "variance_pct": pct,
            "detail": {
                "NOTHING_SPENT": f"{r['budget']:,.0f} budgeted, nothing drawn",
                "FULLY_DRAWN":   f"{r['actual']:,.0f} drawn against {r['budget']:,.0f}, exactly",
                "OVERSPEND":     f"{r['actual']:,.0f} against {r['budget']:,.0f}, over by "
                                 f"{v:,.0f} ({pct:.0%})",
                "UNDERSPEND":    f"{r['actual']:,.0f} against {r['budget']:,.0f}, under by "
                                 f"{abs(v):,.0f} ({abs(pct):.0%})",
            }[kind],
        })

    exceptions.sort(key=lambda e: -abs(e["variance"]))
    return {"rows": rows, "totals": totals, "exceptions": exceptions}


if __name__ == "__main__":
    out = classify()
    t = out["totals"]
    print(f"{len(out['rows'])} lines   budget {t['budget']:,.0f}   actual {t['actual']:,.0f}   "
          f"variance {t['actual']-t['budget']:,.0f}")
    from collections import Counter
    for k, n in Counter(e["type"] for e in out["exceptions"]).most_common():
        print(f"  {k:<16}{n:>5}")
    print(f"\nlargest ten:")
    for e in out["exceptions"][:10]:
        print(f"  {e['type']:<14}{e['department'][:28]:<30}{e['expense_line'][:30]:<32}{e['variance']:>16,.0f}")
