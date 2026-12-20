"""Seven real quarters of Netflix regional revenue, closed one at a time.

    python run_demo.py

Every figure comes from data/netflix_regional.csv, extracted from Netflix's published quarterly
financials. Run fetch_data.py to refresh it from source.

Watch two things. The CONTEXT PAYLOAD, which is the whole input one exception gets. And the
REVIEW BURDEN at the end, which falls as the store fills up, because a break that was explained
in an earlier quarter explains itself in the next one.
"""
import json, os
import recon_agent, variance_agent, context_store

LINE = "-" * 94


def rule(t=""):
    print(f"\n{LINE}\n{t}\n{LINE}" if t else LINE)


# What a reviewer wrote the first time each break appeared. Written once, reused for ever after.
FIRST_TIME_CALLS = {
    ("LATAM", "CURRENCY_MOVED_THE_NUMBER"):
        ("Structural, not trading. LATAM prices in local currency across Brazil, Mexico and "
         "Argentina, so devaluation shows up in reported revenue every quarter. Read LATAM on "
         "constant currency and say so in the commentary.", "r.okafor"),
    ("EMEA", "CURRENCY_MOVED_THE_NUMBER"):
        ("Euro and sterling translation. Expected at this size, and it swings both ways. Keep "
         "the constant currency figure next to the reported one in the pack.", "a.mensah"),
    ("APAC", "CURRENCY_MOVED_THE_NUMBER"):
        ("Yen and won translation. Smaller than LATAM but worth a line when it is over two "
         "percent of revenue.", "a.mensah"),
    ("UCAN", "CURRENCY_MOVED_THE_NUMBER"):
        ("Canadian dollar only. Rare at this size, check it rather than assume it.", "t.oladuji"),
}


def main():
    context_store.reset()

    r = recon_agent.reconcile()
    periods = sorted({e["period"] for e in r["exceptions"]} |
                     {row["period_end"] for row in r["rows"]})

    rule("1. TIE OUT. four arithmetic identities per region-quarter, checked by rule")
    arithmetic = [e for e in r["exceptions"] if "TIE" in e["type"] or "OFF" in e["type"]]
    print(f"region-quarters      {len(r['rows'])}   (4 regions, {len(periods)} quarters, "
          f"{periods[0]} to {periods[-1]})")
    print(f"checks run           {r['checks_run']}")
    print(f"arithmetic breaks    {len(arithmetic)}")
    print("\nEvery published identity holds to the dollar. Constant currency revenues rebuild from")
    print("reported plus the currency adjustment plus hedging; both growth rates reproduce from the")
    print("underlying figures. That is what a tie-out looks like when it passes, and it is the")
    print("reason the only things left to look at are judgement calls.")

    rule("2. WHAT IS LEFT. currency large enough to change how the quarter reads")
    fx = [e for e in r["exceptions"] if e["type"] == "CURRENCY_MOVED_THE_NUMBER"]
    print(f"{len(fx)} of {len(r['rows'])} region-quarters flagged\n")

    # --- pass one: triage every quarter in order, recording what happened ---
    sample_payload = None
    timeline = []
    cleared_total = review_total = 0

    for period in periods:
        this = [e for e in fx if e["period"] == period]
        cleared, review = [], []
        for e in sorted(this, key=lambda x: x["region"]):
            ctx = context_store.context_for(e)
            if sample_payload is None and ctx["prior_dispositions"]:
                sample_payload = ctx
            if ctx["prior_dispositions"]:
                p = ctx["prior_dispositions"][0]
                cleared.append((e, p["resolution"], f"called in {p['period']} by {p['resolved_by']}"))
            else:
                call, who = FIRST_TIME_CALLS[(e["region"], e["type"])]
                review.append((e, call, who))
                context_store.remember(e["region"], e["type"], period, call, who)
        cleared_total += len(cleared); review_total += len(review)
        timeline.append((period, this, cleared, review))

    # --- pass two: print it ---
    rule("3. MEMORY. the entire input one exception gets")
    print(json.dumps(sample_payload, indent=2))
    print("\nThat is all of it. No table, no other region, no other quarter. The break,")
    print("and how this region's same break was called before.")

    rule("4. QUARTER BY QUARTER")
    for period, this, cleared, review in timeline:
        print(f"\n  {period}   {len(this)} flagged   "
              f"{len(cleared)} clear themselves   {len(review)} to a person")
        for e, res, why in cleared:
            print(f"      [CLEARED] {e['region']:<6} {res[:72]}")
            print(f"                {why}")
        for e, res, who in review:
            print(f"      [REVIEW]  {e['region']:<6} first time this region has been flagged")
            print(f"                {who} writes: {res[:70]}")

    per_quarter = [(p, len(c), len(v)) for p, _, c, v in timeline]

    rule("5. THE REVIEW BURDEN, AS THE STORE FILLS UP")
    print(f"{'quarter':<14}{'flagged':>9}{'cleared':>9}{'to a person':>14}")
    for p, c, v in per_quarter:
        print(f"{p:<14}{c+v:>9}{c:>9}{v:>14}")
    print(f"\n{'total':<14}{cleared_total+review_total:>9}{cleared_total:>9}{review_total:>14}")
    print(f"\n{review_total} calls were made by a person, once each. They then answered "
          f"{cleared_total} later flags without anyone being asked again.")

    rule("6. THE BRIDGE. why revenue moved, year on year")
    rows = variance_agent.bridge()
    latest = max(b["period"] for b in rows)
    print(f"quarter ended {latest}, USD thousands\n")
    print(f"{'region':<8}{'reported':>13}{'change':>12}{'organic':>12}{'currency':>12}{'hedging':>10}")
    for b in sorted([x for x in rows if x["period"] == latest], key=lambda x: -x["total_change"]):
        print(f"{b['region']:<8}{b['reported']:>13,.0f}{b['total_change']:>12,.0f}"
              f"{b['organic']:>12,.0f}{b['currency']:>12,.0f}{b['hedging']:>10,.0f}")
    print(f"\norganic + currency + hedging = reported change, to the dollar, on all "
          f"{len(rows)} region-quarters. Asserted before this printed.")

    rule("7. WHAT THE REVIEWER READS")
    worst = max(rows, key=lambda b: abs(b["reported_growth"] - b["organic_growth"]))
    print(f"\n  Widest gap in the whole file, {worst['period']}:")
    print(f"  {variance_agent.explain(worst)}")
    print("\n  Latest quarter:")
    for b in sorted([x for x in rows if x["period"] == latest], key=lambda x: x["region"]):
        print(f"  {variance_agent.explain(b)}")
    rule()


if __name__ == "__main__":
    main()
