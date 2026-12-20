"""Pulls Netflix's published regional revenue table and writes it to data/netflix_regional.csv.

Source: the Regional Information sheet of Netflix's quarterly website financials workbook,
published on their investor relations site. The CSV is committed so the demo runs offline;
re-run this to refresh it.

    python fetch_data.py

Every figure in this project comes from that file. Nothing is invented.
"""
import csv, os, sys, urllib.request, datetime

SOURCE = ("https://s22.q4cdn.com/959853165/files/doc_financials/2026/q3/"
          "Q3-26-Website-Financials.xlsx")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
XLSX = os.path.join(DATA, "netflix_website_financials.xlsx")
OUT = os.path.join(DATA, "netflix_regional.csv")

# column positions on the Regional Information sheet
C = {"region": 0, "reported": 6, "cc_adj": 8, "hedging": 10, "cc_revenue": 12,
     "py_reported": 14, "py_hedging": 16, "py_less_hedging": 18,
     "reported_change": 20, "cc_change": 22}


def download():
    os.makedirs(DATA, exist_ok=True)
    print(f"downloading {SOURCE}")
    req = urllib.request.Request(SOURCE, headers={"User-Agent": "netflix-recon-demo"})
    with urllib.request.urlopen(req, timeout=60) as r, open(XLSX, "wb") as f:
        f.write(r.read())
    print(f"saved {os.path.getsize(XLSX):,} bytes")


def extract():
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, data_only=True, read_only=True)
    rows = list(wb["Regional Information"].iter_rows(values_only=True))

    out, period, basis, prior = [], None, None, None
    for r in rows:
        if not r:
            continue
        head = r[C["reported"]]
        if isinstance(head, str) and "Months Ended" in head:
            basis = "quarter" if head.startswith("Three") else "twelve_months"
            period = prior = None
            continue
        if isinstance(head, datetime.datetime):
            if period is None:
                period = head.date().isoformat()
                py = r[C["py_reported"]]
                prior = py.date().isoformat() if isinstance(py, datetime.datetime) else None
            continue
        label = r[C["region"]]
        if not isinstance(label, str) or "(" not in label:
            continue
        code = label[label.rindex("(") + 1: label.rindex(")")]
        if code not in ("UCAN", "EMEA", "LATAM", "APAC"):
            continue

        def num(key):
            v = r[C[key]]
            return v if isinstance(v, (int, float)) else None

        out.append({
            "period_end": period, "basis": basis, "prior_period_end": prior,
            "region": code, "region_name": label[:label.rindex("(")].strip(),
            "reported_revenue": num("reported"),
            "cc_adjustment": num("cc_adj"),
            "hedging_in_revenue": num("hedging"),
            "cc_revenue": num("cc_revenue"),
            "py_reported_revenue": num("py_reported"),
            "py_hedging_in_revenue": num("py_hedging"),
            "py_revenue_less_hedging": num("py_less_hedging"),
            "published_reported_change": num("reported_change"),
            "published_cc_change": num("cc_change"),
        })

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    q = sum(1 for o in out if o["basis"] == "quarter")
    print(f"wrote {len(out)} rows to {OUT}  ({q} quarterly, {len(out)-q} twelve-month)")
    print("periods:", sorted({o['period_end'] for o in out if o['basis']=='quarter'}))


if __name__ == "__main__":
    if "--offline" not in sys.argv:
        download()
    extract()
