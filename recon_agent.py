"""Ties out Netflix's published regional revenue table.

Four identities have to hold on every region in every quarter. They come from the disclosure
itself, not from me:

  1. constant currency revenues  = reported + constant currency adjustment + hedging
  2. prior year less hedging     = prior year reported + prior year hedging
  3. reported change             = reported / prior year reported - 1
  4. constant currency change    = cc revenues / prior year less hedging - 1

Rules check them, not a model. 1 and 2 are arithmetic and must hold to the dollar. 3 and 4 are
compared against percentages Netflix publishes rounded to the whole point, so anything inside half
a point is rounding and anything outside it is a real break.

A fifth check is not arithmetic: where currency moves the number more than two percent of revenue,
the region is flagged so the quarter is not read as trading.
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

DOLLAR_TOLERANCE = 1.0        # figures are in thousands; identities must hold to the dollar
ROUNDING_TOLERANCE = 0.005    # published percentages are rounded to the whole point
FX_MATERIAL = 0.02            # currency worth more than 2% of revenue needs saying out loud


def load(basis="quarter"):
    with open(os.path.join(DATA, "netflix_regional.csv"), encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["basis"] == basis]
    for r in rows:
        for k, v in list(r.items()):
            if k not in ("period_end", "basis", "prior_period_end", "region", "region_name"):
                r[k] = float(v) if v not in ("", None) else None
    rows.sort(key=lambda r: (r["period_end"], r["region"]))
    return rows


def reconcile(basis="quarter"):
    rows = load(basis)
    checks = 0
    exceptions = []

    for r in rows:
        tag = f"{r['region']} {r['period_end']}"

        # 1. the constant currency build
        checks += 1
        built = r["reported_revenue"] + r["cc_adjustment"] + r["hedging_in_revenue"]
        gap = round(built - r["cc_revenue"], 2)
        if abs(gap) > DOLLAR_TOLERANCE:
            exceptions.append({
                "type": "CC_BUILD_DOES_NOT_TIE", "region": r["region"], "period": r["period_end"],
                "amount": gap,
                "detail": f"reported + cc adjustment + hedging = {built:,.0f}, "
                          f"published cc revenues = {r['cc_revenue']:,.0f}, out by {gap:,.0f}",
            })

        # 2. the prior year build
        checks += 1
        built_py = r["py_reported_revenue"] + r["py_hedging_in_revenue"]
        gap_py = round(built_py - r["py_revenue_less_hedging"], 2)
        if abs(gap_py) > DOLLAR_TOLERANCE:
            exceptions.append({
                "type": "PRIOR_YEAR_BUILD_DOES_NOT_TIE", "region": r["region"], "period": r["period_end"],
                "amount": gap_py,
                "detail": f"prior year reported + hedging = {built_py:,.0f}, "
                          f"published = {r['py_revenue_less_hedging']:,.0f}, out by {gap_py:,.0f}",
            })

        # 3. the reported growth rate
        checks += 1
        calc = r["reported_revenue"] / r["py_reported_revenue"] - 1
        r["_calc_reported_change"] = calc
        diff = calc - r["published_reported_change"]
        if abs(diff) > ROUNDING_TOLERANCE:
            exceptions.append({
                "type": "REPORTED_CHANGE_OFF", "region": r["region"], "period": r["period_end"],
                "amount": diff,
                "detail": f"calculated {calc:.2%} against published {r['published_reported_change']:.0%}, "
                          f"{abs(diff)*100:.1f} points apart",
            })

        # 4. the constant currency growth rate
        checks += 1
        calc_cc = r["cc_revenue"] / r["py_revenue_less_hedging"] - 1
        r["_calc_cc_change"] = calc_cc
        diff_cc = calc_cc - r["published_cc_change"]
        if abs(diff_cc) > ROUNDING_TOLERANCE:
            exceptions.append({
                "type": "CC_CHANGE_OFF", "region": r["region"], "period": r["period_end"],
                "amount": diff_cc,
                "detail": f"calculated {calc_cc:.2%} against published {r['published_cc_change']:.0%}, "
                          f"{abs(diff_cc)*100:.1f} points apart",
            })

        # 5. not arithmetic: is currency doing the talking this quarter
        checks += 1
        fx_weight = abs(r["cc_adjustment"]) / r["reported_revenue"]
        if fx_weight > FX_MATERIAL:
            exceptions.append({
                "type": "CURRENCY_MOVED_THE_NUMBER", "region": r["region"], "period": r["period_end"],
                "amount": r["cc_adjustment"],
                "detail": f"currency is worth {r['cc_adjustment']:,.0f} on {r['reported_revenue']:,.0f} "
                          f"of revenue ({fx_weight:.1%}); reported growth {calc:.1%} against "
                          f"{calc_cc:.1%} before currency",
            })

    return {"rows": rows, "checks_run": checks, "exceptions": exceptions}


if __name__ == "__main__":
    out = reconcile()
    print(f"{len(out['rows'])} region-quarters, {out['checks_run']} checks")
    print(f"exceptions: {len(out['exceptions'])}")
    for e in out["exceptions"]:
        print(f"  {e['type']:<32} {e['region']:<6} {e['period']}  {e['detail']}")
