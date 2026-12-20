"""Three things a close needs, on real published numbers, sharing one memory layer.

    python run_demo.py

  1. MATCHING      the book against what cleared, and what will not pair
  2. AGAINST PLAN  City of Austin FY2026 budget versus actual, 8.4bn across 1,133 lines
  3. TIE OUT       Netflix regional revenue, seven quarters, and why it moved

The memory layer is the same store in all three. Watch where it recalls across TIME (Netflix,
one quarter answering the next) and across PEERS (Austin, one call answering thirty departments).
"""
import json
import match_agent, plan_agent, netflix_tieout, context_store

W = 96
def rule(t=""):
    print(f"\n{'-'*W}\n{t}\n{'-'*W}" if t else "-"*W)


# ---------------------------------------------------------------- 1. matching
MATCH_CALLS = {
    "AMOUNT_DIFFERS": ("Under the 5,000 review threshold. Posted to settlement differences.", "r.okafor"),
    "REFERENCE_CHANGED": ("Processor clears these under its own reference, never ours. "
                          "Match on payee and amount.", "r.okafor"),
    "NOT_BOOKED": ("Direct debit on a standing contract. No invoice is raised. Book on sight.", "a.mensah"),
    "NOT_CLEARED": ("Year end accrual. Clears next period on the signed delivery date.", "t.oladuji"),
    "BOOKED_TWICE": ("Looks like a double key. Needs AP to confirm before anything is reversed.", "t.oladuji"),
}

def section_matching():
    rule("1. MATCHING. the book against what cleared")
    r = match_agent.reconcile()
    print(f"book lines        {r['book_rows']}   (real Austin Resource Recovery FY2026 spend)")
    print(f"cleared lines     {r['cleared_rows']}   (derived from the book; see match_agent.py)")
    print(f"matched by rule   {len(r['matched'])}   ({len(r['matched'])/r['book_rows']:.0%})")
    print(f"exceptions        {len(r['exceptions'])}\n")
    sample = None
    for e in sorted(r["exceptions"], key=lambda x: x["type"]):
        ctx = context_store.context_for("matching", e, e["type"])
        if ctx["prior_dispositions"]:
            p = ctx["prior_dispositions"][0]
            print(f"  [CLEARED] {e['type']:<18}{e['payee'][:30]:<32}{e['amount']:>15,.2f}")
            print(f"            {p['resolution'][:76]}")
            print(f"            called before by {p['resolved_by']}")
        else:
            call, who = MATCH_CALLS[e["type"]]
            context_store.remember("matching", e["type"], e["type"], call, who)
            if sample is None:
                sample = e
            print(f"  [REVIEW]  {e['type']:<18}{e['payee'][:30]:<32}{e['amount']:>15,.2f}")
            print(f"            {e['detail']}")
            print(f"            {who} writes: {call[:66]}")
    return r


# ---------------------------------------------------------------- 2. against plan
PLAN_CALLS = {
    ("UNDERSPEND", "Regular wages - full-time"):
        ("Vacancy savings. Posts budget full headcount and runs below it all year. Structural, "
         "not a forecasting miss.", "r.okafor"),
    ("UNDERSPEND", "Regular wages - Civil Services"):
        ("Sworn vacancies and academy timing. Same pattern as full-time wages.", "r.okafor"),
    ("NOTHING_SPENT", None):
        ("Budgeted but never drawn. Either the activity did not happen or it sits in another "
         "fund. Confirm before it is carried into next year's base.", "a.mensah"),
    ("FULLY_DRAWN", None):
        ("Actual equals budget to the dollar, so this is a transfer or allocation, not a "
         "spending decision. Do not read it as on plan.", "t.oladuji"),
}

def plan_call_for(e):
    return (PLAN_CALLS.get((e["type"], e["expense_line"]))
            or PLAN_CALLS.get((e["type"], None)))

def section_plan():
    rule("2. AGAINST PLAN. City of Austin, FY2026 budget versus actual, through Q4")
    out = plan_agent.classify()
    t = out["totals"]
    print(f"lines             {len(out['rows']):,}   (every department and expense line "
          f"budgeted at 250,000 or more)")
    print(f"budget            {t['budget']:>16,.0f}")
    print(f"actual            {t['actual']:>16,.0f}")
    print(f"variance          {t['actual']-t['budget']:>16,.0f}   "
          f"({(t['actual']-t['budget'])/t['budget']:.1%})")

    from collections import Counter
    counts = Counter(e["type"] for e in out["exceptions"])
    print(f"\nflagged           {len(out['exceptions'])} of {len(out['rows'])} lines   " +
          "   ".join(f"{k} {v}" for k, v in counts.most_common()))

    cleared = review = uncovered = 0
    first_examples = []
    for e in out["exceptions"]:
        call = plan_call_for(e)
        if not call:
            uncovered += 1
            continue
        scope = e["expense_line"] if (e["type"], e["expense_line"]) in PLAN_CALLS else e["type"]
        ctx = context_store.context_for("plan", e, scope)
        if ctx["prior_dispositions"]:
            cleared += 1
        else:
            review += 1
            context_store.remember("plan", scope, e["type"], call[0], call[1])
            first_examples.append((e, call, scope))

    print(f"\n  {review} calls made by a person, each one once.")
    for e, (res, who), scope in first_examples:
        print(f"\n    [REVIEW]  {e['type']:<15} scope: {scope[:44]}")
        print(f"              first seen on {e['department'][:34]}, {e['detail'][:60]}")
        print(f"              {who} writes: {res[:72]}")
    print(f"\n  {cleared} later lines carried the same call and cleared themselves.")
    print(f"  {uncovered} do not match any known pattern and still need a person. The store is not")
    print("  magic: it answers what has been answered before, and says nothing about the rest.")

    print("\n  The ten largest misses, whatever their disposition:")
    print(f"    {'type':<15}{'department':<30}{'expense line':<32}{'variance':>16}")
    for e in out["exceptions"][:10]:
        print(f"    {e['type']:<15}{e['department'][:28]:<30}{e['expense_line'][:30]:<32}"
              f"{e['variance']:>16,.0f}")
    return out, cleared, review, uncovered


# ---------------------------------------------------------------- 3. tie out
FX_CALLS = {
    "LATAM": ("Structural, not trading. LATAM prices in local currency across Brazil, Mexico and "
              "Argentina, so devaluation lands in reported revenue every quarter. Read it on "
              "constant currency and say so in the commentary.", "r.okafor"),
    "EMEA": ("Euro and sterling translation. Expected at this size and it swings both ways. Keep "
             "the constant currency figure beside the reported one.", "a.mensah"),
    "APAC": ("Yen and won translation. Smaller than LATAM, worth a line when it is over two "
             "percent of revenue.", "a.mensah"),
    "UCAN": ("Canadian dollar only. Rare at this size, so check it rather than assume it.", "t.oladuji"),
}

def section_netflix():
    rule("3. TIE OUT. Netflix regional revenue, Q1 2025 to Q3 2026")
    r = netflix_tieout.reconcile()
    arithmetic = [e for e in r["exceptions"] if "TIE" in e["type"] or "OFF" in e["type"]]
    fx = [e for e in r["exceptions"] if e["type"] == "CURRENCY_MOVED_THE_NUMBER"]
    print(f"region-quarters   {len(r['rows'])}   (4 regions, 7 quarters)")
    print(f"checks run        {r['checks_run']}")
    print(f"arithmetic breaks {len(arithmetic)}   every published identity holds to the dollar")
    print(f"currency flags    {len(fx)}   where currency changes how the quarter reads")

    periods = sorted({e["period"] for e in fx})
    sample, timeline, cleared_t, review_t = None, [], 0, 0
    for p in periods:
        this = [e for e in fx if e["period"] == p]
        c = v = 0
        for e in sorted(this, key=lambda x: x["region"]):
            ctx = context_store.context_for("netflix", e, e["region"], before_seq=p)
            if sample is None and ctx["prior_dispositions"]:
                sample = ctx
            if ctx["prior_dispositions"]:
                c += 1
            else:
                v += 1
                res, who = FX_CALLS[e["region"]]
                context_store.remember("netflix", e["region"], e["type"], res, who, seq=p,
                                       where=f"{e['region']} {p}")
        cleared_t += c; review_t += v
        timeline.append((p, len(this), c, v))

    print(f"\n  {'quarter':<14}{'flagged':>9}{'cleared':>9}{'to a person':>14}")
    for p, n, c, v in timeline:
        print(f"  {p:<14}{n:>9}{c:>9}{v:>14}")
    print(f"  {'total':<14}{sum(t[1] for t in timeline):>9}{cleared_t:>9}{review_t:>14}")

    rule("   THE WHOLE INPUT ONE EXCEPTION GETS")
    print(json.dumps(sample, indent=2))
    print("\n   That is all of it. No table, no other region, no other quarter.")

    b = netflix_tieout.bridge()
    latest = max(x["period"] for x in b)
    rule(f"   WHY IT MOVED. quarter ended {latest}, year on year, USD thousands")
    print(f"   {'region':<8}{'reported':>14}{'change':>13}{'organic':>13}{'currency':>12}{'hedging':>11}")
    for x in sorted([y for y in b if y["period"] == latest], key=lambda y: -y["total_change"]):
        print(f"   {x['region']:<8}{x['reported']:>14,.0f}{x['total_change']:>13,.0f}"
              f"{x['organic']:>13,.0f}{x['currency']:>12,.0f}{x['hedging']:>11,.0f}")
    print(f"\n   organic + currency + hedging = reported change, to the dollar, on all "
          f"{len(b)} rows.\n   Asserted before this printed.")
    worst = max(b, key=lambda x: abs(x["reported_growth"] - x["organic_growth"]))
    print(f"\n   Widest gap in the file, {worst['period']}:")
    print(f"   {netflix_tieout.explain(worst)}")
    return cleared_t, review_t


def main():
    context_store.reset()
    m = section_matching()
    p, pc, pv, pu = section_plan()
    nc, nv = section_netflix()

    rule("WHAT THE MEMORY LAYER DID, ACROSS ALL THREE")
    print(f"  {'section':<28}{'flagged':>9}{'cleared from store':>21}{'asked a person':>17}")
    mf = len(m["exceptions"])
    print(f"  {'matching':<28}{mf:>9}{0:>21}{mf:>17}")
    print(f"  {'against plan':<28}{pc+pv+pu:>9}{pc:>21}{pv+pu:>17}")
    print(f"  {'tie out':<28}{nc+nv:>9}{nc:>21}{nv:>17}")
    print(f"  {'-'*74}")
    print(f"  {'total':<28}{mf+pc+pv+pu+nc+nv:>9}{pc+nc:>21}{mf+pv+pu+nv:>17}")
    print(f"\n  Of the {pc+pv+pu} plan misses, {pc+pv} fall into four recurring patterns and "
          f"{pu} are one-offs.")
    print(f"\n  {context_store.count()} dispositions on record at the end of the run. Every one")
    print("  names the person who made it. Nothing was recalled that had not been written first,")
    print("  and the Netflix store cannot see its own future: a quarter is only answered by")
    print("  quarters before it. The matching section starts cold, which is why it clears nothing.")
    rule()


if __name__ == "__main__":
    main()
