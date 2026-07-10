# Pay Off — Overview

**One line:** a consumer-fintech client/server app that stops your credit-card interest and late fees — and turns a 3% "solution tax" into member-owned debt relief.

## What it is
A single, dependency-free Python file ([`PayDebt.py`](PayDebt.py)) that runs as a **web client**, an **online server**, a **JSON REST API**, and a **financial model** at once. Start it with `python3 PayDebt.py --serve --open`.

## What it does for a person
- Pays your credit-card balance the moment it's due → **interest stops, late fees vanish.**
- You repay on cheaper, transparent, installment terms — always priced **below the bank** and capped at a **36% APR-equivalent.**
- An optimizer recommends the payoff amount that **maximizes your savings.**

## What it does for the people (the mission)
Every payoff carries a flat **3% solution tax** that belongs to the members, not the company:

| Share | Pool | How it's spent |
|---|---|---|
| **2%** | **The People's Fund** | **Direct democracy.** One member, one vote. Every $10,000 is automatically spent on whatever the membership is voting for: abolish debt, targeted hardship relief, literacy grants, or fee rebates. |
| **1%** | **Debt-Abolition Pool** | Every $10,000 is spent **in full** to wipe out the credit-card debt of **randomly chosen** members in debt — a recurring, no-strings "debt jubilee." |

## Why it matters — money handed back
Americans lose **~$205B/year** to card interest and fees. Pay Off redirects that:
- At 10M users, it keeps **~$9.6B/year** of interest & late fees in members' pockets.
- On $10B of annual payoff volume, the tax hands the people **$200M/year to direct by vote** + **$100M/year of random debt cancellation (~15,000 people freed)** — and because most vote to *abolish*, up to **$300M/year of debt** gets cancelled.

The people who were being charged the fees become a voting bloc that owns and directs a growing pool of relief — for each other.

## Under the hood
Real SQLite backend + double-entry ledger, logistic underwriting with usury-capped risk-based pricing, a revolving treasury that can genuinely run dry, the debt-jubilee + auto-executing vote engine, a 100-year projection model, and an embedded responsive web app + REST API. **82 self-tests** (`--selftest`), zero third-party dependencies.

## Try it
```bash
python3 PayDebt.py --civic     # watch the 2% vote-fund + 1% jubilee free real members
python3 PayDebt.py --serve --open
```

> Reference implementation / simulation — not a licensed product and not financial advice. See `--roadmap` for the compliance path.
