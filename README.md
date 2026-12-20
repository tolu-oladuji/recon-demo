# Reconciliation and variance demo

A working, scaled-down version of the close process I described: match the bank feed to the
ledger, raise only what does not match, and split the remaining budget gap into price, volume,
mix and timing so the reviewer sees the why.

Run it:

    python run_demo.py

No installs. Standard library only, Python 3.9 or later. Takes about a second.

## How it is put together

| file | what it does |
|---|---|
| `make_data.py` | builds the synthetic ledger, bank feed and budget, and plants the breaks |
| `recon_agent.py` | three matching passes, tightest first, then classifies what is left over |
| `context_store.py` | the memory layer. prior dispositions, and the rule for what gets recalled |
| `variance_agent.py` | splits the budget gap into price, volume, mix and timing |
| `run_demo.py` | runs the whole close and prints it |

## The two decisions worth arguing about

**Deterministic code does the matching, not the model.** Amounts, dates and references are matched
by rule. A model that matches numbers will eventually match the wrong ones and leave no way to
tell which. The model's work starts after the matching, on the exceptions only, where the question
is "what is this and what did we do last time" rather than "do these two numbers agree".

**The history is state, not prompt.** The agent never sees the ledger. Each exception is handed
its own break plus how the same vendor and account were resolved the last time they broke, and
nothing else. `run_demo.py` prints one of those context payloads in full so you can see its size.
Three consequences: the context stays flat as the ledger grows, the explanations stay consistent
from close to close because they are built from the same recalled decisions, and every auto-clear
points at a named person who made that call once, which is what makes it auditable.

An unbooked bank item has no account yet, so for those the recall falls back to the vendor. That
is the only key that exists at that point.

## What it prints

On this month's data: 36 of 43 ledger rows match automatically, nine exceptions are raised, six of
them clear themselves from prior dispositions, and three reach a human. The variance bridge ties
to the penny, and `run_demo.py` asserts that before it prints anything, so a wrong split fails
loudly rather than quietly.
