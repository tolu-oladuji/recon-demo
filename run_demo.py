"""End to end: reconcile, recall, triage, then explain the variance.

Run it with no arguments and no installs:   python run_demo.py

What to watch for is the CONTEXT PAYLOAD section. That is the whole input the model gets for one
exception. It does not contain the ledger. It contains the break and how the same vendor and
account were resolved last time. That is the design point.
"""
import csv, json, os
import recon_agent, variance_agent, context_store

HERE = os.path.dirname(os.path.abspath(__file__))
LINE = "-" * 78


def rule(t=""):
    print(f"\n{LINE}\n{t}\n{LINE}" if t else LINE)


def triage(exc):
    """Decide what happens to one exception, using only its own context payload."""
    ctx = context_store.context_for(exc)
    prior = ctx["prior_dispositions"]
    for p in prior:
        if p["break_type"] == exc["type"]:
            return ctx, "AUTO-CLEARED", p["resolution"], f"seen before, closed by {p['resolved_by']}"
    if exc["type"] == "AMOUNT_MISMATCH" and abs(exc["difference"]) < 500:
        return ctx, "AUTO-CLEARED", "Under the 500 review threshold. Posted to the settlement difference account.", "rule, not memory"
    if exc["type"] == "DUPLICATE_IN_LEDGER":
        return ctx, "FOR REVIEW", "Looks like a double key. Needs AP to confirm before reversal.", "no prior on this pair"
    return ctx, "FOR REVIEW", "No prior disposition on this vendor and account. A human decides, and the decision is written back.", "first time"


def main():
    context_store.seed_history()

    rule("1. RECONCILIATION")
    r = recon_agent.reconcile()
    auto = len(r["matched"])
    tot = r["ledger_rows"]
    print(f"ledger rows            {r['ledger_rows']}")
    print(f"bank rows              {r['bank_rows']}")
    print(f"matched automatically  {auto}  ({auto/tot*100:.0f}% of the ledger)")
    print(f"exceptions raised      {len(r['exceptions'])}")

    rule("2. MEMORY. what each exception is handed, and what it is not")
    decisions, shown = [], False
    for e in r["exceptions"]:
        ctx, verdict, note, why = triage(e)
        decisions.append((e, verdict, note, why))
        if not shown and ctx["prior_dispositions"]:
            print("CONTEXT PAYLOAD for one exception, in full:\n")
            print(json.dumps(ctx, indent=2, default=str))
            print("\nThat is everything the model sees. No ledger, no bank file, no other account.")
            shown = True

    rule("3. TRIAGE")
    cleared = [d for d in decisions if d[1] == "AUTO-CLEARED"]
    review = [d for d in decisions if d[1] == "FOR REVIEW"]
    for e, verdict, note, why in decisions:
        amt = e.get("difference") or e.get("ledger_amount") or e.get("bank_amount") or 0
        print(f"\n  [{verdict}] {e['type']} - {e['vendor']}  ({amt:,.2f})")
        print(f"      {e['detail']}")
        print(f"      -> {note}")
        print(f"      basis: {why}")
    print(f"\n  cleared without a human: {len(cleared)} of {len(decisions)}")
    print(f"  on the reviewer's desk:  {len(review)} of {len(decisions)}")

    rule("4. VARIANCE, with the timing breaks stripped out")
    # an accrual that has not cleared the bank is a timing difference, not overspend.
    timing = {}
    for e in r["exceptions"]:
        if e["type"] == "IN_LEDGER_NOT_IN_BANK":
            a = e["account"]
            q = next((float(x["quantity"]) for x in recon_agent.read("ledger.csv")
                      if x["entry_id"] == e["entry_id"]), 0.0)
            cur = timing.setdefault(a, {"amount": 0.0, "units": 0.0})
            cur["amount"] += e["ledger_amount"]; cur["units"] += q

    rows = variance_agent.investigate(timing)
    print(f"{'account':<22}{'budget':>14}{'actual':>14}{'variance':>13}{'driver':>10}")
    for v in rows:
        print(f"{v['account_name']:<22}{v['budget']:>14,.0f}{v['actual']:>14,.0f}"
              f"{v['variance']:>13,.0f}{v['primary_driver']:>10}")

    rule("5. WHAT THE REVIEWER READS")
    for v in rows[:4]:
        print(f"\n  {variance_agent.explain(v)}")
        print(f"      price {v['price']:>12,.0f}   volume {v['volume']:>12,.0f}   "
              f"mix {v['mix']:>10,.0f}   timing {v['timing']:>12,.0f}")

    rule("6. WRITE BACK. every human decision becomes next month's memory")
    for e, verdict, note, why in decisions:
        if verdict == "FOR REVIEW":
            context_store.remember(e["vendor"], e["account"], e["type"], note, "reviewer",
                                   e.get("ledger_amount") or e.get("bank_amount"))
            print(f"  stored: {e['vendor']} / {e['account']} / {e['type']}")
    print("\n  Next close, those breaks arrive with their own history attached and clear themselves.")
    rule()


if __name__ == "__main__":
    main()
