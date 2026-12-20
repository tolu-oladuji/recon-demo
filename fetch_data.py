"""Pulls the two real datasets this demo runs on and writes them to data/.

    python fetch_data.py

1. City of Austin, FY2026 operating budget against actual expenditure, through Q4.
   Socrata dataset g5k8-8sud on data.austintexas.gov. Real published plan and real actuals:
   8.10bn budgeted, 7.76bn spent, 36 departments.

2. Netflix regional revenue by quarter, Q1 2025 to Q3 2026, from the Regional Information
   sheet of their quarterly financials workbook on the investor relations site.

The CSVs are committed so the demo runs offline. Re-run this to refresh them. Only this file
touches the network, and only the Netflix step needs openpyxl.
"""
import csv, json, os, sys, urllib.request, urllib.parse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

AUSTIN = "https://data.austintexas.gov/resource/g5k8-8sud.json"
AUSTIN_PAGE = "https://data.austintexas.gov/Budget-and-Finance/Program-Budget-Operating-Budget-Vs-Expense-Raw-Dat/g5k8-8sud"
NETFLIX_XLSX = ("https://s22.q4cdn.com/959853165/files/doc_financials/2026/q3/"
                "Q3-26-Website-Financials.xlsx")


def get_json(url, params):
    q = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    req = urllib.request.Request(f"{url}?{q}", headers={"User-Agent": "plan-recon-demo"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def write(name, rows, cols):
    path = os.path.join(DATA, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader(); w.writerows(rows)
    print(f"  wrote {len(rows):>5} rows -> {name}")


def austin():
    print(f"City of Austin FY2026 budget vs actual\n  {AUSTIN_PAGE}")

    # (a) department x expense line, for the plan against actual comparison
    rows = get_json(AUSTIN, {
        "$select": "department_name,expense_name,sum(budget) as budget_total,"
                   "sum(expenditures) as actual_total,count(*) as lines",
        "$where": "budget_fiscal_year=2026 AND budget > 0",
        "$group": "department_name,expense_name",
        "$limit": "50000",
    })
    plan = []
    for r in rows:
        b, a = float(r["budget_total"]), float(r["actual_total"])
        if b < 250_000:          # keep the material lines; the tail is thousands of tiny ones
            continue
        plan.append({"department": r["department_name"], "expense_line": r["expense_name"],
                     "budget": f"{b:.2f}", "actual": f"{a:.2f}", "source_lines": r["lines"]})
    plan.sort(key=lambda r: (r["department"], -abs(float(r["actual"]) - float(r["budget"]))))
    write("austin_plan_actual.csv", plan,
          ["department", "expense_line", "budget", "actual", "source_lines"])

    # (b) individual spend lines from one department, used as the ledger for matching
    rows = get_json(AUSTIN, {
        "$select": "department_name,program_name,expense_code,expense_name,unit_name,expenditures",
        "$where": "budget_fiscal_year=2026 AND department_name='Austin Resource Recovery' "
                  "AND expenditures > 25000",
        "$order": "expenditures DESC",
        "$limit": "48",
    })
    ledger = []
    for i, r in enumerate(rows):
        ledger.append({
            "entry_id": f"JE-{20250 + i}",
            "department": r["department_name"], "program": r["program_name"],
            "expense_code": r["expense_code"], "expense_line": r["expense_name"],
            "unit": r.get("unit_name", ""), "amount": f"{float(r['expenditures']):.2f}",
        })
    write("austin_ledger.csv", ledger,
          ["entry_id", "department", "program", "expense_code", "expense_line", "unit", "amount"])


def netflix():
    print(f"Netflix regional revenue\n  {NETFLIX_XLSX}")
    import openpyxl
    xlsx = os.path.join(DATA, "netflix_website_financials.xlsx")
    req = urllib.request.Request(NETFLIX_XLSX, headers={"User-Agent": "plan-recon-demo"})
    with urllib.request.urlopen(req, timeout=90) as r, open(xlsx, "wb") as f:
        f.write(r.read())

    C = {"region": 0, "reported": 6, "cc_adj": 8, "hedging": 10, "cc_revenue": 12,
         "py_reported": 14, "py_hedging": 16, "py_less_hedging": 18,
         "reported_change": 20, "cc_change": 22}
    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=True)
    out, period, basis, prior = [], None, None, None
    for r in wb["Regional Information"].iter_rows(values_only=True):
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
        g = lambda k: r[C[k]] if isinstance(r[C[k]], (int, float)) else None
        out.append({"period_end": period, "basis": basis, "prior_period_end": prior,
                    "region": code, "region_name": label[:label.rindex("(")].strip(),
                    "reported_revenue": g("reported"), "cc_adjustment": g("cc_adj"),
                    "hedging_in_revenue": g("hedging"), "cc_revenue": g("cc_revenue"),
                    "py_reported_revenue": g("py_reported"),
                    "py_hedging_in_revenue": g("py_hedging"),
                    "py_revenue_less_hedging": g("py_less_hedging"),
                    "published_reported_change": g("reported_change"),
                    "published_cc_change": g("cc_change")})
    write("netflix_regional.csv", out, list(out[0].keys()))


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "austin"):
        austin()
    if which in ("all", "netflix"):
        netflix()
