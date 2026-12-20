# Netflix regional revenue: tie-out, exception memory, and the currency bridge

Seven quarters of Netflix's published regional revenue, closed one quarter at a time. The
reconciliation is checked by rule, the exceptions that survive carry their own history, and the
year on year movement is split into trading, currency and hedging.

Run it:

    python run_demo.py

No installs for the demo itself. Standard library only, Python 3.9 or later. About a second.

## The numbers are Netflix's

`data/netflix_regional.csv` is extracted from the Regional Information sheet of Netflix's
quarterly financials workbook, published on their investor relations site. Four regions, seven
quarters, Q1 2025 to Q3 2026, in thousands of dollars as published.

`fetch_data.py` downloads that workbook and rebuilds the CSV, so the figures can be traced back
to source rather than taken on trust. It needs `openpyxl`; the demo does not.

## What it does

**Ties out.** Four identities have to hold on all 28 region-quarters, and they come from the
disclosure, not from me:

| | |
|---|---|
| constant currency revenues | reported + currency adjustment + hedging |
| prior year less hedging | prior year reported + prior year hedging |
| reported change | reported / prior year reported - 1 |
| constant currency change | cc revenues / prior year less hedging - 1 |

140 checks, zero breaks. Every one holds to the dollar. The growth rates reproduce from the
underlying figures to within the rounding Netflix publishes at. A tie-out that passes is the
point: it means the only things left on the desk are judgement calls.

**Flags what arithmetic cannot settle.** Where currency is worth more than two percent of a
region's revenue, the quarter cannot be read as trading, and the region is flagged. That happens
15 times out of 28. The widest is LATAM in Q1 2025: 8% growth as reported, 27% before currency.

**Remembers the call.** The first time a region is flagged, a person writes down what it is. Every
later quarter, that break arrives with the earlier call attached and clears itself. Across the
seven quarters: 15 flags, 3 decisions by a person, 12 answered from the store.

| quarter | flagged | cleared | to a person |
|---|---|---|---|
| 2025-03-31 | 3 | 0 | 3 |
| 2025-06-30 | 2 | 2 | 0 |
| 2025-09-30 | 2 | 2 | 0 |
| 2025-12-31 | 1 | 1 | 0 |
| 2026-03-31 | 3 | 3 | 0 |
| 2026-06-30 | 2 | 2 | 0 |
| 2026-09-30 | 2 | 2 | 0 |

**Bridges the movement.** Year on year change splits into organic, currency and hedging, and the
three sum to the reported change exactly. It is an identity derived from the disclosure, not an
estimate, and it is asserted on every row before anything prints.

## How it is put together

| file | what it does |
|---|---|
| `fetch_data.py` | downloads Netflix's workbook and extracts the regional table to CSV |
| `recon_agent.py` | the four identity checks plus the currency materiality flag |
| `context_store.py` | the memory layer: what gets recalled, and what never leaves it |
| `variance_agent.py` | the organic / currency / hedging bridge |
| `run_demo.py` | closes the seven quarters in order and prints it |

## The two decisions worth arguing about

**Rules do the tie-out, not a model.** Identities are arithmetic. A model asked to check whether
two numbers agree will eventually say yes when they do not, and leave nothing to audit. The
model's work starts after the tie-out, on the exceptions, where the question is "what is this and
what did we call it last time" rather than "do these agree".

**The history is state, not prompt.** The agent never sees the table. One exception is handed
itself, plus how that region's same break was dispositioned in an earlier quarter, and nothing
else. `run_demo.py` prints one of those payloads in full so you can see its size. It stays that
size whether this is four regions or four hundred cost centres, the wording stays consistent
across quarters because it is recalled rather than written fresh, and every automatic clear
points back at a named person who made that call once.

The store is also not allowed to see its own future: `recall` only returns dispositions from
quarters earlier than the one being closed, which is why the first quarter has nothing to lean on
and needs three decisions.
