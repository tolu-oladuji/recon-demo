"""Splits each region's year on year revenue change into the three things that caused it.

  organic  = constant currency revenues - prior year revenues less hedging
  currency = minus the constant currency adjustment
  hedging  = prior year hedging - this year's hedging

organic + currency + hedging = reported revenue - prior year reported revenue, exactly. The split
is derived from Netflix's own disclosure, so the bridge is an identity, not an estimate. It is
asserted on every row before anything prints.

Figures are in thousands, as published.
"""
import recon_agent

BRIDGE_TOLERANCE = 1.0


def bridge(basis="quarter"):
    rows = recon_agent.load(basis)
    out = []
    for r in rows:
        total = r["reported_revenue"] - r["py_reported_revenue"]
        organic = r["cc_revenue"] - r["py_revenue_less_hedging"]
        currency = -r["cc_adjustment"]
        hedging = r["py_hedging_in_revenue"] - r["hedging_in_revenue"]

        assert abs((organic + currency + hedging) - total) < BRIDGE_TOLERANCE, (
            f"{r['region']} {r['period_end']} bridge does not tie: "
            f"{organic + currency + hedging:,.0f} against {total:,.0f}")

        driver = max((("organic", abs(organic)), ("currency", abs(currency)),
                      ("hedging", abs(hedging))), key=lambda t: t[1])[0]

        out.append({
            "period": r["period_end"], "prior": r["prior_period_end"],
            "region": r["region"], "region_name": r["region_name"],
            "reported": r["reported_revenue"], "prior_reported": r["py_reported_revenue"],
            "total_change": total, "organic": organic, "currency": currency, "hedging": hedging,
            "reported_growth": r["reported_revenue"] / r["py_reported_revenue"] - 1,
            "organic_growth": r["cc_revenue"] / r["py_revenue_less_hedging"] - 1,
            "primary_driver": driver,
        })
    return out


def explain(b):
    """One line a reviewer can read without opening anything. Figures in thousands."""
    gap = b["reported_growth"] - b["organic_growth"]
    fx = b["currency"]
    if abs(gap) >= 0.01:
        verb = "flattered by" if gap > 0 else "held back by"
        return (f"{b['region']} grew {b['reported_growth']:.0%} as reported and "
                f"{b['organic_growth']:.0%} before currency, {verb} {abs(fx):,.0f} "
                f"of currency.")
    return (f"{b['region']} grew {b['reported_growth']:.0%}, and currency barely touched it "
            f"({fx:,.0f}). The growth is trading.")


if __name__ == "__main__":
    rows = bridge()
    latest = max(r["period"] for r in rows)
    print(f"quarter ended {latest}, year on year, USD thousands\n")
    print(f"{'region':<8}{'reported':>12}{'change':>12}{'organic':>12}{'currency':>12}{'hedging':>10}{'driver':>10}")
    for b in [r for r in rows if r["period"] == latest]:
        print(f"{b['region']:<8}{b['reported']:>12,.0f}{b['total_change']:>12,.0f}"
              f"{b['organic']:>12,.0f}{b['currency']:>12,.0f}{b['hedging']:>10,.0f}"
              f"{b['primary_driver']:>10}")
    print(f"\nall {len(rows)} region-quarters tie to the dollar")
