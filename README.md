# 💰 Pay Off

**Stop paying credit-card interest and late fees — and abolish debt together.**

Pay Off is a single-file, full-stack reference implementation of a consumer fintech that pays your credit-card balance the moment it's due (killing interest and late fees), lets you repay on cheaper, transparent terms, and — on top of that — turns a slice of the money you *used to waste on the banks* into **collective relief that the members themselves control.**

It ships as one runnable file, [`PayDebt.py`](PayDebt.py), that is simultaneously a **client application**, an **online server / web app**, a **JSON REST API**, and a **financial model** — no build step, no dependencies beyond the Python standard library.

> ⚖️ **Reality check.** This is a faithful *simulation and reference implementation*, not a licensed financial product. Operating the real thing is regulated money-movement + lending, and a randomized debt-forgiveness pool raises additional consumer-finance, tax, and gaming-law questions. Run `python3 PayDebt.py --roadmap` for exactly what stands between this code and production. Nothing here is financial advice.

---

## Overview

Every year, Americans pay **~$205 billion** in credit-card interest and fees — **~$160B** in interest, **~$14B** in late fees (hitting ~45 million people), and **~$31B** in other fees. That money leaves ordinary households and never comes back.

Pay Off attacks that in two layers:

1. **The service** — a compliant, risk-priced payoff/repayment product that stops interest and late fees for the individual, always priced *below* what the bank would charge and capped at a 36% APR-equivalent.
2. **The mission — a 3% "solution tax" that belongs to the people, not the company.** It repurposes wasted money into collective relief:
   - **2% → the People's Fund**, governed by **direct democracy**: every member gets one vote, and every $10,000 it collects is spent on whatever the membership is voting for.
   - **1% → the Debt-Abolition Pool**, which every $10,000 spends **in full** to wipe out the credit-card debt of **randomly chosen** members who are in debt.

The result is a machine that quietly redirects money from bank penalties into **debt cancellation and community-chosen good** — potentially hundreds of millions of dollars a year at scale, decided by and returned to the very people who use it.

---

## The power it gives back to the people (in full detail)

The 3% solution tax is the heart of the mission. It is **not the company's revenue** — it is a collective treasury owned by the membership. Here is exactly how it works and why it matters.

### The 2% — The People's Fund (direct democracy)

- Two-thirds of the solution tax flows into a **civic fund that the members govern directly.**
- **One member, one vote.** Anyone who uses the app can cast — or change — a vote at any time on the standing ballot:
  | Choice | What it does |
  |---|---|
  | **Abolish** | Wipe out more members' credit-card debt at random |
  | **Relief** | Targeted hardship relief — clear debt for the *most-burdened* members first |
  | **Literacy** | Fund free financial-literacy & budgeting grants for members |
  | **Lower fees** | Rebate members to lower everyone's cost of using Pay Off |
- **It actually spends.** Every time the fund reaches **$10,000**, that tranche is automatically spent on whatever choice is currently winning the vote. The community isn't asked to "trust us" — the money moves, on-chain-of-custody through a real double-entry ledger, the instant the majority has spoken.
- Because the fund is continuously refilled and continuously spent by the live vote, it behaves like a **rolling participatory budget**: the membership is *always* deciding what the next $10,000 of their collective money does.

**Why this is powerful:** it converts a fee into a franchise. The people who were being charged interest and late fees become a voting bloc that directs a growing pool of money toward whatever they collectively believe helps them most. In practice, most votes go to *abolish* — so the 2% amplifies the 1%, and the members choose to free each other.

### The 1% — The Debt-Abolition Pool (a no-strings jubilee)

- One-third of the solution tax flows into a pool whose only job is to **erase real debt.**
- Every time it reaches **$10,000**, the whole $10,000 is spent **in full**, selecting **random** members who are currently carrying credit-card debt and paying their balances down — no application, no strings, no repayment. If one person's debt is smaller than the tranche, it keeps drawing random members until the whole $10,000 is deployed.
- It is a recurring **"debt jubilee lottery":** the more the community uses the service, the more often someone, somewhere, wakes up debt-free.

### How much money this hands back to the people

The solution tax is levied on *payoff volume* — the balances Pay Off advances. At scale, the numbers compound fast:

| Annual payoff volume | 2% People's Fund (member-directed) | 1% Abolition Pool (random) | If members vote "abolish", combined debt cancelled |
|---|---|---|---|
| $1B | $20M/yr | $10M/yr (~1,500 people freed) | up to **$30M/yr** |
| $10B | $200M/yr | $100M/yr (~15,000 people freed) | up to **$300M/yr** |
| $100B | $2B/yr | $1B/yr (~150,000 people freed) | up to **$3B/yr** |

And that is *on top of* the interest and late fees the service stops in the first place — which at 10 million users is roughly **$9.6B/year** of savings that stays in members' pockets (see `python3 PayDebt.py --impact`).

**The through-line:** money that used to flow *out* of ordinary households and *into* bank penalties is turned around and handed back — some as personal savings, some as debt cancelled at random, and a growing share spent however the members themselves vote. That is the power: a consumer-finance product that doubles as a **member-owned redistribution engine.**

---

## Quick start

No dependencies. Python 3.9+.

```bash
# Just run it — opens Pay Off in its own desktop app window
python3 PayDebt.py

# Prefer a normal browser tab instead of an app window
python3 PayDebt.py --browser

# Verify every engine (no network, no installs) — 82 self-tests
python3 PayDebt.py --selftest

# Headless server (prints the URL; no window) — for hosting / API use
python3 PayDebt.py --serve

# See the civic model live: the 2% democratic fund + the 1% random jubilee
python3 PayDebt.py --civic

# One full payoff → repay → recycle cycle in the terminal
python3 PayDebt.py --demo

# Monte-Carlo a cohort of thousands (jubilees + votes fire at scale)
python3 PayDebt.py --simulate

# National savings + civic-tax impact model (grounded in CFPB figures)
python3 PayDebt.py --impact

# 100-year financial projections (conservative / base / optimistic)
python3 PayDebt.py --projections all --csv proj.csv --chart proj.png

# Strategy docs
python3 PayDebt.py --roadmap   # regulatory / licensing roadmap
python3 PayDebt.py --pitch     # investor pitch-deck outline
python3 PayDebt.py --plan      # idea → global-scale execution timeline
```

---

## For client / application / online-server use

The same file is a desktop **client app**, a normal **web app**, and an **online server**, and it can launch as any of the three:

- **Desktop app window** (default) — run `python3 PayDebt.py` (or `--app`, or `--serve --open`). It starts the local server and opens Pay Off in a dedicated **app window** (a Chromium-family browser in `--app` mode — no address bar, its own taskbar entry), auto-picking a free port. Inside the window, the footer has an **"↗ Open in a regular browser tab"** link for popping the same session out into a normal tab at any time.
- **Default browser tab** — run `python3 PayDebt.py --browser` to skip the app window and open Pay Off as a normal tab in your default web browser instead.
- **Fallback chain** — if no Chromium-family browser is installed, app-window mode automatically falls back to your default browser, then to just printing the URL for you to open manually. Nothing ever hard-fails just because a specific browser isn't present.
- **Online server / API host** — run `python3 PayDebt.py --serve` for a headless server that prints its URL and opens no window at all. Point any browser at it, or drive the REST API from another app.

### Web client
- A responsive single-page app (mobile-first) with tabs: **Home**, **Repay**, **Give Back**, **Impact**.
- Deep-linkable: `/?uid=<id>#give` opens a member's session straight to the civic tab.
- Health check at `/healthz`.

### REST API

| Method & path | Purpose |
|---|---|
| `GET /` | The web client (single HTML page) |
| `GET /healthz` | Liveness probe |
| `GET /api/state?uid=<id>` | Full dashboard: cards, payoffs, treasury, **civic pools & live vote** |
| `GET /api/civic` | Current ballot tally + fund balances |
| `GET /api/projections?scenario=base` | 100-year model rows |
| `POST /api/signup` | Create a member (`name, email, credit_score, monthly_income, monthly_debt`) |
| `POST /api/link_card` | Link a card (`uid`) |
| `POST /api/quote` | Price a payoff incl. the 3% tax breakdown (`uid, card_id, term_days, installments`) |
| `POST /api/recommend` | Optimizer: the payoff amount that maximizes the member's savings |
| `POST /api/payoff` | Execute a payoff (`uid, card_id, amount_cents?, term_days, installments`) |
| `POST /api/repay` | Make a repayment (`payoff_id, amount_cents?`) — may tip a pool over $10k |
| `POST /api/vote` | Cast/change a member's civic vote (`uid, choice`) |

Hardening: 1 MiB request cap, uniform `400/404/500` JSON errors (no stack-trace leakage), a single lock-guarded SQLite connection in WAL mode, and a `X-Content-Type-Options: nosniff` header on every response.

### Persistence & operations
- **SQLite** file DB (default `paydebt.db`, override with `--db`), created and migrated automatically — old databases from earlier versions are ALTER-upgraded in place, never wiped.
- `--reset` wipes and re-seeds; `--seed-capital <dollars>` sets the starting revolving float (default **$35,000**, honoring the origin story).

---

## Architecture

One file, layered cleanly:

- **Data layer** — SQLite schema + migrations: `users`, `cards`, `payoffs`, `repayments`, a double-entry `ledger`, a `treasury` (capital + both civic pools), `abolishments`, `votes`, `civic_disbursements`. Indexed on every hot foreign key.
- **Risk engine** — logistic underwriting → probability of default → **risk-based pricing** capped at a **36% APR-equivalent** usury limit, KYC + velocity fraud checks, term-aware affordability.
- **Fee / repayment engine** — installment amortization, an optimizer that finds the **max-savings** payoff amount, and a settlement **waterfall** (principal → fee → 1% abolition → 2% civic).
- **Civic engine** — the debt-abolition jubilee (`_maybe_run_jubilee`), the member vote (`cast_vote` / `civic_tally`), and the auto-executing people's fund (`_maybe_execute_civic` / `execute_civic`) with real per-choice effects.
- **Treasury** — the revolving lending float is modeled honestly: it can *run out*, and defaults book real losses.
- **Model** — logistic-adoption + unit-economics projections (1–100y, three scenarios) and a CFPB-grounded national impact model.
- **Web app** — embedded SPA + JSON REST API over `http.server`.

---

## The lending stays honest

A civic mission only works if the underlying business is sound, so the engine refuses to cheat:

- **It only advances when the member comes out ahead** — the service fee must be below the interest + late fees you'd otherwise pay.
- **It prices risk within the law** — if a term can't be priced under the 36% APR cap, it's declined with a suggested longer term rather than pushed through.
- **It doesn't lend at a loss** — selective approval + risk-based pricing keep defaults low and the book profitable (see `--simulate`). At base-case scale: ~20M users, ~$5B revenue, ~$1.5B profit, and **~$310B of cumulative member savings** over the horizon.

The 3% solution tax rides *on top* of this sound core and is shown transparently in every quote, so members always see exactly what they save for themselves and what they contribute to everyone.

---

## Command reference

| Command | What it does |
|---|---|
| *(no arguments)* | Open Pay Off in a desktop app window |
| `--app` | Same as no arguments — explicit desktop app window |
| `--browser` | Open Pay Off as a normal tab in your default web browser |
| `--serve [--port N] [--open] [--db PATH] [--reset]` | Run the web client + REST API (headless unless `--open`) |
| `--selftest` | Run the full engine test suite (82 checks) |
| `--demo` | One full payoff → repay → recycle cycle, with the tax breakdown |
| `--civic` | The 2% democratic fund + the 1% random jubilee, live |
| `--simulate [N]` | Monte-Carlo N synthetic members (default 5,000) |
| `--projections [scenario] [--years N] [--csv P] [--chart P]` | 100-year model |
| `--impact` | National savings + civic-tax impact model |
| `--roadmap` / `--pitch` / `--plan` | Regulatory roadmap / pitch deck / execution timeline |
| `--seed-capital <dollars>` | Starting revolving float (default 35000) |

---

*Built as a single standalone Python monolith — real backend, real underwriting, real treasury, real votes. The mission: turn the money Americans waste on interest and late fees into relief they own and direct themselves.*
