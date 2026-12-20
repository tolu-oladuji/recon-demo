# Plan, match, tie out — with a memory layer

Three things a finance close needs, run on real published numbers, sharing one memory layer.

    python run_demo.py

No installs for the demo. Standard library only, Python 3.9 or later, about a second.
`fetch_data.py` refreshes the data from source and is the only file that touches the network.

## What it does

**1. Matching.** The book against what cleared. Three passes by rule, tightest first, then what
will not pair: settled short, settled late, cleared under a different reference, cleared with
nothing booked, booked with nothing cleared, booked twice. 43 of 50 lines pair automatically.

**2. Against plan.** City of Austin, FY2026 operating budget versus actual through Q4.
8.43bn budgeted, 7.51bn spent, 11% under, across 1,133 department-and-expense lines. 505 lines
miss by enough to matter.

**3. Tie out.** Netflix regional revenue, Q1 2025 to Q3 2026. Four identities checked on all 28
region-quarters, 140 checks, every one holding to the dollar. Then the year on year movement
split into organic, currency and hedging.

## The memory layer, which is the actual point

Nothing above is interesting on its own. This is:

| section | flagged | cleared from the store | asked a person |
|---|---|---|---|
| matching | 9 | 0 | 9 |
| against plan | 505 | 287 | 218 |
| tie out | 15 | 12 | 3 |
| **total** | **529** | **299** | **230** |

**Twelve dispositions, written once each, answered 299 exceptions.**

The agent never sees the dataset. One exception is handed itself, plus how the same kind of break
on the same thing was called before, and nothing else. `run_demo.py` prints one of those payloads
in full so you can see its size. It stays that size whether the book has fifty lines or fifty
thousand, the wording stays consistent because it is recalled rather than written again, and
every automatic clear names the person who made that call once.

Recall works two ways, and both are in here:

- **across time** — Netflix, where Q2's currency flag is answered by what someone wrote in Q1.
  The store is barred from seeing its own future: a quarter is only ever answered by quarters
  before it, which is why the first quarter has to do the work.
- **across peers** — Austin, where one call on *Regular wages - full-time* being vacancy savings
  answers the same line in every other department that has it.

The matching section starts cold on purpose. With nothing on record it clears nothing, which is
what the first close looks like.

And the store is not magic. 214 of Austin's 505 misses match no known pattern and still go to a
person. It answers what has been answered before and says nothing about the rest.

## Where the numbers come from

| | |
|---|---|
| Austin budget and actuals | [data.austintexas.gov, dataset g5k8-8sud](https://data.austintexas.gov/Budget-and-Finance/Program-Budget-Operating-Budget-Vs-Expense-Raw-Dat/g5k8-8sud) — real published budget, real actuals |
| Austin spend lines (the book) | same dataset, Austin Resource Recovery FY2026 |
| Netflix regional revenue | Regional Information sheet of the quarterly financials workbook, Netflix investor relations |

One thing is constructed, and it is named in `match_agent.py`: the cleared side of the match.
A reconciliation needs two independent records of the same payments and nobody publishes a bank
statement, so the second side is derived from the real book with the six breaks applied, seeded
so every run gives the same answer. Everything else is as published.

## The two decisions worth arguing about

**Rules do the matching and the tie-out, not a model.** Amounts, dates, references and identities
are arithmetic. A model asked whether two numbers agree will eventually say yes when they do not,
and leave nothing to audit. The model's work starts after that, on the exceptions, where the
question is "what is this and what did we call it last time".

**The history is state, not prompt.** Keeping it out of the context window is what makes the cost
flat, the wording consistent and the clears auditable. The whole design is in `context_store.py`,
which is 60 lines.

## Files

| file | what it does |
|---|---|
| `fetch_data.py` | pulls both datasets from source and writes the CSVs |
| `match_agent.py` | the three matching passes, and the derived cleared side |
| `plan_agent.py` | budget versus actual, and what counts as a miss |
| `netflix_tieout.py` | the four identities, the currency flag, the bridge |
| `context_store.py` | the memory layer |
| `run_demo.py` | runs all three and prints it |
