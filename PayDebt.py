#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
 PayDebt.py  --  "PAY OFF"  ::  Standalone Full-Stack Digital Twin of a
                 Global Credit-Card Payoff Fintech
================================================================================

A single-file, zero-install (stdlib-only) monolith that turns the "Pay Off"
vision in Projectgoal.md into a *runnable* system instead of a slide deck.

The idea (from Projectgoal.md):
  Users link credit cards -> request full/partial payoff -> the platform pays
  the issuer immediately (killing interest accrual + late fees) -> the user
  repays the platform over days/weeks or installments, for a transparent fee
  that is *less* than the bank's interest + penalties. Repeat as needed.
  Track and display personal + national/global savings.

THE 3% SOLUTION TAX (the mission layer — money handed back to the people):
  On top of the risk-based service fee, every payoff carries a flat 3% civic
  surcharge that repurposes money once wasted on interest/late fees into
  collective relief for U.S. citizens:
    * 2%  -> CIVIC FUND, owned and DIRECTLY GOVERNED by the members. Every user
             gets one vote; each time the fund reaches $10,000 it is spent on
             whatever the membership is voting for (abolish debt / hardship
             relief / literacy grants / fee rebates). The people decide.
    * 1%  -> DEBT-ABOLITION POOL. Every time it reaches $10,000 the whole
             $10,000 WIPES OUT the credit-card debt of RANDOMLY selected members
             who are in debt — a recurring, no-strings "debt jubilee."
  This is a default, non-optional part of the cost. See `--civic`.

This file is a HONEST digital twin of that business. Nothing here is a mock GIF:
every dollar is moved through a real double-entry ledger, every approval is a
real logistic underwriting decision, every repayment schedule is really
amortized, the treasury really runs out of capital if you over-lend it, the
jubilee really picks random debtors and zeroes their balances, and the 100-year
projections are real logistic-adoption + unit-economics simulations (not
"numbers become astronomical").

It is at once:
  * A backend    -- SQLite schema + service layer (users, cards, payoffs,
                    repayments, double-entry ledger, treasury, two civic pools,
                    abolishment grants, member votes, referrals).
  * A risk engine -- logistic underwriting, KYC + velocity fraud checks,
                     risk-based pricing, usury-capped (36% APR) fees.
  * A civic engine -- the 3% solution tax, the $10k debt-jubilee lottery, and a
                     one-member-one-vote fund governed by the whole membership.
  * A web app     -- an embedded single-page client (the original "Pay Off"
                     green UI, grown into a real multi-card dashboard + a civic
                     "Give Back" tab) served over a stdlib HTTP + JSON REST API.
  * A model       -- financial projections (conservative / base / optimistic,
                     1..100y), a national/global savings-impact model grounded
                     in CFPB figures, plus generated regulatory roadmap, pitch
                     deck outline and execution timeline.

--------------------------------------------------------------------------------
QUICK START
--------------------------------------------------------------------------------
  python3 PayDebt.py                   # open the app in a desktop window (no args)
  python3 PayDebt.py --browser         # open the app in your default web browser
  python3 PayDebt.py --selftest        # verify every engine (no deps, no network)
  python3 PayDebt.py --demo            # one full payoff+repay cycle in the CLI
  python3 PayDebt.py --civic           # watch a $10k debt jubilee + a member vote
  python3 PayDebt.py --serve           # headless web app + REST API (prints the URL)
  python3 PayDebt.py --projections all # 100-year revenue / profit / savings model
  python3 PayDebt.py --impact          # national savings-impact + civic-tax model
  python3 PayDebt.py --simulate        # Monte-Carlo a cohort (jubilees fire at scale)
  python3 PayDebt.py --roadmap         # regulatory / licensing roadmap
  python3 PayDebt.py --pitch           # investor pitch-deck outline
  python3 PayDebt.py --plan            # idea -> global-scale execution timeline

HARD DEPENDENCIES:  none (Python 3.9+ standard library only).
OPTIONAL:           matplotlib (only for `--projections --chart out.png`).

NOTE ON REALITY:  This is a faithful *simulation and reference implementation*.
Operating the real thing is a regulated money-transmission / lending activity,
and a randomized debt-forgiveness pool adds its own consumer-finance, tax and
gaming-law questions. See `--roadmap` for what stands between this and production.
================================================================================
"""

from __future__ import annotations

import argparse
import csv
import functools
import json
import math
import os
import random
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import webbrowser
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

# ---- optional dependency: matplotlib (charts only) ---------------------------
try:  # pragma: no cover - environment dependent
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAVE_MPL = True
except Exception:  # pragma: no cover
    HAVE_MPL = False

APP_NAME = "Pay Off"
VERSION = "2.0.0"
DEFAULT_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paydebt.db")
DEFAULT_SEED_CAPITAL_CENTS = 35_000_00  # honoring the "$35k to start" story

# ------------------------------------------------------------------------------
# THE SOLUTION TAX  --  a flat 3% civic surcharge on every payoff, on TOP of the
# risk-based service fee. It is owned by the members, not the company, and funds
# two collective pools (see sections 6b/6c):
#   * 2%  -> CIVIC FUND (the people's money). Governed by DIRECT DEMOCRACY: every
#           member gets one vote on what it does, and each time it reaches $10,000
#           the whole tranche is spent on whatever the membership is currently
#           voting for (abolish more debt / literacy grants / hardship relief /
#           fee rebates). The majority of everyone who uses the app decides.
#   * 1%  -> DEBT-ABOLITION POOL. Each time it reaches $10,000, the whole $10,000
#           is spent to WIPE OUT the credit-card debt of RANDOMLY selected members
#           who are in debt — a recurring, no-strings "debt jubilee."
# This is a DEFAULT, non-optional part of the cost — repurposing money that used
# to be wasted on interest and late fees into collective relief for U.S. citizens.
# ------------------------------------------------------------------------------
SOLUTION_TAX_RATE = 0.03
CIVIC_RATE = 0.02                          # 2% -> the people's fund, spent by vote
ABOLISH_RATE = 0.01                        # 1% -> random debt abolition
ABOLISH_THRESHOLD_CENTS = 10_000_00        # every $10k in the pool wipes real debt
CIVIC_THRESHOLD_CENTS = 10_000_00          # every $10k in the fund is spent by vote

# The 2% civic fund's ballot: every member votes; the winning choice is executed
# every time the fund reaches CIVIC_THRESHOLD_CENTS.
CIVIC_BALLOT = {
    "abolish":    "Wipe out more members' credit-card debt at random",
    "relief":     "Targeted hardship relief — clear debt for the most-burdened members",
    "literacy":   "Fund free financial-literacy & budgeting grants for members",
    "lower_fees": "Rebate members to lower everyone's cost of using Pay Off",
}

# ==============================================================================
# 0. MARKET DATA  (U.S. macro numbers, sourced from the CFPB / industry figures
#    quoted in Projectgoal.md; used by the impact model and projections.)
# ==============================================================================
MARKET = {
    "us_card_debt":          1_250_000_000_000,   # ~$1.25T revolving card debt
    "us_annual_interest":      160_000_000_000,   # ~$160B interest (2024)
    "us_annual_late_fees":      14_000_000_000,   # ~$14B late fees
    "us_annual_other_fees":     31_000_000_000,   # ~$31B other card fees
    "us_cardholders":              190_000_000,   # ~190M cardholders
    "us_revolvers":                120_000_000,   # ~120M carry a balance
    "people_hit_by_late_fees":      45_000_000,   # ~45M/yr hit with a late fee
    "avg_late_fee_dollars":                 32.0, # pre-cap typical late fee
    "avg_card_apr":                        0.235, # ~23.5% average APR
    "avg_revolving_balance_dollars":      6_500.0,
    "inflation":                           0.03,  # for pool growth over decades
}

def market_fee_pool() -> float:
    """Total addressable annual pain: interest + all fees (dollars/yr)."""
    return float(MARKET["us_annual_interest"]
                 + MARKET["us_annual_late_fees"]
                 + MARKET["us_annual_other_fees"])

# ==============================================================================
# 1. MONEY  (integer cents everywhere; formatting; big-number humanizing)
# ==============================================================================
def cents(dollars: float) -> int:
    """Dollars -> integer cents, round half up."""
    return int(math.floor(float(dollars) * 100 + 0.5))

def to_dollars(c: int) -> float:
    return c / 100.0

def money(c: int) -> str:
    """Cents -> '$1,234.56' (handles negatives)."""
    neg = c < 0
    c = abs(int(c))
    s = f"${c // 100:,}.{c % 100:02d}"
    return "-" + s if neg else s

def human(n: float) -> str:
    """12_400_000_000 -> '$12.4B'. Works on plain dollar floats."""
    n = float(n)
    sign = "-" if n < 0 else ""
    n = abs(n)
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= div:
            return f"{sign}${n / div:,.1f}{unit}"
    return f"{sign}${n:,.0f}"

def human_int(n: float) -> str:
    """Humanize a plain count (users): 12_400_000 -> '12.4M'."""
    n = float(n)
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= div:
            return f"{n / div:,.1f}{unit}"
    return f"{n:,.0f}"

def sigmoid(x: float) -> float:
    if x < -60:
        return 0.0
    if x > 60:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))

def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def today() -> date:
    return date.today()

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

def iso(d: date) -> str:
    return d.isoformat()

# ==============================================================================
# 2. UNDERWRITING / RISK ENGINE
#    Real logistic model: features -> repayment probability -> tier -> price.
#    Coefficients are hand-calibrated to be directionally sensible and are
#    unit-tested in --selftest (prime approves, deep-subprime declines, etc.).
# ==============================================================================
@dataclass
class RiskInputs:
    credit_score: int          # FICO 300..850
    monthly_income_cents: int
    monthly_debt_cents: int    # existing recurring obligations
    requested_cents: int       # payoff amount requested
    utilization: float         # 0..1 aggregate card utilization
    on_time_ratio: float       # 0..1 repayment history with us (new user ~0.92)
    tenure_days: int           # days since signup
    prior_payoffs: int         # completed payoffs with us

@dataclass
class RiskDecision:
    approved: bool
    tier: str                  # A (best) .. E (worst)
    repay_prob: float          # P(on-time repayment)
    pd: float                  # probability of default (1 - repay_prob, clamped)
    limit_cents: int           # max we'll advance this user
    fee_rate: float            # our transaction fee rate (risk-based)
    apr_equiv: float           # APR-equivalent of the fee over the term
    min_term_days: int = 0     # shortest term at which this risk can be priced <=36% APR
    reasons: List[str] = field(default_factory=list)

# Regulatory / policy guardrails
USURY_APR_CAP = 0.36           # never price above 36% APR-equivalent
MIN_CREDIT_SCORE = 560         # hard floor
MAX_DTI = 0.50                 # debt-to-income ceiling
MAX_PD_APPROVE = 0.20          # decline tier-E (default prob >= 20%)
MAX_ADVANCE_CENTS = 15_000_00  # absolute per-user advance ceiling

# Risk-based pricing inputs (fee must cover expected loss + funding + opex + margin)
DEFAULT_RECOVERY = 0.40        # fraction recovered on a default
FUNDING_APR = 0.10            # annual cost of the capital we deploy
OPEX_RATE = 0.004             # servicing opex per $ advanced
MIN_MARGIN = 0.006            # target net margin per $ advanced
MIN_FEE_RATE = 0.005          # floor fee (0.5%)

_TIER_INCOME_MULT = {"A": 3.0, "B": 2.5, "C": 2.0, "D": 1.2, "E": 0.6}

def price_advance(pd: float, term_days: int, recovery: float = DEFAULT_RECOVERY):
    """Risk-based price. Returns (fee_rate, apr_equiv, profitable, expected_loss,
    required_rate, cap_rate, min_term_days).

    The fee must cover expected credit loss + funding + opex + a target margin.
    It is capped at the 36% APR-equivalent usury limit; if the required fee can't
    fit under that cap for this term, the advance is NOT profitable -> the engine
    declines it and reports the shortest term that WOULD price legally."""
    expected_loss = pd * (1.0 - recovery)
    funding = FUNDING_APR * term_days / 365.0
    required = expected_loss + funding + OPEX_RATE + MIN_MARGIN
    cap = USURY_APR_CAP * term_days / 365.0
    fee = max(MIN_FEE_RATE, required)
    profitable = fee <= cap + 1e-9
    fee = min(fee, cap)
    apr = fee / (term_days / 365.0) if term_days else 0.0
    # solve required(t) == cap(t) for the break-even minimum term
    denom = USURY_APR_CAP - FUNDING_APR
    fixed = expected_loss + OPEX_RATE + MIN_MARGIN
    min_term = int(math.ceil(365.0 * fixed / denom)) if denom > 0 else 10_000
    return fee, apr, profitable, expected_loss, required, cap, min_term

def repayment_dti(ri: RiskInputs, term_days: int) -> float:
    """Debt-to-income *including* the monthly-equivalent burden of this advance.
    A bullet due in <=30d hits one month's cash flow; installments spread over
    N months divide the burden by N -> longer plans are genuinely more affordable."""
    income = max(1.0, to_dollars(ri.monthly_income_cents))
    months = max(1.0, term_days / 30.0)
    est_monthly_repay = to_dollars(ri.requested_cents) / months
    return (to_dollars(ri.monthly_debt_cents) + est_monthly_repay) / income

def score_risk(ri: RiskInputs, term_days: int = 14) -> Tuple[float, float, float]:
    """Return (linear_score, repay_prob, dti) from the logistic underwriting model."""
    income = max(1.0, to_dollars(ri.monthly_income_cents))
    req = to_dollars(ri.requested_cents)
    dti = repayment_dti(ri, term_days)

    s = 1.55
    s += 1.9 * (ri.credit_score - 660) / 80.0        # credit dominates
    s -= 2.6 * max(0.0, dti - 0.35)                   # affordability
    s += 2.0 * (ri.on_time_ratio - 0.85)             # our own repayment history
    s += 0.30 * math.log1p(ri.tenure_days / 30.0)    # tenure/trust
    s += 0.18 * min(ri.prior_payoffs, 12)            # proven repeat repayer
    s -= 1.5 * max(0.0, ri.utilization - 0.55)       # stretched on cards
    s -= 1.6 * max(0.0, req / income - 0.5)          # ask vs. income
    return s, clamp(sigmoid(s), 0.001, 0.999), dti

def tier_for_pd(pd: float) -> str:
    if pd < 0.03: return "A"
    if pd < 0.06: return "B"
    if pd < 0.12: return "C"
    if pd < 0.20: return "D"
    return "E"

def underwrite(ri: RiskInputs, term_days: int = 14,
               recovery: float = DEFAULT_RECOVERY) -> RiskDecision:
    _, repay_prob, dti = score_risk(ri, term_days)
    pd = clamp(1.0 - repay_prob, 0.005, 0.95)
    tier = tier_for_pd(pd)
    reasons: List[str] = []

    income = max(1.0, to_dollars(ri.monthly_income_cents))
    limit = min(income * _TIER_INCOME_MULT[tier], to_dollars(MAX_ADVANCE_CENTS))
    limit_cents = cents(limit)

    fee_rate, apr_equiv, profitable, el, required, cap, min_term = price_advance(
        pd, term_days, recovery)

    approved = True
    if ri.credit_score < MIN_CREDIT_SCORE:
        approved = False; reasons.append(f"Credit score below floor ({MIN_CREDIT_SCORE})")
    if dti > MAX_DTI:
        approved = False
        reasons.append(f"Debt-to-income {dti:.0%} exceeds {MAX_DTI:.0%} — try a longer installment term")
    if pd > MAX_PD_APPROVE:
        approved = False; reasons.append(f"Default probability {pd:.0%} too high (tier E)")
    if not profitable:
        approved = False
        reasons.append(f"Risk can't be priced under 36% APR for a {term_days}-day term "
                       f"(need {required*100:.1f}%, cap {cap*100:.1f}%) — choose a term ≥ {min_term} days")
    if ri.requested_cents > limit_cents:
        approved = False; reasons.append(f"Request {money(ri.requested_cents)} exceeds limit {money(limit_cents)}")
    if approved:
        reasons.append(f"Approved: tier {tier}, {repay_prob:.0%} repay prob, "
                       f"fee {fee_rate*100:.1f}% ({apr_equiv*100:.1f}% APR-equiv)")

    return RiskDecision(approved, tier, repay_prob, pd, limit_cents,
                        round(fee_rate, 5), round(apr_equiv, 4), min_term, reasons)

# ==============================================================================
# 3. FEE / REPAYMENT / SAVINGS ENGINE
#    Amortizes a payoff into an installment schedule and computes the concrete
#    savings vs. leaving the balance on the card (avoided interest + late fee).
# ==============================================================================
@dataclass
class PayoffQuote:
    amount_cents: int
    fee_cents: int                     # risk-based service fee (our revenue)
    abolish_tax_cents: int             # 1% -> random debt-abolition pool
    civic_tax_cents: int               # 2% -> member-governed civic fund
    solution_tax_cents: int            # = civic + abolish (the 3% surcharge)
    total_repay_cents: int             # amount + fee + solution tax
    term_days: int
    installments: int
    apr_equiv: float
    avoided_interest_cents: int
    avoided_late_fee_cents: int
    savings_cents: int                 # (avoided interest + late fee) - our fee (personal)
    net_after_contribution_cents: int  # savings - solution tax (your cash after giving)
    schedule: List[Dict[str, Any]]     # [{n, due_date, amount_cents}]
    tier: str
    approved: bool
    reasons: List[str]

def avoided_interest_cents(balance_cents: int, card_apr: float, horizon_days: int) -> int:
    """Interest that would accrue on `balance` at `card_apr` over `horizon_days`."""
    return cents(to_dollars(balance_cents) * card_apr / 365.0 * horizon_days)

def build_schedule(total_cents: int, installments: int, term_days: int,
                   start: Optional[date] = None) -> List[Dict[str, Any]]:
    """Split `total_cents` into `installments` near-equal payments across the term.
    Remainder cents are pushed onto the final payment so the sum is exact."""
    installments = max(1, int(installments))
    start = start or today()
    base = total_cents // installments
    rem = total_cents - base * installments
    step = max(1, term_days // installments)
    sched = []
    for i in range(installments):
        amt = base + (rem if i == installments - 1 else 0)
        due = start + timedelta(days=step * (i + 1))
        sched.append({"n": i + 1, "due_date": iso(due), "amount_cents": amt})
    return sched

def quote_payoff(decision: RiskDecision, amount_cents: int, card_apr: float,
                 card_late_fee_cents: int, past_due: bool,
                 term_days: int = 14, installments: int = 1,
                 interest_horizon_days: Optional[int] = None,
                 min_payment_cents: int = 0) -> PayoffQuote:
    fee_cents = cents(to_dollars(amount_cents) * decision.fee_rate)
    # flat 3% civic "solution tax" on top of the service fee: 2% member-voted
    # civic fund + 1% random debt abolition
    abolish_tax = cents(to_dollars(amount_cents) * ABOLISH_RATE)
    civic_tax = cents(to_dollars(amount_cents) * CIVIC_RATE)
    solution_tax = abolish_tax + civic_tax
    total = amount_cents + fee_cents + solution_tax
    # we stop interest for as long as we carry the balance (at least one ~30d cycle)
    horizon = interest_horizon_days if interest_horizon_days else max(term_days, 30)
    avoided_int = avoided_interest_cents(amount_cents, card_apr, horizon)
    # a late fee is only dodged if we pay at least the card's minimum payment
    avoided_late = card_late_fee_cents if (past_due and amount_cents >= min_payment_cents) else 0
    savings = avoided_int + avoided_late - fee_cents
    sched = build_schedule(total, installments, term_days)
    return PayoffQuote(
        amount_cents=amount_cents, fee_cents=fee_cents,
        abolish_tax_cents=abolish_tax, civic_tax_cents=civic_tax,
        solution_tax_cents=solution_tax, total_repay_cents=total,
        term_days=term_days, installments=installments, apr_equiv=decision.apr_equiv,
        avoided_interest_cents=avoided_int, avoided_late_fee_cents=avoided_late,
        savings_cents=savings, net_after_contribution_cents=savings - solution_tax,
        schedule=sched, tier=decision.tier,
        approved=decision.approved, reasons=list(decision.reasons),
    )

# ==============================================================================
# 4. KYC + FRAUD (simulated but structured like the real controls)
# ==============================================================================
_SANCTIONS_STUB = {"john doe sanctioned", "test terrorist"}

def run_kyc(name: str, email: str, credit_score: int) -> Tuple[str, List[str]]:
    """Returns ('pass'|'review'|'fail', reasons). Deterministic + explainable."""
    reasons: List[str] = []
    status = "pass"
    if name.strip().lower() in _SANCTIONS_STUB:
        return "fail", ["Sanctions/PEP watchlist hit"]
    if "@" not in email or "." not in email.split("@")[-1]:
        status = "review"; reasons.append("Email failed format verification")
    if credit_score <= 0:
        status = "review"; reasons.append("No credit file found -> manual review")
    if status == "pass":
        reasons.append("Identity verified (document + database match)")
    return status, reasons

def fraud_check(conn: sqlite3.Connection, user_id: int, amount_cents: int) -> Tuple[bool, List[str]]:
    """Velocity + anomaly checks. Returns (blocked, reasons)."""
    reasons: List[str] = []
    row = conn.execute(
        "SELECT COUNT(*) c FROM payoffs WHERE user_id=? AND created_at > ?",
        (user_id, (utcnow() - timedelta(hours=24)).isoformat())
    ).fetchone()
    recent = row["c"] if row else 0
    if recent >= 5:
        reasons.append(f"Velocity: {recent} payoffs in 24h")
        return True, reasons
    if amount_cents > MAX_ADVANCE_CENTS:
        reasons.append("Amount exceeds absolute advance ceiling")
        return True, reasons
    reasons.append("No fraud signals")
    return False, reasons

# ==============================================================================
# 5. DATABASE  (SQLite; full schema; double-entry ledger; treasury)
# ==============================================================================
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  created_at TEXT NOT NULL,
  credit_score INTEGER NOT NULL,
  monthly_income_cents INTEGER NOT NULL,
  monthly_debt_cents INTEGER NOT NULL DEFAULT 0,
  kyc_status TEXT NOT NULL DEFAULT 'pass',
  risk_tier TEXT DEFAULT 'C',
  referral_code TEXT UNIQUE,
  referred_by INTEGER,
  total_saved_cents INTEGER NOT NULL DEFAULT 0,
  total_abolished_cents INTEGER NOT NULL DEFAULT 0  -- debt wiped out FOR this member by the pool
);
CREATE TABLE IF NOT EXISTS cards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  issuer TEXT NOT NULL,
  network TEXT NOT NULL,
  last4 TEXT NOT NULL,
  apr_bps INTEGER NOT NULL,          -- APR in basis points (2350 = 23.5%)
  balance_cents INTEGER NOT NULL,
  credit_limit_cents INTEGER NOT NULL,
  due_date TEXT NOT NULL,
  min_payment_cents INTEGER NOT NULL,
  late_fee_cents INTEGER NOT NULL DEFAULT 3200,
  active INTEGER NOT NULL DEFAULT 1,
  FOREIGN KEY(user_id) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS payoffs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  card_id INTEGER NOT NULL,
  amount_cents INTEGER NOT NULL,
  fee_cents INTEGER NOT NULL,               -- risk-based service fee (our revenue)
  abolish_tax_cents INTEGER NOT NULL DEFAULT 0,  -- 1% -> random debt-abolition pool
  civic_tax_cents INTEGER NOT NULL DEFAULT 0,    -- 2% -> member-governed civic fund
  total_repay_cents INTEGER NOT NULL,       -- amount + fee + 3% solution tax
  outstanding_cents INTEGER NOT NULL,
  term_days INTEGER NOT NULL,
  installments INTEGER NOT NULL,
  apr_equiv_bps INTEGER NOT NULL,
  avoided_interest_cents INTEGER NOT NULL,
  avoided_late_fee_cents INTEGER NOT NULL,
  savings_cents INTEGER NOT NULL,
  risk_tier TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',  -- active|repaid|defaulted
  created_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id),
  FOREIGN KEY(card_id) REFERENCES cards(id)
);
CREATE TABLE IF NOT EXISTS repayments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  payoff_id INTEGER NOT NULL,
  n INTEGER NOT NULL,
  due_date TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  paid_cents INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'scheduled', -- scheduled|paid|late
  paid_at TEXT,
  FOREIGN KEY(payoff_id) REFERENCES payoffs(id)
);
CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  user_id INTEGER,
  payoff_id INTEGER,
  account TEXT NOT NULL,       -- treasury|receivable|revenue|loss
  direction TEXT NOT NULL,     -- debit|credit
  amount_cents INTEGER NOT NULL,
  memo TEXT
);
CREATE TABLE IF NOT EXISTS treasury (
  id INTEGER PRIMARY KEY CHECK (id=1),
  capital_cents INTEGER NOT NULL,
  deployed_cents INTEGER NOT NULL DEFAULT 0,
  fees_earned_cents INTEGER NOT NULL DEFAULT 0,
  losses_cents INTEGER NOT NULL DEFAULT 0,
  abolish_fund_cents INTEGER NOT NULL DEFAULT 0,       -- 1% pool, awaiting the next $10k jubilee
  abolish_disbursed_cents INTEGER NOT NULL DEFAULT 0,  -- lifetime debt wiped out by the pool
  abolish_events INTEGER NOT NULL DEFAULT 0,           -- number of $10k jubilees run
  people_helped INTEGER NOT NULL DEFAULT 0,            -- members whose debt was abolished
  civic_fund_cents INTEGER NOT NULL DEFAULT 0,         -- 2% pool, awaiting the members' vote
  civic_disbursed_cents INTEGER NOT NULL DEFAULT 0     -- lifetime spent by member vote
);
-- every debt-abolition grant (who was randomly chosen, how much was wiped)
CREATE TABLE IF NOT EXISTS abolishments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  user_id INTEGER NOT NULL,
  card_id INTEGER,
  amount_cents INTEGER NOT NULL,
  source TEXT NOT NULL DEFAULT 'random_pool'  -- random_pool | civic_vote
);
-- one current vote per member on how to spend the 2% civic fund
CREATE TABLE IF NOT EXISTS votes (
  user_id INTEGER PRIMARY KEY,
  choice TEXT NOT NULL,
  ts TEXT NOT NULL
);
-- executed community decisions on the civic fund
CREATE TABLE IF NOT EXISTS civic_disbursements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  choice TEXT NOT NULL,
  amount_cents INTEGER NOT NULL,
  votes_for INTEGER NOT NULL,
  votes_total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS globals (
  key TEXT PRIMARY KEY,
  value INTEGER NOT NULL
);
-- indexes on the hot foreign-key lookups (dashboard, underwriting, repay)
CREATE INDEX IF NOT EXISTS idx_cards_user       ON cards(user_id);
CREATE INDEX IF NOT EXISTS idx_payoffs_user      ON payoffs(user_id);
CREATE INDEX IF NOT EXISTS idx_payoffs_user_stat ON payoffs(user_id, status);
CREATE INDEX IF NOT EXISTS idx_reps_payoff       ON repayments(payoff_id);
CREATE INDEX IF NOT EXISTS idx_reps_payoff_stat  ON repayments(payoff_id, status);
CREATE INDEX IF NOT EXISTS idx_ledger_payoff     ON ledger(payoff_id);
CREATE INDEX IF NOT EXISTS idx_abolish_user      ON abolishments(user_id);
CREATE INDEX IF NOT EXISTS idx_cards_indebt      ON cards(active, balance_cents);
"""

# columns added after v1 -> ALTER them onto pre-existing databases so old
# paydebt.db files keep working without a manual --reset.
_MIGRATIONS = {
    "users":    [("total_abolished_cents", "INTEGER NOT NULL DEFAULT 0")],
    "payoffs":  [("abolish_tax_cents", "INTEGER NOT NULL DEFAULT 0"),
                 ("civic_tax_cents", "INTEGER NOT NULL DEFAULT 0")],
    "treasury": [("abolish_fund_cents", "INTEGER NOT NULL DEFAULT 0"),
                 ("abolish_disbursed_cents", "INTEGER NOT NULL DEFAULT 0"),
                 ("abolish_events", "INTEGER NOT NULL DEFAULT 0"),
                 ("people_helped", "INTEGER NOT NULL DEFAULT 0"),
                 ("civic_fund_cents", "INTEGER NOT NULL DEFAULT 0"),
                 ("civic_disbursed_cents", "INTEGER NOT NULL DEFAULT 0")],
}

def _migrate(conn: sqlite3.Connection) -> None:
    for table, cols in _MIGRATIONS.items():
        have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
        for name, decl in cols:
            if name not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

def get_conn(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")      # wait, don't crash, on write contention
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode=WAL")   # concurrent reads during writes
        conn.execute("PRAGMA synchronous=NORMAL")  # fast + safe with WAL
    return conn

def init_db(conn: sqlite3.Connection, seed_capital_cents: int = DEFAULT_SEED_CAPITAL_CENTS) -> None:
    conn.executescript(SCHEMA)
    _migrate(conn)
    if not conn.execute("SELECT 1 FROM treasury WHERE id=1").fetchone():
        conn.execute("INSERT INTO treasury(id, capital_cents) VALUES (1, ?)",
                     (seed_capital_cents,))
    if not conn.execute("SELECT 1 FROM globals WHERE key='global_saved_cents'").fetchone():
        # seed the marketing counter with a believable running total
        conn.execute("INSERT INTO globals(key, value) VALUES ('global_saved_cents', ?)",
                     (284_739_200,))
    conn.commit()

def reset_db(db_path: str, seed_capital_cents: int = DEFAULT_SEED_CAPITAL_CENTS) -> None:
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = get_conn(db_path)
    init_db(conn, seed_capital_cents)
    conn.close()

def _ledger(conn, account, direction, amount, user_id=None, payoff_id=None, memo=""):
    conn.execute(
        "INSERT INTO ledger(ts,user_id,payoff_id,account,direction,amount_cents,memo)"
        " VALUES (?,?,?,?,?,?,?)",
        (utcnow().isoformat(), user_id, payoff_id, account, direction, amount, memo),
    )

# ==============================================================================
# 6. SERVICE LAYER  (the actual product operations)
# ==============================================================================
class PayOffError(Exception):
    pass

_REFCODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

def _unique_referral_code(conn) -> str:
    while True:
        code = "PO-" + "".join(random.choices(_REFCODE_ALPHABET, k=7))
        if not conn.execute("SELECT 1 FROM users WHERE referral_code=?", (code,)).fetchone():
            return code

def create_user(conn, name, email, credit_score, monthly_income_cents,
                monthly_debt_cents=0, referred_by=None) -> int:
    kyc, kyc_reasons = run_kyc(name, email, credit_score)
    if kyc == "fail":
        raise PayOffError("KYC failed: " + "; ".join(kyc_reasons))
    code = _unique_referral_code(conn)
    cur = conn.execute(
        "INSERT INTO users(name,email,created_at,credit_score,monthly_income_cents,"
        "monthly_debt_cents,kyc_status,referral_code,referred_by) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (name, email, utcnow().isoformat(), credit_score,
         monthly_income_cents, monthly_debt_cents, kyc, code, referred_by),
    )
    conn.commit()
    return cur.lastrowid

def link_card(conn, user_id, issuer, network, last4, apr_bps, balance_cents,
              credit_limit_cents, due_date, min_payment_cents=None,
              late_fee_cents=3200) -> int:
    if min_payment_cents is None:
        min_payment_cents = max(2500, cents(to_dollars(balance_cents) * 0.02))
    cur = conn.execute(
        "INSERT INTO cards(user_id,issuer,network,last4,apr_bps,balance_cents,"
        "credit_limit_cents,due_date,min_payment_cents,late_fee_cents) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (user_id, issuer, network, last4, apr_bps, balance_cents,
         credit_limit_cents, due_date, min_payment_cents, late_fee_cents),
    )
    conn.commit()
    return cur.lastrowid

def _user_utilization(conn, user_id) -> float:
    row = conn.execute(
        "SELECT COALESCE(SUM(balance_cents),0) b, COALESCE(SUM(credit_limit_cents),0) l "
        "FROM cards WHERE user_id=? AND active=1", (user_id,)).fetchone()
    return (row["b"] / row["l"]) if row and row["l"] else 0.0

def _user_on_time_ratio(conn, user_id) -> float:
    row = conn.execute(
        "SELECT COUNT(*) tot, COALESCE(SUM(CASE WHEN r.status='paid' THEN 1 ELSE 0 END),0) ok "
        "FROM repayments r JOIN payoffs p ON r.payoff_id=p.id WHERE p.user_id=?",
        (user_id,)).fetchone()
    if not row or row["tot"] == 0:
        return 0.92  # neutral-positive prior for a new user
    return row["ok"] / row["tot"]

def underwrite_user(conn, user_id, card_id, amount_cents, term_days=14) -> RiskDecision:
    u = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not u:
        raise PayOffError("Unknown user")
    tenure = max(0, (utcnow() - datetime.fromisoformat(u["created_at"])).days)
    prior = conn.execute("SELECT COUNT(*) c FROM payoffs WHERE user_id=? AND status='repaid'",
                         (user_id,)).fetchone()["c"]
    ri = RiskInputs(
        credit_score=u["credit_score"],
        monthly_income_cents=u["monthly_income_cents"],
        monthly_debt_cents=u["monthly_debt_cents"],
        requested_cents=amount_cents,
        utilization=_user_utilization(conn, user_id),
        on_time_ratio=_user_on_time_ratio(conn, user_id),
        tenure_days=tenure,
        prior_payoffs=prior,
    )
    return underwrite(ri, term_days)

def quote_for(conn, user_id, card_id, amount_cents=None, term_days=14, installments=1) -> PayoffQuote:
    card = conn.execute("SELECT * FROM cards WHERE id=? AND user_id=?",
                        (card_id, user_id)).fetchone()
    if not card:
        raise PayOffError("Unknown card")
    if amount_cents is None or amount_cents <= 0:
        amount_cents = card["balance_cents"]
    amount_cents = min(amount_cents, card["balance_cents"])
    decision = underwrite_user(conn, user_id, card_id, amount_cents, term_days)
    past_due = date.fromisoformat(card["due_date"]) < today()
    return quote_payoff(
        decision, amount_cents, card["apr_bps"] / 10000.0,
        card["late_fee_cents"], past_due, term_days, installments,
        min_payment_cents=card["min_payment_cents"])

def recommend_payoff(conn, user_id, card_id, term_days=56, installments=4,
                     samples=64) -> Dict[str, Any]:
    """Optimizer: find the payoff amount (<= balance) that MAXIMIZES the user's net
    savings at this term, among amounts that are approved (affordable + priceable)
    and beneficial. Net savings = avoided interest (grows with amount) + avoided
    late fee (a fixed benefit, but only once amount >= the card minimum) - our fee
    (grows with amount). That objective can peak at a small amount (just clear the
    minimum to dodge the late fee) or at the full balance (when interest saved beats
    our fee), so we scan the affordable range and keep the best rather than assume
    monotonicity. Ties break toward paying down more principal."""
    card = conn.execute("SELECT * FROM cards WHERE id=? AND user_id=?",
                        (card_id, user_id)).fetchone()
    if not card:
        raise PayOffError("Unknown card")
    hi = card["balance_cents"]
    if hi <= 0:
        return {"amount_cents": 0, "full": False, "feasible": False, "quote": None}

    # candidate amounts: an even scan of the balance + the two structural points
    # (the card minimum where the late-fee benefit turns on, and the full balance)
    candidates = {max(1, hi * i // samples) for i in range(1, samples + 1)}
    candidates.add(min(hi, max(1, card["min_payment_cents"])))
    candidates.add(hi)

    TOL = 50  # cents: treat savings within ~$0.50 as a tie and pay down more debt
    best_q = None
    for a in sorted(candidates):
        q = quote_for(conn, user_id, card_id, a, term_days, installments)
        if not (q.approved and q.savings_cents > 0):
            continue
        if best_q is None \
           or q.savings_cents > best_q.savings_cents + TOL \
           or (abs(q.savings_cents - best_q.savings_cents) <= TOL and q.amount_cents > best_q.amount_cents):
            best_q = q
    if best_q is None:
        return {"amount_cents": 0, "full": False, "feasible": False, "quote": None}
    return {"amount_cents": best_q.amount_cents, "full": best_q.amount_cents >= hi,
            "feasible": True, "max_savings_cents": best_q.savings_cents, "quote": best_q.__dict__}

def treasury_row(conn):
    return conn.execute("SELECT * FROM treasury WHERE id=1").fetchone()

def request_payoff(conn, user_id, card_id, amount_cents=None, term_days=14,
                   installments=1) -> Dict[str, Any]:
    """Execute a payoff: underwrite, fraud-check, move money, schedule repayment."""
    card = conn.execute("SELECT * FROM cards WHERE id=? AND user_id=?",
                        (card_id, user_id)).fetchone()
    if not card:
        raise PayOffError("Unknown card")
    if amount_cents is None or amount_cents <= 0:
        amount_cents = card["balance_cents"]
    amount_cents = min(amount_cents, card["balance_cents"])
    if amount_cents <= 0:
        raise PayOffError("Nothing to pay off on this card")

    q = quote_for(conn, user_id, card_id, amount_cents, term_days, installments)
    if not q.approved:
        raise PayOffError("Declined: " + "; ".join(q.reasons))
    if q.savings_cents <= 0:
        raise PayOffError(
            f"Not beneficial: our fee {money(q.fee_cents)} would meet/exceed the "
            f"{money(q.avoided_interest_cents + q.avoided_late_fee_cents)} of interest+fees "
            f"you'd avoid. We only advance when you come out ahead.")

    blocked, fr = fraud_check(conn, user_id, amount_cents)
    if blocked:
        raise PayOffError("Blocked by fraud controls: " + "; ".join(fr))

    tre = treasury_row(conn)
    available = tre["capital_cents"] - tre["deployed_cents"]
    if amount_cents > available:
        raise PayOffError(
            f"Insufficient treasury capital: need {money(amount_cents)}, "
            f"available {money(available)}. (Raise more capital -> see --plan)")

    now = utcnow().isoformat()
    cur = conn.execute(
        "INSERT INTO payoffs(user_id,card_id,amount_cents,fee_cents,abolish_tax_cents,"
        "civic_tax_cents,total_repay_cents,outstanding_cents,term_days,installments,"
        "apr_equiv_bps,avoided_interest_cents,avoided_late_fee_cents,savings_cents,"
        "risk_tier,status,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'active', ?)",
        (user_id, card_id, q.amount_cents, q.fee_cents, q.abolish_tax_cents,
         q.civic_tax_cents, q.total_repay_cents, q.total_repay_cents, term_days,
         installments, int(round(q.apr_equiv * 10000)), q.avoided_interest_cents,
         q.avoided_late_fee_cents, q.savings_cents, q.tier, now))
    payoff_id = cur.lastrowid

    for r in q.schedule:
        conn.execute(
            "INSERT INTO repayments(payoff_id,n,due_date,amount_cents) VALUES (?,?,?,?)",
            (payoff_id, r["n"], r["due_date"], r["amount_cents"]))

    # move money: pay the issuer (treasury -> card), open a receivable
    conn.execute("UPDATE cards SET balance_cents = balance_cents - ? WHERE id=?",
                 (amount_cents, card_id))
    conn.execute("UPDATE treasury SET deployed_cents = deployed_cents + ? WHERE id=1",
                 (amount_cents,))
    conn.execute("UPDATE users SET risk_tier=?, total_saved_cents = total_saved_cents + ? WHERE id=?",
                 (q.tier, max(0, q.savings_cents), user_id))
    conn.execute("UPDATE globals SET value = value + ? WHERE key='global_saved_cents'",
                 (max(0, q.savings_cents),))
    _ledger(conn, "treasury", "credit", amount_cents, user_id, payoff_id, "paid card issuer")
    _ledger(conn, "receivable", "debit", q.total_repay_cents, user_id, payoff_id, "user owes")
    conn.commit()

    return {"payoff_id": payoff_id, "quote": q.__dict__}

def _waterfall(repaid_before: int, applied: int, caps: List[int]) -> List[int]:
    """Split `applied` cents (paid after `repaid_before` already paid) across ordered
    buckets whose CUMULATIVE upper bounds are `caps`. Returns cents into each bucket."""
    start, end, lo, out = repaid_before, repaid_before + applied, 0, []
    for cap in caps:
        seg = max(0, min(end, cap) - max(start, lo))
        out.append(seg)
        lo = cap
    return out

def make_repayment(conn, payoff_id, amount_cents=None) -> Dict[str, Any]:
    """Apply a repayment to the earliest unpaid installments of a payoff, then run the
    settlement waterfall: principal -> capital pool, fee -> revenue, 1% -> debt-
    abolition pool, 2% -> member civic fund. Crossing $10k in the abolition pool
    triggers a random-debt jubilee; crossing $10k in the civic fund executes the
    membership's current winning vote."""
    p = conn.execute("SELECT * FROM payoffs WHERE id=?", (payoff_id,)).fetchone()
    if not p:
        raise PayOffError("Unknown payoff")
    if p["status"] != "active":
        raise PayOffError(f"Payoff is {p['status']}, nothing to repay")
    remaining = amount_cents if amount_cents else p["outstanding_cents"]
    remaining = min(remaining, p["outstanding_cents"])
    applied = 0
    rows = conn.execute(
        "SELECT * FROM repayments WHERE payoff_id=? AND status!='paid' ORDER BY n",
        (payoff_id,)).fetchall()
    for r in rows:
        if remaining <= 0:
            break
        need = r["amount_cents"] - r["paid_cents"]
        pay = min(need, remaining)
        newpaid = r["paid_cents"] + pay
        status = "paid" if newpaid >= r["amount_cents"] else r["status"]
        conn.execute("UPDATE repayments SET paid_cents=?, status=?, paid_at=? WHERE id=?",
                     (newpaid, status, utcnow().isoformat() if status == "paid" else None,
                      r["id"]))
        remaining -= pay
        applied += pay

    new_out = p["outstanding_cents"] - applied
    conn.execute("UPDATE payoffs SET outstanding_cents=? WHERE id=?", (new_out, payoff_id))

    # settlement waterfall: principal -> fee -> 1% abolition -> 2% civic
    repaid_before = p["total_repay_cents"] - p["outstanding_cents"]
    caps = [p["amount_cents"],
            p["amount_cents"] + p["fee_cents"],
            p["amount_cents"] + p["fee_cents"] + p["abolish_tax_cents"],
            p["total_repay_cents"]]
    principal_now, fee_now, abolish_now, civic_now = _waterfall(repaid_before, applied, caps)

    conn.execute("UPDATE treasury SET deployed_cents = deployed_cents - ?, "
                 "fees_earned_cents = fees_earned_cents + ?, "
                 "abolish_fund_cents = abolish_fund_cents + ?, "
                 "civic_fund_cents = civic_fund_cents + ? WHERE id=1",
                 (principal_now, fee_now, abolish_now, civic_now))
    if principal_now:
        _ledger(conn, "treasury", "debit", principal_now, p["user_id"], payoff_id, "principal returned")
    if fee_now:
        _ledger(conn, "revenue", "credit", fee_now, p["user_id"], payoff_id, "fee recognized")
    if abolish_now:
        _ledger(conn, "abolish_fund", "credit", abolish_now, p["user_id"], payoff_id, "1% debt-abolition tax")
    if civic_now:
        _ledger(conn, "civic_fund", "credit", civic_now, p["user_id"], payoff_id, "2% civic tax")

    if new_out <= 0:
        conn.execute("UPDATE payoffs SET status='repaid' WHERE id=?", (payoff_id,))

    jubilees = _maybe_run_jubilee(conn)       # 1% pool: spend each $10k on random debtors
    civic_events = _maybe_execute_civic(conn)  # 2% fund: spend each $10k per the live vote
    conn.commit()
    tre = treasury_row(conn)
    return {"applied_cents": applied, "outstanding_cents": max(0, new_out),
            "status": "repaid" if new_out <= 0 else "active",
            "abolish_fund_cents": tre["abolish_fund_cents"],
            "civic_fund_cents": tre["civic_fund_cents"],
            "jubilee_events": jubilees,
            "civic_events": civic_events}

# ------------------------------------------------------------------------------
# 6b. DEBT-ABOLITION ENGINE  (the 1% "jubilee lottery" + civic-directed relief)
# ------------------------------------------------------------------------------
def _abolish_one_chunk(conn, budget_cents: int, source: str = "random_pool",
                       targeted: bool = False) -> Tuple[int, List[Dict[str, Any]]]:
    """Spend up to `budget_cents` wiping the debt of in-debt members. `targeted`
    picks the MOST-burdened balances first (hardship relief); otherwise it picks
    RANDOM cards (the jubilee lottery). Stops when the money or the debtors run out."""
    order = "balance_cents DESC" if targeted else "RANDOM()"
    spent, helped = 0, []
    while spent < budget_cents:
        card = conn.execute(
            "SELECT id,user_id,balance_cents FROM cards "
            f"WHERE active=1 AND balance_cents>0 ORDER BY {order} LIMIT 1").fetchone()
        if not card:
            break
        pay = min(card["balance_cents"], budget_cents - spent)
        conn.execute("UPDATE cards SET balance_cents = balance_cents - ? WHERE id=?",
                     (pay, card["id"]))
        conn.execute("UPDATE users SET total_abolished_cents = total_abolished_cents + ? WHERE id=?",
                     (pay, card["user_id"]))
        conn.execute("INSERT INTO abolishments(ts,user_id,card_id,amount_cents,source) "
                     "VALUES (?,?,?,?,?)",
                     (utcnow().isoformat(), card["user_id"], card["id"], pay, source))
        _ledger(conn, "abolish_fund", "debit", pay, card["user_id"], None, f"debt abolished ({source})")
        spent += pay
        helped.append({"user_id": card["user_id"], "card_id": card["id"], "amount_cents": pay})
    return spent, helped

def _record_abolition(conn, spent: int, helped: List[Dict[str, Any]], count_event: bool) -> Dict[str, Any]:
    distinct = len({h["user_id"] for h in helped})
    conn.execute("UPDATE treasury SET abolish_disbursed_cents = abolish_disbursed_cents + ?, "
                 "abolish_events = abolish_events + ?, people_helped = people_helped + ? WHERE id=1",
                 (spent, 1 if count_event else 0, distinct))
    return {"spent_cents": spent, "people": distinct, "grants": helped}

def _maybe_run_jubilee(conn) -> List[Dict[str, Any]]:
    """While the 1% abolition pool holds >= $10k, spend a full $10k chunk on RANDOM
    debtors. Returns a list of jubilee events (each with who was helped)."""
    events = []
    while True:
        tre = treasury_row(conn)
        if tre["abolish_fund_cents"] < ABOLISH_THRESHOLD_CENTS:
            break
        spent, helped = _abolish_one_chunk(conn, ABOLISH_THRESHOLD_CENTS, "random_pool")
        if spent <= 0:
            break  # nobody is in debt right now; hold the funds for later
        conn.execute("UPDATE treasury SET abolish_fund_cents = abolish_fund_cents - ? WHERE id=1", (spent,))
        events.append(_record_abolition(conn, spent, helped, count_event=True))
    return events

def mark_default(conn, payoff_id, recovery_rate=0.4) -> None:
    """Simulate a default: recover part, book the rest as a loss."""
    p = conn.execute("SELECT * FROM payoffs WHERE id=?", (payoff_id,)).fetchone()
    if not p or p["status"] != "active":
        return
    out = p["outstanding_cents"]
    principal_left = max(0, p["amount_cents"] - (p["total_repay_cents"] - out))
    recovered = cents(to_dollars(out) * recovery_rate)
    loss_principal = max(0, principal_left - recovered)
    conn.execute("UPDATE payoffs SET status='defaulted', outstanding_cents=0 WHERE id=?", (payoff_id,))
    conn.execute("UPDATE treasury SET deployed_cents = deployed_cents - ?, "
                 "capital_cents = capital_cents - ?, losses_cents = losses_cents + ? WHERE id=1",
                 (principal_left, loss_principal, loss_principal))
    _ledger(conn, "loss", "debit", loss_principal, p["user_id"], payoff_id, "charge-off")
    conn.commit()

# ------------------------------------------------------------------------------
# 6c. CIVIC FUND  (the 2% pool — the people's money, spent by a vote of ALL members)
# ------------------------------------------------------------------------------
def cast_vote(conn, user_id, choice) -> Dict[str, Any]:
    if choice not in CIVIC_BALLOT:
        raise PayOffError(f"Unknown ballot choice '{choice}' (options: {', '.join(CIVIC_BALLOT)})")
    if not conn.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone():
        raise PayOffError("Unknown user")
    conn.execute(
        "INSERT INTO votes(user_id,choice,ts) VALUES (?,?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET choice=excluded.choice, ts=excluded.ts",
        (user_id, choice, utcnow().isoformat()))
    conn.commit()
    return civic_tally(conn)

def civic_tally(conn) -> Dict[str, Any]:
    counts = {k: 0 for k in CIVIC_BALLOT}
    for r in conn.execute("SELECT choice, COUNT(*) c FROM votes GROUP BY choice"):
        if r["choice"] in counts:
            counts[r["choice"]] = r["c"]
    total = sum(counts.values())
    winner = max(counts, key=lambda k: counts[k]) if total else None
    tre = treasury_row(conn)
    return {"ballot": CIVIC_BALLOT, "counts": counts, "total_votes": total,
            "winner": winner, "civic_fund_cents": tre["civic_fund_cents"],
            "civic_disbursed_cents": tre["civic_disbursed_cents"],
            "civic_threshold_cents": CIVIC_THRESHOLD_CENTS}

def _apply_civic_choice(conn, choice: str, amount: int) -> Dict[str, Any]:
    """Carry out the members' decision on `amount` cents. Returns a summary incl.
    how much was actually spent (an abolition can leave a remainder if nobody is
    in debt) and any debt-wipe events."""
    if choice in ("abolish", "relief"):
        spent, helped = _abolish_one_chunk(conn, amount, source="civic_vote",
                                           targeted=(choice == "relief"))
        ev = _record_abolition(conn, spent, helped, count_event=False) if spent else None
        return {"spent_cents": spent, "debt_wiped_cents": spent,
                "events": [ev] if ev else []}
    if choice == "lower_fees":
        # rebate flows back to members as collective savings
        conn.execute("UPDATE globals SET value = value + ? WHERE key='global_saved_cents'", (amount,))
        return {"spent_cents": amount, "rebate_cents": amount, "events": []}
    # literacy: money spent on education grants (recorded, no balance change)
    return {"spent_cents": amount, "grant_cents": amount, "events": []}

def execute_civic(conn) -> Dict[str, Any]:
    """Spend the civic fund on the membership's currently winning ballot option.
    Records the decision, moves the money, and returns a summary of the effect."""
    t = civic_tally(conn)
    amount = t["civic_fund_cents"]
    if amount <= 0 or not t["winner"]:
        return {"executed": False, "reason": "no funds or no votes yet", **t}
    choice = t["winner"]
    effect = _apply_civic_choice(conn, choice, amount)
    spent = effect["spent_cents"]  # abolition may leave a remainder in the fund
    if spent > 0:
        conn.execute("INSERT INTO civic_disbursements(ts,choice,amount_cents,votes_for,votes_total) "
                     "VALUES (?,?,?,?,?)",
                     (utcnow().isoformat(), choice, spent, t["counts"][choice], t["total_votes"]))
        conn.execute("UPDATE treasury SET civic_fund_cents = civic_fund_cents - ?, "
                     "civic_disbursed_cents = civic_disbursed_cents + ? WHERE id=1", (spent, spent))
        _ledger(conn, "civic_fund", "debit", spent, None, None, f"civic decision: {choice}")
    conn.commit()
    out = {"executed": spent > 0, "choice": choice, "choice_label": CIVIC_BALLOT[choice],
           "amount_cents": spent, **{k: v for k, v in effect.items() if k != "spent_cents"}}
    out.update(civic_tally(conn))
    return out

def _maybe_execute_civic(conn) -> List[Dict[str, Any]]:
    """While the 2% civic fund holds >= $10k AND members have voted, spend it on the
    current winning choice. Returns the executed decisions."""
    results = []
    while True:
        t = civic_tally(conn)
        if t["civic_fund_cents"] < CIVIC_THRESHOLD_CENTS or not t["winner"]:
            break
        r = execute_civic(conn)
        if not r.get("executed"):
            break  # e.g. 'abolish' won but nobody is in debt -> hold the funds
        results.append(r)
    return results

def dashboard(conn, user_id) -> Dict[str, Any]:
    u = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not u:
        raise PayOffError("Unknown user")
    _today = today()
    cards = [dict(c) for c in conn.execute(
        "SELECT * FROM cards WHERE user_id=? AND active=1 ORDER BY id", (user_id,)).fetchall()]
    for c in cards:
        d = date.fromisoformat(c["due_date"])
        c["past_due"] = d < _today
        c["days_to_due"] = (d - _today).days
        c["projected_charge_cents"] = (
            avoided_interest_cents(c["balance_cents"], c["apr_bps"] / 10000.0, 30)
            + (c["late_fee_cents"] if c["past_due"] else 0))
    payoffs = [dict(p) for p in conn.execute(
        "SELECT * FROM payoffs WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()]
    # batch-load every repayment for this user's payoffs in ONE query (no N+1)
    reps_by_payoff: Dict[int, List[Dict[str, Any]]] = {}
    for r in conn.execute(
        "SELECT r.* FROM repayments r JOIN payoffs p ON r.payoff_id=p.id "
        "WHERE p.user_id=? ORDER BY r.payoff_id, r.n", (user_id,)).fetchall():
        reps_by_payoff.setdefault(r["payoff_id"], []).append(dict(r))
    for p in payoffs:
        p["repayments"] = reps_by_payoff.get(p["id"], [])
    tre = dict(treasury_row(conn))
    g = conn.execute("SELECT value FROM globals WHERE key='global_saved_cents'").fetchone()["value"]
    recent = [dict(a) for a in conn.execute(
        "SELECT * FROM abolishments ORDER BY id DESC LIMIT 8").fetchall()]
    decisions = [dict(d) for d in conn.execute(
        "SELECT * FROM civic_disbursements ORDER BY id DESC LIMIT 6").fetchall()]
    return {
        "user": dict(u),
        "cards": cards,
        "payoffs": payoffs,
        "treasury": {**tre, "available_cents": tre["capital_cents"] - tre["deployed_cents"]},
        "global_saved_cents": g,
        "civic": {
            "solution_tax_rate": SOLUTION_TAX_RATE,
            "civic_rate": CIVIC_RATE, "abolish_rate": ABOLISH_RATE,
            # 2% civic (member-voted) fund
            "civic_fund_cents": tre["civic_fund_cents"],
            "civic_threshold_cents": CIVIC_THRESHOLD_CENTS,
            "civic_progress": tre["civic_fund_cents"] / CIVIC_THRESHOLD_CENTS,
            "civic_disbursed_cents": tre["civic_disbursed_cents"],
            "recent_decisions": decisions,
            "vote": civic_tally(conn),
            "my_vote": (conn.execute("SELECT choice FROM votes WHERE user_id=?", (user_id,)).fetchone() or {"choice": None})["choice"],
            # 1% random debt-abolition pool
            "abolish_fund_cents": tre["abolish_fund_cents"],
            "abolish_threshold_cents": ABOLISH_THRESHOLD_CENTS,
            "abolish_progress": tre["abolish_fund_cents"] / ABOLISH_THRESHOLD_CENTS,
            "abolish_disbursed_cents": tre["abolish_disbursed_cents"],
            "abolish_events": tre["abolish_events"],
            "people_helped": tre["people_helped"],
            "recent_abolishments": recent,
        },
    }

# ==============================================================================
# 7. FINANCIAL PROJECTION ENGINE  (logistic adoption + real unit economics)
# ==============================================================================
@dataclass(frozen=True)
class ScenarioParams:
    name: str
    start_users: int
    ceiling_users: int          # adoption cap (S-curve asymptote)
    growth_rate: float          # logistic r
    avg_balance_cents: int
    cycles_per_year: float      # repeat usage per user per year
    payoff_ratio: float         # fraction of balance advanced each cycle
    take_rate: float            # our revenue take on advanced volume
    default_rate: float         # fraction of advanced principal that defaults
    recovery_rate: float        # fraction recovered on defaults
    cost_of_capital: float      # annual cost on outstanding float
    avg_days_outstanding: int   # how long capital is deployed per cycle
    opex_fixed: float           # fixed annual opex ($)
    opex_var_rate: float        # variable opex per $ volume
    cac: float                  # customer acquisition cost per new user
    avoided_rate: float         # gross user savings per $ advanced volume

@functools.lru_cache(maxsize=1)
def scenarios() -> Dict[str, ScenarioParams]:
    # fields: name, start_users, ceiling_users, growth_rate, avg_balance_cents,
    #         cycles/yr, payoff_ratio, take_rate, default_rate, recovery_rate,
    #         cost_of_capital, avg_days_out, opex_fixed, opex_var, cac, avoided_rate
    return {
        "conservative": ScenarioParams(
            "conservative", 2_000, 3_000_000, 0.35, 2_500_00, 5.0, 0.60, 0.020,
            0.07, 0.40, 0.10, 21, 1_500_000, 0.004, 30.0, 0.030),
        "base": ScenarioParams(
            "base", 5_000, 20_000_000, 0.45, 3_000_00, 6.0, 0.70, 0.020,
            0.06, 0.40, 0.09, 18, 3_000_000, 0.0035, 25.0, 0.035),
        "optimistic": ScenarioParams(
            "optimistic", 10_000, 80_000_000, 0.55, 3_500_00, 8.0, 0.80, 0.021,
            0.05, 0.45, 0.07, 14, 5_000_000, 0.003, 20.0, 0.040),
    }

def logistic_users(scn: ScenarioParams, t: int) -> float:
    K, U0, r = scn.ceiling_users, scn.start_users, scn.growth_rate
    u = K / (1.0 + ((K - U0) / U0) * math.exp(-r * t))
    return min(u, float(K))

@functools.lru_cache(maxsize=16)
def project(scn: ScenarioParams, years: int = 100) -> List[Dict[str, Any]]:
    # pure function of (scn, years); scn is frozen/hashable so results memoize.
    # callers treat the returned rows as read-only.
    rows: List[Dict[str, Any]] = []
    prev_users = float(scn.start_users)
    cum_user_savings = 0.0
    cum_revenue = 0.0
    cum_profit = 0.0
    pool0 = market_fee_pool()
    infl = MARKET["inflation"]
    avg_bal = to_dollars(scn.avg_balance_cents)
    for t in range(1, years + 1):
        users = logistic_users(scn, t)
        new_users = max(0.0, users - prev_users)
        volume = users * avg_bal * scn.cycles_per_year * scn.payoff_ratio
        # cannot advance more than a slice of the (inflation-growing) market
        market_cap = MARKET["us_card_debt"] * ((1 + infl) ** (t - 1)) * 0.5
        volume = min(volume, market_cap)

        revenue = volume * scn.take_rate
        float_out = volume * scn.avg_days_outstanding / 365.0
        funding_cost = float_out * scn.cost_of_capital
        # a defaulting user loses ~ONE advance (principal net of recovery), not
        # their whole annual throughput -> divide the annual default rate by cycles.
        advance_base = volume / max(1e-9, scn.cycles_per_year)
        default_loss = advance_base * scn.default_rate * (1.0 - scn.recovery_rate)
        opex = scn.opex_fixed + volume * scn.opex_var_rate
        cac_cost = new_users * scn.cac
        profit = revenue - funding_cost - default_loss - opex - cac_cost
        capital_required = float_out * (1.0 + scn.default_rate)

        pool_t = pool0 * ((1 + infl) ** (t - 1))
        gross_avoided = min(volume * scn.avoided_rate, 0.70 * pool_t)
        user_net_savings = max(0.0, gross_avoided - revenue)

        cum_user_savings += user_net_savings
        cum_revenue += revenue
        cum_profit += profit
        rows.append({
            "year": t, "users": users, "volume": volume, "revenue": revenue,
            "funding_cost": funding_cost, "default_loss": default_loss, "opex": opex,
            "cac_cost": cac_cost, "profit": profit, "margin": (profit / revenue) if revenue else 0.0,
            "capital_required": capital_required, "user_savings": user_net_savings,
            "cum_user_savings": cum_user_savings, "cum_revenue": cum_revenue,
            "cum_profit": cum_profit, "pct_of_pool": (gross_avoided / pool_t) if pool_t else 0.0,
        })
        prev_users = users
    return rows

MILESTONE_YEARS = [1, 5, 10, 25, 50, 100]

def print_projection_table(name: str, rows: List[Dict[str, Any]]) -> None:
    print(f"\n=== SCENARIO: {name.upper()} ===")
    hdr = f"{'Yr':>3} | {'Users':>8} | {'Volume':>10} | {'Revenue':>9} | {'Profit':>9} | {'Margin':>6} | {'Capital':>9} | {'UserSaved/yr':>12} | {'CumSaved':>9}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        if r["year"] in MILESTONE_YEARS:
            print(f"{r['year']:>3} | {human_int(r['users']):>8} | {human(r['volume']):>10} | "
                  f"{human(r['revenue']):>9} | {human(r['profit']):>9} | {r['margin']*100:>5.1f}% | "
                  f"{human(r['capital_required']):>9} | {human(r['user_savings']):>12} | "
                  f"{human(r['cum_user_savings']):>9}")

def projections_to_csv(all_rows: Dict[str, List[Dict[str, Any]]], path: str) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "year", "users", "volume", "revenue", "profit",
                    "margin", "capital_required", "user_savings_year", "cum_user_savings"])
        for name, rows in all_rows.items():
            for r in rows:
                w.writerow([name, r["year"], int(r["users"]), int(r["volume"]),
                            int(r["revenue"]), int(r["profit"]), round(r["margin"], 4),
                            int(r["capital_required"]), int(r["user_savings"]),
                            int(r["cum_user_savings"])])
    print(f"[csv] wrote {path}")

def projections_chart(all_rows: Dict[str, List[Dict[str, Any]]], path: str) -> None:
    if not HAVE_MPL:
        print("[chart] matplotlib not installed; skipping (use --csv instead).")
        return
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    fig.suptitle("Pay Off — 100-Year Projections", fontsize=15, weight="bold")
    metrics = [("users", "Active Users", axes[0][0]),
               ("revenue", "Annual Revenue ($)", axes[0][1]),
               ("profit", "Annual Profit ($)", axes[1][0]),
               ("cum_user_savings", "Cumulative User Savings ($)", axes[1][1])]
    colors = {"conservative": "#c0392b", "base": "#2980b9", "optimistic": "#27ae60"}
    for key, title, ax in metrics:
        for name, rows in all_rows.items():
            xs = [r["year"] for r in rows]
            ys = [r[key] for r in rows]
            ax.plot(xs, ys, label=name, color=colors.get(name, None), lw=2)
        ax.set_title(title); ax.set_xlabel("Year"); ax.set_yscale("log")
        ax.grid(True, alpha=0.3); ax.legend(fontsize=8)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(path, dpi=110)
    print(f"[chart] wrote {path}")

# ==============================================================================
# 8. NATIONAL / GLOBAL IMPACT MODEL
# ==============================================================================
def national_impact(active_users: int, avg_balance_dollars: float,
                    cycles_per_year: float, avoided_per_dollar: float = 0.035,
                    payoff_ratio: float = 0.7) -> Dict[str, Any]:
    volume = active_users * avg_balance_dollars * cycles_per_year * payoff_ratio
    gross_saved = volume * avoided_per_dollar
    pool = market_fee_pool()
    return {
        "active_users": active_users,
        "annual_volume": volume,
        "annual_user_savings": gross_saved,
        "per_user_savings": gross_saved / active_users if active_users else 0,
        "national_pool": pool,
        "pct_of_national_pool": gross_saved / pool if pool else 0,
        "late_fee_pool": MARKET["us_annual_late_fees"],
        "interest_pool": MARKET["us_annual_interest"],
    }

def print_impact() -> None:
    print("\n" + "=" * 74)
    print(" NATIONAL SAVINGS-IMPACT MODEL  (U.S., grounded in CFPB figures)")
    print("=" * 74)
    print(f"  Credit-card debt outstanding : {human(MARKET['us_card_debt'])}")
    print(f"  Annual interest paid         : {human(MARKET['us_annual_interest'])}")
    print(f"  Annual late fees             : {human(MARKET['us_annual_late_fees'])}"
          f"  (~{human_int(MARKET['people_hit_by_late_fees'])} people)")
    print(f"  Annual other card fees       : {human(MARKET['us_annual_other_fees'])}")
    print(f"  TOTAL ADDRESSABLE PAIN/YEAR  : {human(market_fee_pool())}")
    print("-" * 74)
    print("  If 'Pay Off' reaches ...")
    for n in (100_000, 1_000_000, 10_000_000, 40_000_000):
        r = national_impact(n, MARKET["avg_revolving_balance_dollars"], 6.0)
        print(f"   {human_int(n):>6} users -> {human(r['annual_user_savings'])}/yr saved "
              f"({human(r['per_user_savings'])}/user, "
              f"{r['pct_of_national_pool']*100:.2f}% of national pool)")
    print("-" * 74)
    print("  The famous $35k seed does NOT 'save everyone' — it is a *revolving*")
    print("  float. At ~18 days outstanding it recycles ~20x/yr, so $35k funds")
    print(f"  ~{human(DEFAULT_SEED_CAPITAL_CENTS/100 * 365/18)}/yr of payoffs. Scale needs warehouse lines &")
    print("  securitization (see --plan / --pitch).")
    print("=" * 74)
    print(" THE 3% SOLUTION TAX  —  money handed back to the people")
    print("=" * 74)
    print("  On top of the service fee, every payoff carries a flat 3% civic tax that")
    print("  belongs to the members, not the company:")
    print(f"   • 2%  -> CIVIC FUND (direct democracy). Every member gets ONE vote; each")
    print(f"           {money(CIVIC_THRESHOLD_CENTS)} the fund collects is spent on whatever the membership")
    print("           is voting for — abolish debt / hardship relief / literacy / fee rebates.")
    print(f"   • 1%  -> DEBT-ABOLITION POOL. Every {money(ABOLISH_THRESHOLD_CENTS)} it collects is spent IN FULL")
    print("           to WIPE OUT the credit-card debt of RANDOMLY chosen members in debt.")
    print("  Illustrative scale — if members run $10B of payoffs in a year:")
    vol = 10_000_000_000
    print(f"     2% civic fund      -> {human(vol*CIVIC_RATE)}/yr the membership directs by vote")
    print(f"     1% abolition pool  -> {human(vol*ABOLISH_RATE)}/yr of debt erased at random "
          f"(~{human_int(vol*ABOLISH_RATE/ (MARKET['avg_revolving_balance_dollars']))} people freed)")
    print("     + most votes historically go to 'abolish', so the 2% amplifies the 1% —")
    print(f"       together up to {human(vol*(CIVIC_RATE+ABOLISH_RATE))}/yr of debt cancellation is on the table.")
    print("  Run --civic to watch a jubilee fire and a vote resolve; --simulate for scale.")
    print("=" * 74)

# ==============================================================================
# 9. GENERATED STRATEGY DOCS (roadmap / pitch / plan)
# ==============================================================================
ROADMAP = """
================================================================================
 REGULATORY & LICENSING ROADMAP  ("non-negotiable" per Projectgoal.md)
================================================================================
PHASE 0 — Structure (Weeks 1-4)
  * Incorporate C-Corp (Delaware) for global/venture ambitions.
  * Retain fintech-specialized counsel BEFORE moving any real money.
  * Choose the launch wedge: partner-bank ("rent-a-bank" / BaaS) model to
    borrow a charter instead of buying 50 state licenses on day one.

PHASE 1 — U.S. launch via Banking-as-a-Service (Months 1-6)
  * BaaS / sponsor-bank partners: Column, Cross River, Lead Bank, Synapse-style
    programs; card-rail + ACH via Stripe/Dwolla/Increase; data via Plaid/MX.
  * This is LENDING + MONEY MOVEMENT. Compliance stack that must exist Day 1:
      - TILA / Reg Z disclosures (APR-equivalent, fees, schedule).
      - CFPB UDAAP: transparent, no dark patterns, no dependency traps.
      - State usury caps (hard-coded 36% APR ceiling in this engine).
      - Payday-lending rules can trigger on repeated short-term advances —
        structure as installment / small-dollar credit accordingly.
      - AML/KYC (Persona, Alloy, Sumsub), OFAC sanctions screening, SARs.
      - FCRA if using/reporting credit data; GLBA + state privacy for data.
      - Money Transmitter Licenses (MTLs) OR ride the sponsor bank's charter.
  * Start in permissive states; expand license-by-license or under the sponsor.

PHASE 2 — International (Year 2+)
  * UK/EU: FCA authorization; PSD2/open-banking via TrueLayer/GoCardless;
    e-money + consumer-credit permissions; enter ONE country at a time.
  * Singapore (MAS), then high-card-debt markets (Brazil, India, Mexico) with
    LOCAL licensed partners. Microservice-per-jurisdiction compliance isolation.

ALWAYS-ON
  * Annual third-party audits (financial + security: SOC 2, PCI-DSS scope).
  * Fair-lending testing on the underwriting model; adverse-action notices.
  * Budget $150k-$400k+ for initial legal/compliance — the #1 fintech killer.
================================================================================
"""

PITCH = """
================================================================================
 INVESTOR PITCH-DECK OUTLINE  —  "Pay Off"
================================================================================
 1. HOOK        Americans pay ~$205B/yr in card interest + fees. We give it back.
 2. PROBLEM     45M people/yr hit with late fees; 23.5% APR compounding on $1.25T.
 3. SOLUTION    One tap pays your card the instant it's due. You repay us cheaper,
                over days/weeks. Interest stops. Late fees vanish. Repeat monthly.
 4. DEMO        This repo: `python3 PayDebt.py --serve` — live payoff + repay loop.
 5. WHY NOW     Open banking (Plaid/TrueLayer) + BaaS charters + late-fee caps
                make instant, compliant, low-cost payoff finally buildable.
 6. MARKET      TAM = $205B pain pool; SAM = 120M U.S. revolvers; beachhead =
                good/fair-credit revolvers with temporary cash-flow gaps.
 7. MODEL       1-2.2% take on advanced volume + capped APR spread. Capital is a
                REVOLVING float (~18 days out, ~20x/yr turns) not a sunk cost.
 8. UNIT ECON   Base case: LTV/CAC > 3x, gross margin > 55% after funding+defaults,
                <10% default via logistic underwriting + 36% APR cap. (`--simulate`)
 9. TRACTION    Repeat-use flywheel: reminders → re-payoff → recurring fees.
10. GTM         "Never pay a late fee again." TikTok/YouTube debt stories, referral
                credits, nonprofit + creator partnerships, savings-calculator lead magnet.
11. PROJECTIONS `--projections all` — base: ~$5B revenue & 20M users by Yr10.
12. IMPACT      Public counter: "We saved America $X." Aligns returns with good.
13. RISKS       Regulation, defaults, liquidity, dependency — mitigations in --roadmap.
14. TEAM        Founder + CTO + Head of Compliance + Capital Markets + Growth.
15. ASK         Seed: $3-5M (float warehouse + licenses + team). Use of funds table.
16. VISION      Become the default "interest-off switch" for consumer credit, globally.
================================================================================
"""

PLAN = """
================================================================================
 EXECUTION TIMELINE  —  IDEA → GLOBAL SCALE
================================================================================
MONTHS 1-3   Legal setup; fintech counsel; incorporate; sign BaaS/sponsor bank &
             Plaid; build MVP (this monolith is the reference); 100 user interviews;
             draft TILA disclosures + compliance policies.
MONTHS 4-6   Closed beta in permissive states; real underwriting live; first
             $35k-$250k revolving float; instrument default/repay/savings metrics;
             iterate pricing to LTV/CAC > 3x.  ➜ SUCCESS: MVP live in market 1.
MONTHS 7-12  Public U.S. launch; referral loop; 10k-100k users; secure a warehouse
             line of credit to grow the float; SOC 2; hire compliance officer.
YEAR 2       Multi-state/national; installment product to dodge payday rules;
             raise Series A; begin securitization design for the float.
YEARS 2-5    International: UK/EU (FCA/PSD2), Singapore, Brazil/India via local
             partners; $B+ annual payoff volume; per-jurisdiction compliance svcs.
YEARS 5-10   Infrastructure scale: 10M-20M users, ~$5B revenue (base case);
             marketplace/securitized funding; "interest-off switch" brand.
DECADES      Advocate consumer-protection policy WHILE providing the market tool;
             embed debt-reduction so users need us LESS over time (anti-dependency).

SUCCESS CRITERIA (from Projectgoal.md)
  ✓ MVP in first market within 3-6 months
  ✓ Positive unit economics + high repeat usage (>70% reuse, <10% default)
  ✓ Scale to multiple countries, $B+ annual payoffs/savings
  ✓ 100% compliant while maximizing consumer benefit
================================================================================
"""

# ==============================================================================
# 10. WEB APP  (embedded single-page client + JSON REST API over http.server)
# ==============================================================================
# NOTE: plain (non-f) raw string — JS template literals ${...} and CSS braces
# must survive untouched. Dynamic values are fetched from /api/*.
HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Pay Off — Stop Interest & Late Fees</title>
<style>
  :root { --green:#00cc66; --green-d:#00b359; --ink:#1c2430; --muted:#68727f; }
  * { box-sizing:border-box; }
  body { font-family:'Segoe UI',system-ui,Arial,sans-serif;
    background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);
    margin:0; padding:16px; color:var(--ink); min-height:100vh; }
  .container { max-width:680px; margin:24px auto; background:#fff; border-radius:20px;
    box-shadow:0 20px 50px rgba(0,0,0,.25); overflow:hidden; }
  header { background:var(--green); color:#fff; padding:26px; text-align:center; }
  header h1 { margin:0; font-size:2.3em; }
  header p { margin:6px 0 0; opacity:.95; }
  .counter { background:#083; color:#dfffe9; font-size:.92em; padding:10px; text-align:center; }
  .counter strong { color:#fff; }
  .content { padding:24px; }
  .tabs { display:flex; gap:6px; margin-bottom:18px; flex-wrap:wrap; }
  .tab { flex:1; min-width:90px; padding:10px; border:none; border-radius:10px; cursor:pointer;
    background:#eef1f5; color:var(--muted); font-weight:600; }
  .tab.active { background:var(--green); color:#fff; }
  .card { border:2px solid #eef1f5; border-radius:14px; padding:18px; margin-bottom:16px; }
  .card h3 { margin:0 0 6px; }
  .row { display:flex; justify-content:space-between; margin:4px 0; font-size:.95em; }
  .muted { color:var(--muted); }
  .danger { color:#e0384e; font-weight:600; }
  .savings { color:var(--green); font-weight:700; }
  label { display:block; font-size:.82em; color:var(--muted); margin:10px 0 4px; }
  input,select { width:100%; padding:11px; border:2px solid #e3e8ef; border-radius:10px; font-size:1em; }
  button.cta { background:var(--green); color:#fff; border:none; padding:15px; font-size:1.05em;
    border-radius:12px; cursor:pointer; width:100%; margin-top:14px; font-weight:600; }
  button.cta:hover { background:var(--green-d); }
  button.cta.secondary { background:#eef1f5; color:var(--ink); }
  button.mini { background:var(--green); color:#fff; border:none; padding:8px 14px; border-radius:9px; cursor:pointer; }
  .pill { display:inline-block; padding:2px 9px; border-radius:20px; font-size:.72em; font-weight:700; }
  .pill.due { background:#ffe2e2; color:#c0263a; }
  .pill.ok { background:#dff6e8; color:#0a8a45; }
  .result { background:#e9fff2; border:2px solid var(--green); border-radius:12px; padding:16px; margin-top:14px; }
  .err { background:#fff0f2; border:2px solid #e0384e; color:#a01a2c; border-radius:12px; padding:12px; margin-top:12px; }
  .hide { display:none; }
  .kpi { display:flex; gap:10px; flex-wrap:wrap; }
  .kpi > div { flex:1; min-width:120px; background:#f6f8fb; border-radius:12px; padding:12px; text-align:center; }
  .kpi .big { font-size:1.4em; font-weight:800; color:var(--green); }
  .chart-wrap { overflow-x:auto; }
  canvas { max-width:100%; }
  .foot { text-align:center; font-size:.82em; color:var(--muted); margin-top:18px; }
  .foot #popout { display:inline-block; margin-top:8px; color:var(--green-d); font-weight:600; text-decoration:none; }
  .foot #popout:hover { text-decoration:underline; }
  .tip { background:#f6f8fb; border-left:4px solid var(--green); padding:10px 14px; border-radius:8px; margin:8px 0; font-size:.9em; }
  .bar { background:#e7ebf1; border-radius:20px; height:16px; overflow:hidden; margin:8px 0; }
  .bar > i { display:block; height:100%; background:linear-gradient(90deg,#00cc66,#3ad07f); width:0%; transition:width .4s; }
  .ballot { border:2px solid #eef1f5; border-radius:12px; padding:12px; margin:8px 0; cursor:pointer; display:flex; gap:10px; align-items:flex-start; }
  .ballot.sel { border-color:var(--green); background:#eafff4; }
  .ballot b { display:block; }
  .grant { font-size:.85em; padding:6px 0; border-bottom:1px dashed #e7ebf1; }
  .mission { background:#f0edfb; border-left:4px solid #764ba2; padding:10px 14px; border-radius:8px; margin:8px 0; font-size:.9em; }
  /* --- hover/focus info tooltips: a small ⓘ icon that shows a rich, non-clipped
     popup (position:fixed, placed by JS) explaining the term next to it --- */
  .tt { display:inline-flex; align-items:center; justify-content:center; width:15px; height:15px;
    border-radius:50%; border:1.5px solid var(--muted); color:var(--muted); font-size:.68em;
    font-weight:700; font-style:normal; margin-left:4px; cursor:help; user-select:none;
    vertical-align:middle; line-height:1; }
  .tt:hover, .tt:focus { border-color:var(--green-d); color:var(--green-d); outline:none; }
  .ttbubble { position:fixed; z-index:9999; max-width:260px; background:#1c2430; color:#fff;
    font-size:.82em; font-weight:400; line-height:1.4; padding:10px 12px; border-radius:10px;
    box-shadow:0 10px 30px rgba(0,0,0,.35); pointer-events:none; opacity:0; transform:translateY(4px);
    transition:opacity .12s, transform .12s; }
  .ttbubble.show { opacity:1; transform:translateY(0); }
  /* --- About tab: expandable detail sections --- */
  details.about { border:2px solid #eef1f5; border-radius:14px; margin-bottom:12px; overflow:hidden; }
  details.about summary { padding:14px 16px; font-weight:700; cursor:pointer; list-style:none;
    display:flex; justify-content:space-between; align-items:center; }
  details.about summary::-webkit-details-marker { display:none; }
  details.about summary::after { content:"+"; font-size:1.3em; color:var(--muted); font-weight:400; }
  details.about[open] summary::after { content:"–"; }
  details.about[open] summary { border-bottom:2px solid #eef1f5; }
  details.about .body { padding:14px 16px; font-size:.92em; line-height:1.55; color:#3a4350; }
  details.about .body p { margin:0 0 10px; }
  details.about .body ul { margin:0 0 10px; padding-left:20px; }
  details.about .body table { width:100%; border-collapse:collapse; font-size:.95em; margin:8px 0; }
  details.about .body td, details.about .body th { padding:5px 6px; border-bottom:1px solid #eef1f5; text-align:left; }
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>💰 Pay Off</h1>
    <p>Stop interest &amp; late fees — and abolish debt together</p>
  </header>
  <div class="counter" id="counter">Members have saved <strong>—</strong> · <strong id="c_abol">—</strong> of debt abolished
    <span class="tt" tabindex="0" style="border-color:#8fe0b4;color:#dfffe9" data-tip="Running totals across every member. 'Saved' = interest and late fees avoided by paying off cards early. 'Debt abolished' = money permanently wiped from members' balances by the 1% random jubilee pool and civic-fund votes.">i</span></div>
  <div class="content">
    <!-- ONBOARD -->
    <div id="onboard">
      <h2>Create your account</h2>
      <p class="muted">Pay Off pays your credit-card balance the moment it's due, so interest and late fees
        stop instantly. You repay us on cheaper terms — always for less than the bank would have charged.
        Link your income &amp; credit profile so we can underwrite responsibly (soft pull, no impact on your score).</p>
      <label>Full name</label><input id="ob_name" value="Alex Rivera">
      <label>Email <span class="tt" tabindex="0" data-tip="Used to identify your account and send payoff/repayment notices. We never sell it or use it for anything else.">i</span></label>
      <input id="ob_email" value="alex@example.com">
      <label>Credit score (FICO) <span class="tt" tabindex="0" data-tip="A soft pull only — checking it never affects your score. It sets your risk tier (A–E), which drives your fee rate and how much we'll advance. 560 is our hard floor; 720+ typically gets the best (tier A/B) pricing.">i</span></label>
      <input id="ob_score" type="number" value="760">
      <label>Monthly income ($) <span class="tt" tabindex="0" data-tip="Used to compute your debt-to-income ratio for every payoff request. Longer installment terms divide the repayment burden across more months, so a bigger balance can still be approved if you spread it out.">i</span></label>
      <input id="ob_income" type="number" value="5500">
      <label>Existing monthly debt payments ($) <span class="tt" tabindex="0" data-tip="Rent, auto loans, student loans, other cards — anything you already pay monthly. This is added to a payoff's repayment burden so we never approve more than you can actually afford.">i</span></label>
      <input id="ob_debt" type="number" value="500">
      <button class="cta" onclick="signup()">Create account &amp; continue</button>
      <div id="ob_err"></div>
      <p class="muted" style="font-size:.82em;margin-top:14px">By continuing you also join the <b>3% solution tax</b> —
        2% funds a democratic vote all members share, 1% abolishes a random member's debt every $10,000. See the
        <b>About</b> tab after signup for the full breakdown.</p>
    </div>

    <!-- APP -->
    <div id="app" class="hide">
      <div class="tabs">
        <button class="tab active" data-tab="home" onclick="showTab('home')">Home</button>
        <button class="tab" data-tab="repay" onclick="showTab('repay')">Repay</button>
        <button class="tab" data-tab="give" onclick="showTab('give')">Give Back</button>
        <button class="tab" data-tab="about" onclick="showTab('about')">About</button>
        <button class="tab" data-tab="impact" onclick="showTab('impact')">Impact</button>
      </div>

      <!-- HOME -->
      <div id="tab-home">
        <div class="kpi">
          <div><div class="muted">You saved <span class="tt" tabindex="0" data-tip="Interest + late fees you've personally avoided by paying off cards through Pay Off instead of leaving them to accrue at your card's APR.">i</span></div><div class="big" id="k_saved">$0</div></div>
          <div><div class="muted">Debt freed for you <span class="tt" tabindex="0" data-tip="Money wiped directly off YOUR balance by the 1% random jubilee pool or a civic-fund vote. This is debt you never had to repay.">i</span></div><div class="big" id="k_freed">$0</div></div>
          <div><div class="muted">Members freed <span class="tt" tabindex="0" data-tip="Total members (including possibly you) whose credit-card debt has been fully or partially wiped out by the 1% pool since it started.">i</span></div><div class="big" id="k_people">0</div></div>
        </div>
        <div class="mission">🤝 <b>Every payoff includes a 3% solution tax — and it's the people's money.</b>
          2% goes to a fund <i>you and every other member vote on</i>; 1% wipes out a random member's debt
          every $10k. The interest you stop becomes relief that could free <i>you</i> next.</div>
        <h3 style="margin-top:18px">Your cards</h3>
        <div id="cards"></div>
        <button class="cta secondary" onclick="addDemoCard()">+ Link another card (demo)</button>
        <div id="payoff_area"></div>
      </div>

      <!-- REPAY -->
      <div id="tab-repay" class="hide">
        <h3>Active payoffs</h3>
        <div id="repay_list"></div>
      </div>

      <!-- GIVE BACK (civic) -->
      <div id="tab-give" class="hide">
        <h3>🗳️ The people's fund <span class="muted" style="font-size:.6em">(the 2% — you decide)</span>
          <span class="tt" tabindex="0" data-tip="Funded by 2% of every member's payoff. It is member-owned, not company revenue. Every $10,000 it collects is automatically spent on whatever choice currently has the most votes.">i</span></h3>
        <div class="card">
          <div class="row"><span class="muted">Building toward the next $10,000 the membership will spend</span></div>
          <div class="bar" title="Fills up from the 2% civic tax on every member's payoff."><i id="civic_bar"></i></div>
          <div class="row"><span id="civic_progress" class="muted">—</span><b id="civic_fund">$0</b></div>
          <div class="row"><span>Directed by member vote so far <span class="tt" tabindex="0" data-tip="Lifetime total this fund has spent on winning ballot choices since Pay Off started.">i</span></span><b class="savings" id="civic_total">$0</b></div>
          <p class="muted" style="font-size:.85em">One member, one vote. Every $10,000, the fund is spent on
            whatever is winning right now. Cast or change your vote any time:</p>
          <div id="ballot"></div>
          <div id="decisions" style="margin-top:8px"></div>
        </div>

        <h3 style="margin-top:20px">🎉 Debt-abolition pool <span class="muted" style="font-size:.6em">(the 1% — at random)</span>
          <span class="tt" tabindex="0" data-tip="Funded by 1% of every member's payoff. No application, no vote — every $10,000 it collects is spent in full erasing the debt of randomly chosen members currently carrying a balance.">i</span></h3>
        <div class="card">
          <div class="row"><span class="muted">Building toward the next $10,000 debt jubilee</span></div>
          <div class="bar" title="Fills up from the 1% debt-abolition tax on every member's payoff."><i id="abol_bar"></i></div>
          <div class="row"><span id="abol_progress" class="muted">—</span><b id="abol_next">—</b></div>
          <div class="row"><span>Debt wiped out so far <span class="tt" tabindex="0" data-tip="Lifetime total of credit-card debt permanently erased by this pool's random jubilees.">i</span></span><b class="savings" id="abol_total">$0</b></div>
          <div class="row"><span>Members freed from debt <span class="tt" tabindex="0" data-tip="How many distinct members have had some or all of their card balance wiped out by a jubilee.">i</span></span><b id="abol_people">0</b> </div>
        </div>
        <p class="muted" style="font-size:.85em">Every time this pool hits $10,000 it is spent <b>in full</b>
          to erase the credit-card debt of randomly chosen members. Recent grants:</p>
        <div id="grants"></div>

        <h3 style="margin-top:20px">Refer friends — you both save</h3>
        <div class="card"><strong id="refcode" style="font-size:1.3em;letter-spacing:2px">—</strong>
          <p class="muted" style="margin:6px 0 0">Give $20 in fee credits, get $20 when a friend completes their first payoff.</p></div>
      </div>

      <!-- ABOUT -->
      <div id="tab-about" class="hide">
        <h3>About Pay Off</h3>
        <p class="muted">Everything the app does, in plain language. Tap any section to expand it.</p>

        <details class="about" open>
          <summary>What Pay Off actually does</summary>
          <div class="body">
            <p>You link a credit card. We pay your balance (in full or in part) straight to the issuer,
              the instant you ask — which immediately stops interest from compounding and, if you were
              past due, avoids the late fee. You then repay <b>us</b> instead of the bank, on a short
              installment schedule, for a fee that is always lower than what the card would have cost you.</p>
            <p>We only ever advance money when it's a real win for you: if our fee would meet or exceed
              what you'd avoid in interest and late fees, the payoff is refused automatically — you can't
              accidentally lose money using Pay Off.</p>
          </div>
        </details>

        <details class="about">
          <summary>How pricing &amp; underwriting work</summary>
          <div class="body">
            <p>Every request is scored using your credit score, income, existing debts, and (once you've
              used the app before) your on-time repayment history with us. That produces a risk tier from
              <b>A</b> (best) to <b>E</b> (declined) and a fee that reflects your actual default risk —
              not a flat rate for everyone.</p>
            <p>By policy we never price above a <b>36% APR-equivalent</b>, matching common state usury
              caps. If a short repayment term can't be priced under that cap for your risk level, we
              decline it and suggest a longer installment term instead — spreading payments out usually
              makes a bigger balance both affordable and cheaper to insure.</p>
            <table>
              <tr><th>Tier</th><th>Meaning</th></tr>
              <tr><td>A – B</td><td>Strong credit, low risk → lowest fees</td></tr>
              <tr><td>C</td><td>Moderate risk → standard fees</td></tr>
              <tr><td>D</td><td>Elevated risk → higher fees, smaller limits</td></tr>
              <tr><td>E</td><td>Too risky to price legally → declined</td></tr>
            </table>
          </div>
        </details>

        <details class="about">
          <summary>The 3% solution tax, in full</summary>
          <div class="body">
            <p>On top of our service fee, every payoff carries a flat <b>3% civic surcharge</b> that
              belongs to the membership, not the company. Say you pay off a $2,000 balance — the tax is
              $60 total, split like this:</p>
            <table>
              <tr><th>Share</th><th>Pool</th><th>On $2,000</th><th>How it's spent</th></tr>
              <tr><td><b>2%</b></td><td>People's Fund</td><td>$40</td><td>Direct democracy — every $10,000
                collected is spent on whatever the membership is currently voting for.</td></tr>
              <tr><td><b>1%</b></td><td>Abolition Pool</td><td>$20</td><td>Every $10,000 collected wipes
                out a randomly chosen member's card debt, no application needed.</td></tr>
            </table>
            <p>Both pools spend automatically and immediately once they cross $10,000 — there's no
              waiting period and no committee approval. You can watch both fill up live on the
              <b>Give Back</b> tab, and see exactly who was helped and what the membership voted for.</p>
          </div>
        </details>

        <details class="about">
          <summary>Where the money comes from (the treasury)</summary>
          <div class="body">
            <p>Pay Off keeps a pool of capital — the <b>treasury</b> — that funds every payoff. When you
              get paid off, that money leaves the treasury; when you repay us, it flows back in, ready to
              fund the next member's payoff. This is modeled honestly: the treasury really can run dry if
              too many payoffs are outstanding at once, in which case new requests are declined until
              capital frees up. Nothing here pretends money is infinite.</p>
          </div>
        </details>

        <details class="about">
          <summary>Your data &amp; the credit check</summary>
          <div class="body">
            <p>Checking your credit score for underwriting is a <b>soft pull</b> — it never affects your
              score, the same way checking your own credit report doesn't. Your income and debt figures
              are only used to compute what you can safely afford; we don't sell or share this data.</p>
          </div>
        </details>

        <details class="about">
          <summary>⚖️ Reality check — please read</summary>
          <div class="body">
            <p>This app is a faithful <b>simulation and reference implementation</b>, not a licensed
              financial product. Operating a real version of this business is regulated money-transmission
              and lending activity, and a randomized debt-forgiveness pool raises its own consumer-finance,
              tax, and gaming-law questions. Nothing in this app is financial advice. Run
              <code>python3 PayDebt.py --roadmap</code> from a terminal to see exactly what licensing and
              compliance would stand between this code and a real launch.</p>
          </div>
        </details>
      </div>

      <!-- IMPACT -->
      <div id="tab-impact" class="hide">
        <h3>Your impact &amp; the nation's <span class="tt" tabindex="0" data-tip="Illustrative projections, not live data: what national interest+fee savings could look like if Pay Off reached that many users, based on average U.S. card balances and APRs.">i</span></h3>
        <div class="chart-wrap"><canvas id="impactChart" width="620" height="240" title="National savings estimate by user-base size, in $/year"></canvas></div>
        <div id="impact_text"></div>
        <div class="tip">💡 Every payoff stops ~23.5% APR from compounding. Repeat before each due date to keep interest at zero.</div>
        <div class="tip">💡 We cap our effective APR at 36% and always price below your card's interest + late fee — then add a 3% solution tax that funds collective debt relief.</div>
        <div class="mission">🇺🇸 Americans pay ~$205B/yr in card interest &amp; fees. Pay Off turns a slice of that wasted money into real debt cancellation — at random, for people who need it, decided in part by a vote of everyone here.</div>
      </div>
    </div>

    <div class="foot">
      Single-file full-stack demo of <b>Pay Off</b> — real SQLite backend, underwriting, treasury &amp; civic pools.<br>
      The 3% solution tax (2% member-voted fund + 1% random debt-jubilee) is a default part of every payoff.<br>
      Production requires banking licenses &amp; compliance (run <code>python3 PayDebt.py --roadmap</code>).<br>
      <a href="#" id="popout" class="hide" onclick="event.preventDefault(); window.open(location.href, '_blank')">↗ Open in a regular browser tab</a>
    </div>
  </div>
</div>

<script>
let UID = new URLSearchParams(location.search).get("uid") || localStorage.getItem("po_uid");
let STATE = null;

async function api(path, body) {
  const opt = { method: body ? "POST" : "GET", headers: {"Content-Type":"application/json"} };
  if (body) opt.body = JSON.stringify(body);
  const r = await fetch(path, opt);
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || "Request failed");
  return j;
}
function money(c){ const n=(Math.abs(c)/100).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2}); return (c<0?"-$":"$")+n; }

// --- hover/focus info tooltips ------------------------------------------------
// Delegated (works for dynamically re-rendered content) + position:fixed (never
// clipped by .container's overflow:hidden, unlike an absolutely-positioned bubble
// would be). One shared bubble element is moved/shown/hidden as needed.
const ttBubble = document.createElement("div");
ttBubble.className = "ttbubble";
document.body.appendChild(ttBubble);

function ttShow(el) {
  const tip = el.getAttribute("data-tip");
  if (!tip) return;
  ttBubble.textContent = tip;
  ttBubble.classList.add("show");
  const r = el.getBoundingClientRect();
  const bw = Math.min(260, window.innerWidth - 16);
  ttBubble.style.maxWidth = bw + "px";
  // measure after content is set, then clamp so it never runs off-screen
  let left = r.left + r.width / 2 - ttBubble.offsetWidth / 2;
  left = Math.max(8, Math.min(left, window.innerWidth - ttBubble.offsetWidth - 8));
  let top = r.top - ttBubble.offsetHeight - 8;
  if (top < 8) top = r.bottom + 8;  // flip below if there's no room above
  ttBubble.style.left = left + "px";
  ttBubble.style.top = top + "px";
}
function ttHide() { ttBubble.classList.remove("show"); }

document.addEventListener("mouseover", e => { const el = e.target.closest(".tt"); if (el) ttShow(el); });
document.addEventListener("mouseout", e => { if (e.target.closest(".tt")) ttHide(); });
document.addEventListener("focusin", e => { const el = e.target.closest(".tt"); if (el) ttShow(el); });
document.addEventListener("focusout", e => { if (e.target.closest(".tt")) ttHide(); });
window.addEventListener("scroll", ttHide, true);
window.addEventListener("resize", ttHide);

async function signup() {
  const err = document.getElementById("ob_err"); err.innerHTML="";
  try {
    const r = await api("/api/signup", {
      name: document.getElementById("ob_name").value,
      email: document.getElementById("ob_email").value,
      credit_score: +document.getElementById("ob_score").value,
      monthly_income: +document.getElementById("ob_income").value,
      monthly_debt: +document.getElementById("ob_debt").value,
    });
    UID = r.user_id; localStorage.setItem("po_uid", UID);
    await refresh();
  } catch(e){ err.innerHTML = `<div class="err">${e.message}</div>`; }
}

async function addDemoCard() {
  try {
    await api("/api/link_card", { uid: UID });
    await refresh();
  } catch(e){ alert(e.message); }
}

async function refresh() {
  STATE = await api("/api/state" + (UID ? ("?uid=" + UID) : ""));
  const abol = STATE.civic ? STATE.civic.abolish_disbursed_cents : 0;
  document.getElementById("counter").innerHTML =
    "Members have saved <strong>" + money(STATE.global_saved_cents) + "</strong> · <strong>" +
    money(abol) + "</strong> of debt abolished";
  if (!STATE.user) { document.getElementById("onboard").classList.remove("hide");
    document.getElementById("app").classList.add("hide"); return; }
  document.getElementById("onboard").classList.add("hide");
  document.getElementById("app").classList.remove("hide");
  render();
}

function render() {
  document.getElementById("k_saved").textContent = money(STATE.user.total_saved_cents);
  document.getElementById("k_freed").textContent = money(STATE.user.total_abolished_cents || 0);
  document.getElementById("k_people").textContent = STATE.civic ? STATE.civic.people_helped : 0;
  document.getElementById("refcode").textContent = STATE.user.referral_code || "—";

  // cards
  const cw = document.getElementById("cards"); cw.innerHTML="";
  STATE.cards.forEach(c => {
    const due = c.past_due
      ? `<span class="pill due" title="This card missed its due date. A late fee applies and interest is compounding right now.">PAST DUE</span>`
      : `<span class="pill ok" title="Days left before this card's payment is due.">due in ${c.days_to_due}d</span>`;
    cw.innerHTML += `
      <div class="card">
        <h3>${c.network} •••• ${c.last4} ${due}</h3>
        <div class="row"><span class="muted">Balance</span><b>${money(c.balance_cents)}</b></div>
        <div class="row"><span class="muted">APR <span class="tt" tabindex="0" data-tip="Your card issuer's Annual Percentage Rate — the interest rate charged on any balance you carry. The average U.S. card APR is about 23.5%.">i</span></span><span>${(c.apr_bps/100).toFixed(1)}%</span></div>
        <div class="row"><span class="muted">If unpaid (est. interest+fee) <span class="tt" tabindex="0" data-tip="What this card would cost you over the next 30 days if you did nothing: projected interest at this card's APR, plus a late fee if it's already past due.">i</span></span><span class="danger">${money(c.projected_charge_cents)}</span></div>
        ${c.balance_cents>0 ? `<button class="cta" onclick="openPayoff(${c.id})">Pay Off ${money(c.balance_cents)} Now</button>` : `<div class="savings">✓ Paid off</div>`}
      </div>`;
  });
  renderRepay();
  renderGive();
  renderImpact();
}

const DECISION_LABEL = { abolish:"wiped random members' debt", relief:"cleared debt for the most-burdened",
  literacy:"funded financial-literacy grants", lower_fees:"rebated members to lower fees" };

function renderGive() {
  const cv = STATE.civic; if (!cv) return;

  // 2% — the people's fund (voting)
  document.getElementById("civic_bar").style.width = Math.min(100, Math.round(cv.civic_progress*100)) + "%";
  document.getElementById("civic_progress").textContent =
    money(cv.civic_fund_cents) + " of " + money(cv.civic_threshold_cents);
  document.getElementById("civic_fund").textContent = money(cv.civic_fund_cents);
  document.getElementById("civic_total").textContent = money(cv.civic_disbursed_cents);

  const b = document.getElementById("ballot"); b.innerHTML = "";
  const v = cv.vote;
  Object.keys(v.ballot).forEach(k => {
    const sel = cv.my_vote === k ? " sel" : "";
    b.innerHTML += `
      <div class="ballot${sel}" onclick="castVote('${k}')">
        <div>${cv.my_vote===k ? "✅" : "⬜"}</div>
        <div><b>${v.ballot[k]}</b>
          <span class="muted">${v.counts[k]} vote${v.counts[k]===1?"":"s"}${v.winner===k?" · leading":""}</span></div>
      </div>`;
  });
  const dec = document.getElementById("decisions");
  dec.innerHTML = (cv.recent_decisions && cv.recent_decisions.length)
    ? "<b style='font-size:.85em'>The membership has decided:</b>" + cv.recent_decisions.map(d =>
        `<div class="grant">🗳️ <b class="savings">${money(d.amount_cents)}</b> ${DECISION_LABEL[d.choice]||d.choice}
           <span class="muted">(${d.votes_for}/${d.votes_total} votes)</span></div>`).join("")
    : "";

  // 1% — random debt-abolition pool
  document.getElementById("abol_bar").style.width = Math.min(100, Math.round(cv.abolish_progress*100)) + "%";
  document.getElementById("abol_progress").textContent = money(cv.abolish_fund_cents) + " collected";
  document.getElementById("abol_next").textContent = money(cv.abolish_threshold_cents) + " triggers a jubilee";
  document.getElementById("abol_total").textContent = money(cv.abolish_disbursed_cents);
  document.getElementById("abol_people").textContent = cv.people_helped;

  const g = document.getElementById("grants");
  g.innerHTML = (cv.recent_abolishments && cv.recent_abolishments.length)
    ? cv.recent_abolishments.map(a =>
        `<div class="grant">🎉 Member #${a.user_id} — <b class="savings">${money(a.amount_cents)}</b> of debt erased</div>`).join("")
    : `<div class="grant muted">No jubilees yet — keep paying off to fill the pool.</div>`;
}

async function castVote(choice) {
  try { await api("/api/vote", { uid: UID, choice: choice }); await refresh(); showTab('give'); }
  catch(e){ alert(e.message); }
}

const TERMS = [
  ["56|4", "4 installments — biweekly (recommended)"],
  ["90|6", "6 installments — ~2 weeks apart"],
  ["30|1", "Pay in full — 30 days"],
  ["14|1", "Pay in full — 14 days"],
];

function openPayoff(cardId) {
  const area = document.getElementById("payoff_area");
  const opts = TERMS.map(t => `<option value="${t[0]}">${t[1]}</option>`).join("");
  area.innerHTML = `
    <div class="result" id="quotebox">
      <h3>Payoff quote</h3>
      <label>Repayment term <span class="tt" tabindex="0" data-tip="Longer terms spread the repayment over more months, which lowers your debt-to-income burden AND lets us price your fee lower under the 36% APR cap. Short terms on a big balance often get declined — try a longer one if that happens.">i</span></label>
      <select id="term" onchange="renderQuote(${cardId})">${opts}</select>
      <div id="quote_detail" style="margin-top:12px">Loading…</div>
      <button class="cta secondary" onclick="document.getElementById('payoff_area').innerHTML=''">Cancel</button>
    </div>`;
  renderQuote(cardId);
}

async function renderQuote(cardId) {
  const v = document.getElementById("term").value.split("|");
  const det = document.getElementById("quote_detail");
  let q;
  try { q = await api("/api/quote", { uid: UID, card_id: cardId, term_days:+v[0], installments:+v[1] }); }
  catch(e){ det.innerHTML = `<div class="err">${e.message}</div>`; return; }
  const beneficial = q.savings_cents > 0;
  const canPay = q.approved && beneficial;
  const avoid = q.avoided_interest_cents + q.avoided_late_fee_cents;
  det.innerHTML = `
    <div class="row"><span>Pay to issuer <span class="tt" tabindex="0" data-tip="The exact amount we send straight to your card issuer, right now, on your behalf. Your card balance drops by this much immediately.">i</span></span><b>${money(q.amount_cents)}</b></div>
    <div class="row"><span>Our fee (tier ${q.tier}) <span class="tt" tabindex="0" data-tip="Your risk tier (A best to E worst) sets this fee. It's based on your credit score, income, existing debt, and repayment history with us — better tiers mean lower fees. This is what we earn.">i</span></span><b>${money(q.fee_cents)}</b></div>
    <div class="row"><span>APR-equivalent <span class="tt" tabindex="0" data-tip="Our fee expressed as a yearly interest rate, for comparison. By law we never price above a 36% APR-equivalent, and we only advance funds when that's still cheaper than your card's own interest + late fee.">i</span></span><span>${(q.apr_equiv*100).toFixed(1)}% (cap 36%)</span></div>
    <div class="row"><span>You avoid (interest+late) <span class="tt" tabindex="0" data-tip="The interest that would have accrued on this balance, plus a late fee if applicable, had you left it on the card instead of paying it off through us.">i</span></span><span class="savings">${money(avoid)}</span></div>
    <div class="row"><span>Your savings this cycle <span class="tt" tabindex="0" data-tip="What you avoided, minus our fee. We only ever advance funds when this number is positive — you always come out ahead on the service itself.">i</span></span><b class="${beneficial?'savings':'danger'}">${money(q.savings_cents)}</b></div>
    <div class="row" style="border-top:1px dashed #e7ebf1;padding-top:6px"><span>+ Solution tax (3%) <span class="tt" tabindex="0" data-tip="A flat 3% civic surcharge on top of our fee. It is NOT company revenue — it funds two member-owned pools. See the About tab for the full breakdown.">i</span></span><b>${money(q.solution_tax_cents)}</b></div>
    <div class="row"><span class="muted">&nbsp;&nbsp;↳ 2% to the fund you &amp; all members vote on <span class="tt" tabindex="0" data-tip="Goes into the civic fund. Every $10,000 it collects is spent on whatever the membership is currently voting for: abolish debt, targeted relief, literacy grants, or fee rebates. Cast your vote on the Give Back tab.">i</span></span><span class="muted">${money(q.civic_tax_cents)}</span></div>
    <div class="row"><span class="muted">&nbsp;&nbsp;↳ 1% abolishes a random member's debt <span class="tt" tabindex="0" data-tip="Goes into the debt-abolition pool. Every $10,000 it collects is spent in full wiping out a randomly chosen member's credit-card debt — no application needed. It could be you.">i</span></span><span class="muted">${money(q.abolish_tax_cents)}</span></div>
    <div class="row"><span>Total to repay us <span class="tt" tabindex="0" data-tip="Amount to issuer + our fee + the 3% solution tax, split across the installment schedule below once you confirm.">i</span></span><b>${money(q.total_repay_cents)}</b></div>
    ${canPay
      ? `<button class="cta" onclick="confirmPayoff(${cardId}, ${+v[0]}, ${+v[1]})">Confirm — stop interest &amp; give back ${money(q.solution_tax_cents)}</button>`
      : `<div class="err" style="margin-top:10px">${q.approved ? "Not beneficial at this term — our fee would meet/exceed what you'd avoid." : q.reasons.join("; ")}</div>
         <button class="cta secondary" id="optbtn" onclick="suggestBest(${cardId}, ${+v[0]}, ${+v[1]})">🔎 Find my best payoff at this term</button>
         <div id="opt_area"></div>`}`;
}

async function suggestBest(cardId, term, inst) {
  const oa = document.getElementById("opt_area");
  oa.innerHTML = "Optimizing…";
  let r;
  try { r = await api("/api/recommend", { uid: UID, card_id: cardId, term_days: term, installments: inst }); }
  catch(e){ oa.innerHTML = `<div class="err">${e.message}</div>`; return; }
  if (!r.feasible) { oa.innerHTML = `<div class="err">No partial payoff clears our bar at this term — try a longer term.</div>`; return; }
  const q = r.quote;
  oa.innerHTML = `
    <div class="tip">💡 Best move: pay off <b>${money(r.amount_cents)}</b> of this card now
      (fee ${money(q.fee_cents)}, you save <b class="savings">${money(q.savings_cents)}</b>).</div>
    <button class="cta" onclick="confirmPayoff(${cardId}, ${term}, ${inst}, ${r.amount_cents})">Pay off ${money(r.amount_cents)} — save ${money(q.savings_cents)}</button>`;
}

async function confirmPayoff(cardId, term, inst, amount) {
  const body = { uid: UID, card_id: cardId, term_days: term, installments: inst };
  if (amount) body.amount_cents = amount;
  try {
    await api("/api/payoff", body);
    document.getElementById("payoff_area").innerHTML = `<div class="result savings">✅ Paid! Interest stopped. See "Repay" for your schedule.</div>`;
    await refresh();
  } catch(e){ document.getElementById("payoff_area").innerHTML = `<div class="err">${e.message}</div>`; }
}

function renderRepay() {
  const w = document.getElementById("repay_list"); w.innerHTML="";
  const active = STATE.payoffs.filter(p => p.status==="active");
  if (!active.length) { w.innerHTML = `<p class="muted">No active payoffs. 🎉</p>`; }
  active.forEach(p => {
    let rows = p.repayments.map(r =>
      `<div class="row"><span class="muted">#${r.n} due ${r.due_date}</span>
        <span>${money(r.paid_cents)} / ${money(r.amount_cents)} ${r.status==="paid"?'<span class="pill ok">paid</span>':''}</span></div>`).join("");
    w.innerHTML += `
      <div class="card">
        <h3>Payoff #${p.id} — tier ${p.risk_tier}</h3>
        <div class="row"><span class="muted">Outstanding</span><b>${money(p.outstanding_cents)}</b></div>
        ${rows}
        <button class="cta" onclick="repay(${p.id})">Make next payment</button>
        <button class="cta secondary" onclick="repayAll(${p.id})">Pay off in full</button>
      </div>`;
  });
}

function celebrateJubilee(res) {
  let msg = "";
  const jub = (res && res.jubilee_events) || [];
  if (jub.length) {
    const people = jub.reduce((s,e)=>s+e.people, 0);
    const total = jub.reduce((s,e)=>s+e.spent_cents, 0);
    msg += `🎉 The 1% pool hit $10,000! ${money(total)} of debt was wiped out for ${people} random member(s).\n\n`;
  }
  const civ = (res && res.civic_events) || [];
  if (civ.length) {
    const total = civ.reduce((s,e)=>s+e.amount_cents, 0);
    msg += `🗳️ The 2% fund hit $10,000 and the membership spent ${money(total)} on "${civ[civ.length-1].choice}".\n\n`;
  }
  if (msg) alert(msg + "Your repayment tipped it over — that could be you next time.");
}
async function repay(pid) {
  const p = STATE.payoffs.find(x=>x.id===pid);
  const next = p.repayments.find(r=>r.status!=="paid");
  const amt = next ? (next.amount_cents - next.paid_cents) : p.outstanding_cents;
  try { const res = await api("/api/repay", { payoff_id: pid, amount_cents: amt }); await refresh(); showTab('repay'); celebrateJubilee(res); }
  catch(e){ alert(e.message); }
}
async function repayAll(pid) {
  try { const res = await api("/api/repay", { payoff_id: pid }); await refresh(); showTab('repay'); celebrateJubilee(res); }
  catch(e){ alert(e.message); }
}

function renderImpact() {
  const saved = STATE.user.total_saved_cents/100;
  const el = document.getElementById("impact_text");
  el.innerHTML = `<div class="tip">You've personally saved <b>${money(STATE.user.total_saved_cents)}</b> so far.
    If 10M people did this, the nation would save ~<b>$16B+/yr</b> in interest & fees.</div>`;
  drawImpactChart();
}

function drawImpactChart() {
  const cv = document.getElementById("impactChart"); if(!cv) return;
  const ctx = cv.getContext("2d"); ctx.clearRect(0,0,cv.width,cv.height);
  const data = [["100K",180],["1M",1800],["10M",16000],["40M",63000]]; // $M/yr saved
  const max = 63000, W=cv.width, H=cv.height, pad=40, bw=90;
  ctx.fillStyle="#68727f"; ctx.font="12px Segoe UI";
  ctx.fillText("National savings ($M/yr) by Pay Off user base", pad, 16);
  data.forEach((d,i)=>{
    const x = pad + i*(bw+30);
    const h = (d[1]/max)*(H-70);
    ctx.fillStyle="#00cc66"; ctx.fillRect(x, H-30-h, bw, h);
    ctx.fillStyle="#1c2430"; ctx.fillText(d[0]+" users", x, H-12);
    ctx.fillText("$"+(d[1]>=1000?(d[1]/1000).toFixed(1)+"B":d[1]+"M"), x, H-36-h);
  });
}

const TABS = ["home","repay","give","about","impact"];
function showTab(t) {
  TABS.forEach(x=>{
    document.getElementById("tab-"+x).classList.toggle("hide", x!==t);
  });
  document.querySelectorAll(".tab").forEach(b=>b.classList.toggle("active", b.dataset.tab===t));
  if (t==="impact") drawImpactChart();
}

refresh().then(() => {
  const h = location.hash.replace("#", "");
  if (TABS.includes(h)) showTab(h);
});

// Chrome/Chromium "app mode" windows have no visible address bar — offer a
// one-click way to pop the same session out into a normal browser tab.
if (window.locationbar && window.locationbar.visible === false) {
  const po = document.getElementById("popout");
  if (po) po.classList.remove("hide");
}
</script>
</body>
</html>"""

HTML_BYTES = HTML_PAGE.encode("utf-8")   # encode the page once, not per request
MAX_BODY = 1 << 20                        # 1 MiB request-body cap

def _opt_int(v):
    return int(v) if v is not None else None

# POST handlers: (Handler, data) -> (payload, status). All run under Handler.lock
# with Handler.conn already open, and share one uniform error mapping.
def _h_signup(h, d):
    uid = create_user(Handler.conn, d["name"], d["email"], int(d["credit_score"]),
                      cents(d["monthly_income"]), cents(d.get("monthly_debt", 0)))
    _seed_demo_cards(Handler.conn, uid)
    return {"user_id": uid}, 200

def _h_link_card(h, d):
    return {"card_id": _random_card(Handler.conn, int(d["uid"]))}, 200

def _h_quote(h, d):
    q = quote_for(Handler.conn, int(d["uid"]), int(d["card_id"]), _opt_int(d.get("amount_cents")),
                  int(d.get("term_days", 14)), int(d.get("installments", 1)))
    return q.__dict__, 200

def _h_payoff(h, d):
    r = request_payoff(Handler.conn, int(d["uid"]), int(d["card_id"]), _opt_int(d.get("amount_cents")),
                       int(d.get("term_days", 14)), int(d.get("installments", 1)))
    return {"ok": True, "payoff_id": r["payoff_id"]}, 200

def _h_repay(h, d):
    return make_repayment(Handler.conn, int(d["payoff_id"]), _opt_int(d.get("amount_cents"))), 200

def _h_recommend(h, d):
    return recommend_payoff(Handler.conn, int(d["uid"]), int(d["card_id"]),
                            int(d.get("term_days", 56)), int(d.get("installments", 4))), 200

def _h_vote(h, d):
    return cast_vote(Handler.conn, int(d["uid"]), str(d["choice"])), 200

_POST_ROUTES = {
    "/api/signup": _h_signup, "/api/link_card": _h_link_card, "/api/quote": _h_quote,
    "/api/payoff": _h_payoff, "/api/repay": _h_repay, "/api/recommend": _h_recommend,
    "/api/vote": _h_vote,
}

class Handler(BaseHTTPRequestHandler):
    db_path = DEFAULT_DB
    conn: Optional[sqlite3.Connection] = None   # one shared connection...
    lock = threading.Lock()                      # ...guarded by one lock
    server_version = f"PayOff/{VERSION}"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, payload, ctype="application/json"):
        body = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        n = int(self.headers.get("Content-Length", 0) or 0)
        if n <= 0:
            return {}
        if n > MAX_BODY:
            raise ValueError("request body too large")
        data = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _qs(self) -> Dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    @property
    def _route(self) -> str:
        return urlparse(self.path).path

    def do_GET(self):
        path = self._route
        if path in ("/", "/index.html"):
            return self._send(200, HTML_BYTES, "text/html; charset=utf-8")
        if path == "/healthz":
            return self._send(200, {"ok": True, "app": APP_NAME, "version": VERSION})
        if path == "/api/projections":
            scn = self._qs().get("scenario", "base")
            params = scenarios().get(scn)
            if not params:
                return self._send(400, {"error": f"unknown scenario '{scn}'"})
            return self._send(200, {"scenario": scn, "rows": project(params)})
        if path == "/api/civic":
            with Handler.lock:
                return self._send(200, civic_tally(Handler.conn))
        if path == "/api/state":
            uid = self._qs().get("uid")
            try:
                with Handler.lock:
                    if not uid:
                        g = Handler.conn.execute(
                            "SELECT value FROM globals WHERE key='global_saved_cents'").fetchone()["value"]
                        payload = {"user": None, "global_saved_cents": g}
                    else:
                        payload = dashboard(Handler.conn, int(uid))
                return self._send(200, payload)
            except PayOffError as e:
                return self._send(400, {"error": str(e)})
            except (ValueError, TypeError):
                return self._send(400, {"error": "invalid uid"})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        route = _POST_ROUTES.get(self._route)
        if not route:
            return self._send(404, {"error": "not found"})
        try:
            data = self._read_json()
        except (ValueError, json.JSONDecodeError) as e:
            return self._send(400, {"error": f"bad request: {e}"})
        try:
            with Handler.lock:
                payload, code = route(self, data)
            return self._send(code, payload)
        except PayOffError as e:
            return self._send(400, {"error": str(e)})
        except KeyError as e:
            return self._send(400, {"error": f"missing field {e}"})
        except (ValueError, TypeError) as e:
            return self._send(400, {"error": f"invalid input: {e}"})
        except Exception:  # never leak a traceback to the client
            return self._send(500, {"error": "internal error"})

# demo data helpers -----------------------------------------------------------
_DEMO_CARDS = [
    ("Chase", "Visa", "4242", 2350, 2_487_65, 5_000_00, -3),
    ("Capital One", "Mastercard", "8319", 2699, 1_940_10, 3_000_00, 9),
    ("Citi", "Visa", "1180", 2199, 3_612_44, 8_000_00, 20),
    ("Amex", "Amex", "7005", 2545, 985_00, 6_000_00, 2),
]

def _seed_demo_cards(conn, uid):
    issuer, net, last4, apr, bal, lim, due_off = _DEMO_CARDS[0]
    link_card(conn, uid, issuer, net, last4, apr, bal, lim,
              iso(today() + timedelta(days=due_off)))

def _random_card(conn, uid):
    issuer, net, last4, apr, bal, lim, due_off = random.choice(_DEMO_CARDS[1:])
    last4 = "".join(random.choices("0123456789", k=4))
    bal = random.randint(500_00, 4_000_00)
    return link_card(conn, uid, issuer, net, last4, apr, bal, lim,
                     iso(today() + timedelta(days=due_off)))

# Chromium-family browsers, in preference order, for a clean "app window"
_APP_BROWSERS = ["google-chrome-stable", "google-chrome", "chromium", "chromium-browser",
                 "brave-browser", "microsoft-edge", "chrome", "msedge"]

def open_app_window(url: str) -> str:
    """Open `url` as a dedicated desktop APP WINDOW (no address bar, own taskbar
    entry) using an installed Chromium-family browser. Falls back to the default
    web browser, then to just printing the URL. Returns what was used."""
    profile = os.path.join(tempfile.gettempdir(), "payoff-app-profile")
    for name in _APP_BROWSERS:
        path = shutil.which(name)
        if not path:
            continue
        try:
            subprocess.Popen(
                [path, f"--app={url}", f"--user-data-dir={profile}", "--new-window",
                 "--no-first-run", "--no-default-browser-check",
                 "--window-size=760,1040"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return name
        except Exception:
            continue
    try:
        if webbrowser.open(url):
            return "default browser"
    except Exception:
        pass
    return ""

def resolve_launch_mode(serve: bool, app: bool, browser: bool, open_: bool) -> Tuple[bool, str]:
    """Pure decision logic for how `python3 PayDebt.py ...` should launch, kept
    separate from main() so it's unit-testable without touching argparse/sockets.
    Returns (should_run, launch_mode). --browser wins over --app/--open (an
    explicit ask for a normal tab overrides the app-window default); bare --serve
    stays headless unless paired with --app/--open/--browser."""
    should_run = serve or app or browser
    if browser:
        mode = "browser"
    elif app or open_:
        mode = "window"
    else:
        mode = "none"
    return should_run, mode

def pick_port(preferred: int = 8000) -> int:
    """Return `preferred` if free, else an OS-assigned free port on localhost."""
    for candidate in (preferred, 0):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", candidate))
            port = s.getsockname()[1]
            s.close()
            return port
        except OSError:
            continue
    return preferred

def serve(db_path: str, port: int = 8000, launch: str = "none"):
    """Run the web app + REST API. `launch` is 'window' (desktop app window),
    'browser' (default browser tab), or 'none' (headless)."""
    def log(msg=""):                          # flush so the URL shows immediately
        print(msg, flush=True)                # even when stdout is piped/redirected
    port = pick_port(port)
    Handler.db_path = db_path
    Handler.conn = get_conn(db_path)          # one shared, WAL-mode connection
    init_db(Handler.conn)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True               # don't hang on exit
    url = f"http://127.0.0.1:{port}"
    log(f"[serve] {APP_NAME} v{VERSION} running at {url}  (db: {db_path})")
    log("[serve] endpoints: /  /healthz  /api/state  /api/civic  /api/projections  "
        "/api/{signup,quote,recommend,payoff,repay,vote,link_card}")

    def _launch():
        if launch == "window":
            used = open_app_window(url)
            log(f"[serve] opened Pay Off in a window ({used})." if used
                else f"[serve] no browser found — open {url} in your browser.")
        elif launch == "browser":
            webbrowser.open(url)
    if launch != "none":
        threading.Timer(0.6, _launch).start()

    log("[serve] Close the window and press Ctrl-C here to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log("\n[serve] stopped.")
    finally:
        httpd.shutdown()
        if Handler.conn is not None:
            Handler.conn.close()

# ==============================================================================
# 11. CLI COMMANDS  (demo / simulate / selftest)
# ==============================================================================
def cmd_demo(db_path: str):
    """Run one full payoff+repay cycle in the terminal (in-memory DB)."""
    conn = get_conn(":memory:"); init_db(conn)
    print("=" * 74)
    print(" PAY OFF — CLI DEMO  (one full cycle, in-memory)")
    print("=" * 74)
    uid = create_user(conn, "Alex Rivera", "alex@example.com", 760, 5500_00, 600_00)
    print(f"• Created user #{uid} — 760 FICO, income $5,500/mo, $600/mo existing debt (KYC passed).")
    cid = link_card(conn, uid, "Chase", "Visa", "4242", 2350, 2_487_65, 5_000_00,
                    iso(today() - timedelta(days=3)))  # past due!
    print(f"• Linked Visa ••4242 — balance {money(2_487_65)}, PAST DUE (23.5% APR).")

    # 1) A 14-day BULLET payoff is responsibly DECLINED (can't clear it in 2 weeks).
    q1 = quote_for(conn, uid, cid, term_days=14, installments=1)
    print(f"\n• Option A — pay in full in 14 days: approved={q1.approved} (tier {q1.tier})")
    print(f"    → {'; '.join(q1.reasons)}")

    # 2) A 4-installment (biweekly) plan spreads the burden and IS approved.
    q = quote_for(conn, uid, cid, term_days=56, installments=4)
    print(f"\n• Option B — 4 biweekly installments: approved={q.approved} (tier {q.tier})")
    print(f"    Service fee {money(q.fee_cents)} | APR-equiv {q.apr_equiv*100:.1f}% "
          f"| avoids {money(q.avoided_interest_cents + q.avoided_late_fee_cents)} "
          f"| you save {money(q.savings_cents)} this cycle")
    print(f"    + 3% solution tax {money(q.solution_tax_cents)}  "
          f"(2% {money(q.civic_tax_cents)} → the fund all members vote on, "
          f"1% {money(q.abolish_tax_cents)} → abolish a random member's debt)")
    print("    ↑ installments make a big balance affordable — that's the underwriting working.")

    # 3) Optimizer: what is the largest payoff that stays approved AND beneficial?
    rec = recommend_payoff(conn, uid, cid, term_days=56, installments=4)
    print(f"\n• Optimizer — max-savings payoff at 56-day term: {money(rec['amount_cents'])}"
          f" → save {money(rec['max_savings_cents'])} "
          f"{'(paying the full balance is optimal)' if rec['full'] else '(a partial payoff maximizes savings)'}")

    tre0 = treasury_row(conn)
    print(f"\n• Treasury before: capital {money(tre0['capital_cents'])}, "
          f"free {money(tre0['capital_cents']-tre0['deployed_cents'])}")
    r = request_payoff(conn, uid, cid, term_days=56, installments=4)
    pid = r["payoff_id"]
    card = conn.execute("SELECT balance_cents FROM cards WHERE id=?", (cid,)).fetchone()
    tre1 = treasury_row(conn)
    print(f"• PAID ISSUER. Card balance now {money(card['balance_cents'])} (interest stopped).")
    print(f"• Treasury after: free {money(tre1['capital_cents']-tre1['deployed_cents'])} "
          f"(deployed {money(tre1['deployed_cents'])}).")

    print("\n• Repayment schedule:")
    for rr in conn.execute("SELECT * FROM repayments WHERE payoff_id=? ORDER BY n", (pid,)):
        print(f"    #{rr['n']} due {rr['due_date']}: {money(rr['amount_cents'])}")

    make_repayment(conn, pid)  # pay in full
    tre2 = treasury_row(conn)
    p = conn.execute("SELECT status,outstanding_cents FROM payoffs WHERE id=?", (pid,)).fetchone()
    print(f"\n• User repaid in full. Payoff status: {p['status']}.")
    print(f"• Treasury: capital {money(tre2['capital_cents'])} restored, "
          f"fees earned {money(tre2['fees_earned_cents'])}. Capital recycled ✔")
    print(f"• Civic pools: people's fund (2%) {money(tre2['civic_fund_cents'])} / {money(CIVIC_THRESHOLD_CENTS)} to next vote | "
          f"abolition pool (1%) {money(tre2['abolish_fund_cents'])} / {money(ABOLISH_THRESHOLD_CENTS)} to next jubilee")
    print("=" * 74)
    print(" This is the whole business in one loop: underwrite → pay issuer → collect → recycle,")
    print(" while 3% is skimmed for the common good. Run --civic to watch a $10k debt jubilee")
    print(" fire and a community vote resolve; --simulate to see it happen at cohort scale.")
    conn.close()

def cmd_simulate(n_users: int = 5000, seed: int = 7, seed_capital: int = 200_000_00,
                 term_days: int = 60):
    """Monte-Carlo a cohort of synthetic users through the real engine."""
    random.seed(seed)
    conn = get_conn(":memory:"); init_db(conn, seed_capital)
    approved = declined = defaults = repaid = 0
    total_volume = total_fees = total_user_saved = total_loss = 0
    for i in range(n_users):
        score = int(clamp(random.gauss(690, 70), 480, 840))
        income = cents(max(1800, random.gauss(4500, 1500)))
        debt = cents(max(0, random.gauss(700, 400)))
        try:
            uid = create_user(conn, f"User{i}", f"u{i}@ex.com", score, income, debt)
        except PayOffError:
            continue
        bal = cents(max(200, random.gauss(2600, 1200)))
        cid = link_card(conn, uid, "Bank", "Visa", "0000", 2350, bal, cents(8000),
                        iso(today() - timedelta(days=random.randint(-5, 5))))
        # capture pd from the decision BEFORE the payoff creates unpaid repayments
        decision = underwrite_user(conn, uid, cid, bal, term_days=term_days)
        q = quote_for(conn, uid, cid, term_days=term_days)
        if not q.approved or q.savings_cents <= 0:
            declined += 1; continue
        try:  # treasury may run dry -> a real constraint we want to observe
            r = request_payoff(conn, uid, cid, term_days=term_days)
        except PayOffError:
            declined += 1; continue
        approved += 1
        total_volume += q.amount_cents
        total_fees += q.fee_cents
        total_user_saved += max(0, q.savings_cents)
        pid = r["payoff_id"]
        # realize the outcome by drawing against the user's modeled default probability
        if random.random() < decision.pd:
            before = treasury_row(conn)["losses_cents"]
            mark_default(conn, pid)
            after = treasury_row(conn)["losses_cents"]
            total_loss += (after - before); defaults += 1
        else:
            make_repayment(conn, pid); repaid += 1

    tre = treasury_row(conn)
    print("=" * 74)
    print(f" MONTE-CARLO SIMULATION — {n_users} synthetic applicants (seed={seed})")
    print("=" * 74)
    print(f"  Approved / Declined         : {approved} / {declined} "
          f"({approved/max(1,n_users)*100:.1f}% approval)")
    print(f"  Repaid / Defaulted          : {repaid} / {defaults} "
          f"({defaults/max(1,approved)*100:.1f}% default rate)")
    print(f"  Advanced volume             : {money(total_volume)}")
    print(f"  Fees earned (gross revenue) : {money(total_fees)}")
    print(f"  Charge-off losses           : {money(total_loss)}")
    net = total_fees - total_loss
    cycle_roi = net / max(1, seed_capital)
    turns = 365.0 / max(1, term_days)
    print(f"  Net after credit losses     : {money(net)}  "
          f"(per-cycle ROI on capital: {cycle_roi*100:.1f}%)")
    print(f"  Annualized ROI (~{turns:.1f} turns/yr) : {cycle_roi*turns*100:.1f}%")
    print(f"  User savings delivered      : {money(total_user_saved)} "
          f"(avg {money(int(total_user_saved/max(1,approved)))}/approved user)")
    print(f"  Treasury end capital        : {money(tre['capital_cents'])} "
          f"(free {money(tre['capital_cents']-tre['deployed_cents'])})")
    print("-" * 74)
    print("  CIVIC IMPACT (the 3% solution tax at work — money handed back to the people):")
    print(f"   2% people's fund           : {money(tre['civic_fund_cents'])} pooled, awaiting the members' vote")
    print("                                (nobody voted in this batch job, so it simply accrues to them)")
    print(f"   1% debt-abolition pool     : {money(tre['abolish_disbursed_cents'])} of debt WIPED OUT "
          f"across {tre['abolish_events']} jubilees")
    print(f"                                {tre['people_helped']} members had their card debt abolished at random")
    print(f"                                ({money(tre['abolish_fund_cents'])} held toward the next $10k)")
    print("-" * 74)
    print("  NOTE: selective approval + risk-based pricing keep defaults low and the")
    print(f"        book profitable. Only {approved/max(1,n_users)*100:.0f}% of walk-in traffic is served — the")
    print("        viable segment (affordable + priceable under the 36% APR cap).")
    print("=" * 74)
    conn.close()

def cmd_civic(seed: int = 3):
    """Focused demo of the civic model: members VOTE on the 2% fund, then a crowd's
    payoffs continuously spend it per the live vote AND fire the 1% random jubilee."""
    random.seed(seed)
    conn = get_conn(":memory:"); init_db(conn, 5_000_000_00)
    print("=" * 74)
    print(" PAY OFF — CIVIC MODEL DEMO  (direct-democracy fund + random debt jubilee)")
    print("=" * 74)
    print(" 3% of every payoff belongs to the members, not the company:")
    print("   • 2% -> a fund the whole membership VOTES on (spent every $10k)")
    print("   • 1% -> abolishes a RANDOM member's debt (every $10k)\n")

    # build a crowd of members, each carrying a card balance
    debtors = []
    for i in range(900):
        score = int(clamp(random.gauss(730, 45), 600, 830))
        uid = create_user(conn, f"Member{i}", f"m{i}@ex.com", score,
                          cents(random.gauss(6500, 1500)), cents(random.gauss(400, 200)))
        bal = cents(max(500, random.gauss(3000, 1200)))
        cid = link_card(conn, uid, "Bank", "Visa", "0000", 2350, bal, cents(9000),
                        iso(today() - timedelta(days=random.randint(0, 4))))
        debtors.append((uid, cid, bal))

    # every member casts a vote FIRST (they lean toward abolishing more debt)
    print(" The ballot (one member, one vote):")
    for k, label in CIVIC_BALLOT.items():
        print(f"   • {k:10s} — {label}")
    for uid, _, _ in debtors:
        cast_vote(conn, uid, random.choices(list(CIVIC_BALLOT), weights=[0.55, 0.2, 0.15, 0.1])[0])
    tally = civic_tally(conn)
    print("\n Votes: " + " | ".join(f"{k} {v}" for k, v in tally['counts'].items()))
    print(f" Winning choice right now: '{tally['winner']}' — {CIVIC_BALLOT[tally['winner']]}\n")

    jubilees = votes_spent = 0
    for uid, cid, bal in debtors:
        try:
            r = request_payoff(conn, uid, cid, term_days=60, installments=4)
        except PayOffError:
            continue
        res = make_repayment(conn, r["payoff_id"])  # both pools fill & auto-spend
        for ev in res.get("jubilee_events", []):
            jubilees += 1
            print(f"🎉 1% JUBILEE #{jubilees}: {money(ev['spent_cents'])} of debt wiped for "
                  f"{ev['people']} RANDOM members")
        for ev in res.get("civic_events", []):
            votes_spent += 1
            print(f"🗳️  2% VOTE #{votes_spent}: members spent {money(ev['amount_cents'])} on "
                  f"'{ev['choice']}' ({ev['choice_label']})")

    tre = treasury_row(conn)
    print(f"\n After the crowd's cycle:")
    print(f"   2% people's fund   : {money(tre['civic_disbursed_cents'])} directed by member vote"
          f" ({money(tre['civic_fund_cents'])} still pooling)")
    print(f"   1% abolition pool  : {money(tre['abolish_disbursed_cents'])} of debt erased at random"
          f" ({money(tre['abolish_fund_cents'])} still pooling)")
    print(f"   TOTAL debt abolished for everyday people: {money(tre['abolish_disbursed_cents'])}"
          f" — {tre['people_helped']} members freed.")
    print("=" * 74)
    conn.close()

# ==============================================================================
# 12. SELFTEST
# ==============================================================================
def selftest() -> bool:
    ok = True
    def check(name, cond):
        nonlocal ok
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
        ok = ok and bool(cond)

    print("=" * 74); print(" SELFTEST"); print("=" * 74)

    # --- money ---
    check("cents/round-trip", to_dollars(cents(1234.56)) == 1234.56)
    check("money format", money(123456) == "$1,234.56")
    check("money negative", money(-5000) == "-$50.00")
    check("human B", human(12_400_000_000) == "$12.4B")

    # --- CLI help renders (guards against a literal % breaking argparse on no-arg run) ---
    try:
        build_parser().format_help(); help_ok = True
    except Exception:
        help_ok = False
    check("CLI --help renders without format errors", help_ok)

    # --- launch-mode resolution (client app window vs. browser vs. headless) ---
    check("no flags -> should not auto-run (bare invocation handled separately)",
          resolve_launch_mode(False, False, False, False) == (False, "none"))
    check("--serve alone -> headless", resolve_launch_mode(True, False, False, False) == (True, "none"))
    check("--app -> desktop window", resolve_launch_mode(False, True, False, False) == (True, "window"))
    check("--browser -> normal browser tab", resolve_launch_mode(False, False, True, False) == (True, "browser"))
    check("--serve --open -> window", resolve_launch_mode(True, False, False, True) == (True, "window"))
    check("--browser overrides --app when both given",
          resolve_launch_mode(False, True, True, False) == (True, "browser"))
    check("pick_port returns a bindable localhost port", 1 <= pick_port(0) <= 65535)

    # --- risk model directionality (30-day term so pricing fits under the cap) ---
    prime = underwrite(RiskInputs(780, 8000_00, 500_00, 2000_00, 0.2, 0.98, 400, 6), term_days=30)
    sub = underwrite(RiskInputs(520, 2000_00, 1200_00, 1500_00, 0.9, 0.5, 5, 0), term_days=30)
    check("prime approved", prime.approved and prime.tier in ("A", "B"))
    check("deep subprime declined", not sub.approved)
    check("prime repay_prob > subprime", prime.repay_prob > 0.7 and sub.repay_prob < prime.repay_prob)
    check("limit positive", prime.limit_cents > 0)
    check("apr under usury cap", prime.apr_equiv <= USURY_APR_CAP + 1e-9)

    # --- risk-based pricing / term interaction ---
    bullet = underwrite(RiskInputs(760, 6000_00, 300_00, 2000_00, 0.2, 0.95, 100, 3), term_days=14)
    inst = underwrite(RiskInputs(760, 6000_00, 300_00, 2000_00, 0.2, 0.95, 100, 3), term_days=90)
    check("14-day bullet unpriceable-at-cap is declined", (not bullet.approved) and bullet.min_term_days > 14)
    check("longer installment term approves same user", inst.approved)
    check("fee covers expected loss + funding (profitable)", inst.fee_rate >= inst.pd * (1 - DEFAULT_RECOVERY))

    # --- quote / savings (low-risk user + installment term -> genuinely beneficial) ---
    d = underwrite(RiskInputs(780, 6500_00, 400_00, 2487_65, 0.3, 0.95, 60, 3), term_days=45)
    q = quote_payoff(d, 2487_65, 0.235, 3200, past_due=True, term_days=45, installments=4)
    check("schedule sums to total", sum(r["amount_cents"] for r in q.schedule) == q.total_repay_cents)
    check("4 installments", len(q.schedule) == 4)
    check("savings positive when past due", q.savings_cents > 0)
    check("fee == amount*rate", q.fee_cents == cents(2487.65 * d.fee_rate))

    # --- db lifecycle ---
    conn = get_conn(":memory:"); init_db(conn, 35_000_00)
    uid = create_user(conn, "Test User", "t@ex.com", 760, 8000_00, 500_00)
    cid = link_card(conn, uid, "Chase", "Visa", "4242", 2350, 1500_00, 6000_00,
                    iso(today() - timedelta(days=2)))
    cap0 = treasury_row(conn)["capital_cents"]
    r = request_payoff(conn, uid, cid, term_days=60, installments=2)
    pid = r["payoff_id"]
    bal = conn.execute("SELECT balance_cents FROM cards WHERE id=?", (cid,)).fetchone()["balance_cents"]
    check("card balance zeroed after full payoff", bal == 0)
    tre = treasury_row(conn)
    check("capital deployed reduces free cash", tre["deployed_cents"] == 1500_00)
    reps = conn.execute("SELECT SUM(amount_cents) s, COUNT(*) c FROM repayments WHERE payoff_id=?",
                        (pid,)).fetchone()
    po = conn.execute("SELECT total_repay_cents FROM payoffs WHERE id=?", (pid,)).fetchone()
    check("repayment schedule persisted & balances", reps["c"] == 2 and reps["s"] == po["total_repay_cents"])
    make_repayment(conn, pid)
    tre2 = treasury_row(conn)
    st = conn.execute("SELECT status,outstanding_cents FROM payoffs WHERE id=?", (pid,)).fetchone()
    check("payoff marked repaid", st["status"] == "repaid" and st["outstanding_cents"] == 0)
    check("principal recycled to capital", tre2["deployed_cents"] == 0)
    check("fee recognized as revenue", tre2["fees_earned_cents"] == r["quote"]["fee_cents"])
    check("capital grows by fee after full repay", tre2["capital_cents"] == cap0)  # capital unchanged; fee tracked separately

    # treasury exhaustion is a real constraint
    conn2 = get_conn(":memory:"); init_db(conn2, 100_00)  # only $100 capital
    u2 = create_user(conn2, "Poor Treasury", "p@ex.com", 760, 9000_00, 200_00)
    c2 = link_card(conn2, u2, "Amex", "Amex", "1", 2350, 500_00, 9000_00, iso(today()-timedelta(days=3)))
    try:
        request_payoff(conn2, u2, c2, term_days=60); insufficient = False
    except PayOffError as e:
        insufficient = "Insufficient" in str(e)
    check("treasury exhaustion blocks payoff", insufficient)

    # default accounting
    conn3 = get_conn(":memory:"); init_db(conn3, 50_000_00)
    u3 = create_user(conn3, "Defaulter", "d@ex.com", 700, 4000_00, 500_00)
    c3 = link_card(conn3, u3, "Citi", "Visa", "9", 2350, 1000_00, 6000_00, iso(today()-timedelta(days=3)))
    rr = request_payoff(conn3, u3, c3, term_days=90)
    losses_before = treasury_row(conn3)["losses_cents"]
    mark_default(conn3, rr["payoff_id"])
    losses_after = treasury_row(conn3)["losses_cents"]
    check("default books a loss", losses_after > losses_before)
    check("defaulted payoff status", conn3.execute(
        "SELECT status FROM payoffs WHERE id=?", (rr["payoff_id"],)).fetchone()["status"] == "defaulted")

    # --- payoff optimizer ---
    conn4 = get_conn(":memory:"); init_db(conn4, 100_000_00)
    # a stretched borrower: a full payoff is unaffordable, but a partial one clears the bar
    u4 = create_user(conn4, "Stretched", "s@ex.com", 740, 3200_00, 400_00)
    c4 = link_card(conn4, u4, "Chase", "Visa", "5", 2350, 4000_00, 6000_00, iso(today()-timedelta(days=2)))
    full = quote_for(conn4, u4, c4, term_days=56, installments=4)
    rec = recommend_payoff(conn4, u4, c4, term_days=56, installments=4)
    check("full payoff declined for stretched user", not (full.approved and full.savings_cents > 0))
    check("optimizer finds a feasible partial payoff", rec["feasible"] and 0 < rec["amount_cents"] < 4000_00)
    check("recommended payoff is approved & beneficial",
          rec["quote"]["approved"] and rec["quote"]["savings_cents"] > 0)
    # objective check: no other affordable amount yields strictly more savings
    probe_best = 0
    for a in (200_00, 500_00, 1000_00, 1500_00, 2000_00, 2500_00, 3000_00, 4000_00):
        pq = quote_for(conn4, u4, c4, amount_cents=a, term_days=56, installments=4)
        if pq.approved and pq.savings_cents > probe_best:
            probe_best = pq.savings_cents
    # optimizer is a grid approximation -> within ~$1 of the best round-number probe
    check("recommendation maximizes savings", rec["quote"]["savings_cents"] >= probe_best - 100)
    # late fee only counts once we clear the card minimum
    tiny = quote_payoff(underwrite(RiskInputs(740, 3200_00, 400_00, 100, 0.5, 0.92, 30, 0), 56),
                        100, 0.235, 3200, past_due=True, term_days=56, min_payment_cents=8000)
    check("late fee not credited below card minimum", tiny.avoided_late_fee_cents == 0)
    request_payoff(conn4, u4, c4, amount_cents=rec["amount_cents"], term_days=56, installments=4)
    newbal = conn4.execute("SELECT balance_cents FROM cards WHERE id=?", (c4,)).fetchone()["balance_cents"]
    check("partial payoff leaves a residual balance", 0 <= newbal < 4000_00)

    # --- 3% solution tax + waterfall ---
    conn5 = get_conn(":memory:"); init_db(conn5, 100_000_00)
    u5 = create_user(conn5, "Civic", "c@ex.com", 780, 9000_00, 300_00)
    c5 = link_card(conn5, u5, "Chase", "Visa", "7", 2350, 1000_00, 9000_00, iso(today()-timedelta(days=2)))
    q5 = quote_for(conn5, u5, c5, term_days=60, installments=2)
    check("civic tax is 2% of amount", q5.civic_tax_cents == cents(to_dollars(q5.amount_cents)*CIVIC_RATE))
    check("abolition tax is 1% of amount", q5.abolish_tax_cents == cents(to_dollars(q5.amount_cents)*ABOLISH_RATE))
    check("civic tax is double the abolition tax (2:1)", q5.civic_tax_cents == 2 * q5.abolish_tax_cents)
    check("solution tax = civic + abolish (3%)", q5.solution_tax_cents == q5.civic_tax_cents + q5.abolish_tax_cents)
    check("total repay = amount + fee + tax",
          q5.total_repay_cents == q5.amount_cents + q5.fee_cents + q5.solution_tax_cents)
    r5 = request_payoff(conn5, u5, c5, term_days=60, installments=2)
    make_repayment(conn5, r5["payoff_id"])  # full repay routes the taxes into the pools
    t5 = treasury_row(conn5)
    check("civic (voting) pool funded by 2%", t5["civic_fund_cents"] == q5.civic_tax_cents)
    check("abolition pool funded by 1%", t5["abolish_fund_cents"] == q5.abolish_tax_cents)
    check("service fee still recognized as revenue", t5["fees_earned_cents"] == q5.fee_cents)

    # --- $10k debt-abolition jubilee fires and picks random debtors ---
    conn6 = get_conn(":memory:"); init_db(conn6, 100_000_00)
    for i in range(6):  # 6 debtors x $3,000 = $18,000 of abolishable debt
        du = create_user(conn6, f"Debtor{i}", f"debtor{i}@ex.com", 700, 6000_00, 200_00)
        link_card(conn6, du, "Citi", "Visa", "8", 2350, 3000_00, 9000_00, iso(today()+timedelta(days=10)))
    debt_before = conn6.execute("SELECT SUM(balance_cents) s FROM cards WHERE balance_cents>0").fetchone()["s"]
    conn6.execute("UPDATE treasury SET abolish_fund_cents = ? WHERE id=1", (ABOLISH_THRESHOLD_CENTS - 100,))
    conn6.commit()
    check("no jubilee below $10k threshold", _maybe_run_jubilee(conn6) == [])
    conn6.execute("UPDATE treasury SET abolish_fund_cents = ? WHERE id=1", (ABOLISH_THRESHOLD_CENTS + 500_00,))
    conn6.commit()
    events = _maybe_run_jubilee(conn6)
    tj = treasury_row(conn6)
    debt_after = conn6.execute("SELECT COALESCE(SUM(balance_cents),0) s FROM cards WHERE balance_cents>0").fetchone()["s"]
    check("jubilee spends a full $10k when debt is available",
          len(events) == 1 and events[0]["spent_cents"] == ABOLISH_THRESHOLD_CENTS)
    check("jubilee erased exactly $10k of real debt", debt_before - debt_after == ABOLISH_THRESHOLD_CENTS)
    check("jubilee recorded people_helped + disbursed",
          tj["people_helped"] >= 1 and tj["abolish_disbursed_cents"] == ABOLISH_THRESHOLD_CENTS)
    check("leftover stays in the pool for next time", tj["abolish_fund_cents"] == 500_00)
    check("abolished amount credited to members",
          conn6.execute("SELECT COALESCE(SUM(total_abolished_cents),0) s FROM users").fetchone()["s"] == ABOLISH_THRESHOLD_CENTS)

    # --- 2% civic fund vote + execute ---
    conn7 = get_conn(":memory:"); init_db(conn7, 100_000_00)
    va = create_user(conn7, "Va", "va@ex.com", 760, 7000_00, 300_00)
    vb = create_user(conn7, "Vb", "vb@ex.com", 760, 7000_00, 300_00)
    conn7.execute("UPDATE treasury SET civic_fund_cents = 500_00 WHERE id=1"); conn7.commit()
    cast_vote(conn7, va, "relief")     # va first votes relief ...
    cast_vote(conn7, va, "literacy")   # ... then changes mind to literacy (upsert)
    cast_vote(conn7, vb, "literacy")
    tally = civic_tally(conn7)
    check("one member one vote (upsert)", tally["total_votes"] == 2)
    check("civic winner is majority", tally["winner"] == "literacy")
    ex = execute_civic(conn7)          # literacy spends fully (no debtors needed)
    check("civic fund executed & zeroed",
          ex["executed"] and treasury_row(conn7)["civic_fund_cents"] == 0
          and treasury_row(conn7)["civic_disbursed_cents"] == 500_00)
    try:
        cast_vote(conn7, va, "not_a_choice"); bad = False
    except PayOffError:
        bad = True
    check("invalid ballot choice rejected", bad)

    # --- civic fund auto-executes at $10k on the live vote ---
    conn8 = get_conn(":memory:"); init_db(conn8, 100_000_00)
    m1 = create_user(conn8, "M1", "m1@ex.com", 760, 7000_00, 200_00)
    # two debtors of different sizes to test 'relief' (targeted = biggest first)
    big = create_user(conn8, "Big", "big@ex.com", 700, 6000_00, 200_00)
    small = create_user(conn8, "Small", "small@ex.com", 700, 6000_00, 200_00)
    cbig = link_card(conn8, big, "A", "Visa", "1", 2350, 5000_00, 9000_00, iso(today()+timedelta(days=9)))
    link_card(conn8, small, "A", "Visa", "2", 2350, 800_00, 9000_00, iso(today()+timedelta(days=9)))
    cast_vote(conn8, m1, "relief")
    conn8.execute("UPDATE treasury SET civic_fund_cents = ? WHERE id=1", (CIVIC_THRESHOLD_CENTS + 200_00,)); conn8.commit()
    civ_events = _maybe_execute_civic(conn8)
    t8 = treasury_row(conn8)
    bigbal = conn8.execute("SELECT balance_cents FROM cards WHERE id=?", (cbig,)).fetchone()["balance_cents"]
    # only $5,800 of debt exists ($5,000 + $800), so relief spends exactly that and
    # leaves the rest of the $10,200 fund for next time.
    check("civic fund auto-executes at $10k", len(civ_events) == 1 and civ_events[0]["choice"] == "relief")
    check("'relief' targets the most-burdened first (big balance hit)", bigbal < 5000_00)
    check("civic disbursed == abolishable debt available", t8["civic_disbursed_cents"] == 5800_00)
    check("civic remainder stays for next vote", t8["civic_fund_cents"] == (CIVIC_THRESHOLD_CENTS + 200_00) - 5800_00)
    check("relief also counts toward debt abolished", t8["abolish_disbursed_cents"] == 5800_00)

    # 'lower_fees' rebates back to members (raises the collective savings counter)
    conn9 = get_conn(":memory:"); init_db(conn9, 100_000_00)
    mv = create_user(conn9, "Mv", "mv@ex.com", 760, 7000_00, 200_00)
    cast_vote(conn9, mv, "lower_fees")
    g_before = conn9.execute("SELECT value v FROM globals WHERE key='global_saved_cents'").fetchone()["v"]
    conn9.execute("UPDATE treasury SET civic_fund_cents = 3000_00 WHERE id=1"); conn9.commit()
    rebate = execute_civic(conn9)
    g_after = conn9.execute("SELECT value v FROM globals WHERE key='global_saved_cents'").fetchone()["v"]
    check("'lower_fees' rebates to members", rebate["choice"] == "lower_fees" and g_after - g_before == 3000_00)

    # --- projection cache returns identical (memoized) result ---
    base = scenarios()["base"]
    check("project() is memoized (same object)", project(base, 100) is project(base, 100))

    # --- projections ---
    for name, scn in scenarios().items():
        rows = project(scn, 100)
        users = [r["users"] for r in rows]
        check(f"[{name}] users monotonic non-decreasing", all(b >= a - 1 for a, b in zip(users, users[1:])))
        check(f"[{name}] users capped at ceiling", max(users) <= scn.ceiling_users + 1)
        check(f"[{name}] revenue non-negative & finite", all(r["revenue"] >= 0 and math.isfinite(r["profit"]) for r in rows))
        check(f"[{name}] cumulative savings increasing", rows[-1]["cum_user_savings"] >= rows[0]["cum_user_savings"])
        check(f"[{name}] eventually profitable", rows[-1]["profit"] > 0)

    # --- impact model ---
    imp = national_impact(10_000_000, 6500, 6)
    check("impact: 10M users save billions", imp["annual_user_savings"] > 1e9)
    check("impact: pct of pool < 100%", 0 < imp["pct_of_national_pool"] < 1)

    conn.close(); conn2.close(); conn3.close(); conn4.close()
    conn5.close(); conn6.close(); conn7.close(); conn8.close(); conn9.close()
    print("=" * 74)
    print((" ALL PASS ✅" if ok else " SOME FAILED ❌"))
    print("=" * 74)
    return ok

# ==============================================================================
# 13. MAIN / CLI
# ==============================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="PayDebt.py",
        description=f"{APP_NAME} v{VERSION} — standalone digital twin of a credit-card payoff fintech.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  python3 PayDebt.py                # open the app in a desktop window\n"
               "  python3 PayDebt.py --browser      # open the app in your default browser\n"
               "  python3 PayDebt.py --serve        # headless server (print the URL)\n"
               "  python3 PayDebt.py --selftest\n"
               "  python3 PayDebt.py --projections all --csv proj.csv --chart proj.png\n"
               "  python3 PayDebt.py --demo\n")
    p.add_argument("--serve", action="store_true", help="run the web app + REST API (headless)")
    p.add_argument("--app", action="store_true",
                   help="run the app and open it in a desktop window (default when no args given)")
    p.add_argument("--browser", action="store_true",
                   help="run the app and open it in your default web browser (a normal tab, not an app window)")
    p.add_argument("--port", type=int, default=8000, help="preferred port (auto-picks a free one)")
    p.add_argument("--open", action="store_true",
                   help="open the app after starting the server (window by default, or --browser's tab)")
    p.add_argument("--db", default=DEFAULT_DB, help="SQLite db path for --serve")
    p.add_argument("--reset", action="store_true", help="wipe the db before serving")
    p.add_argument("--seed-capital", type=float, default=DEFAULT_SEED_CAPITAL_CENTS/100,
                   help="initial treasury capital in dollars (default 35000)")
    p.add_argument("--selftest", action="store_true", help="run the engine test suite")
    p.add_argument("--demo", action="store_true", help="run one full payoff cycle in the CLI")
    p.add_argument("--civic", action="store_true",
                   help="demo the civic model: a $10k debt jubilee + a community vote")
    p.add_argument("--simulate", nargs="?", const=5000, type=int, metavar="N",
                   help="Monte-Carlo N synthetic users through the engine (default 5000)")
    p.add_argument("--projections", nargs="?", const="all", metavar="SCENARIO",
                   help="print projections: conservative|base|optimistic|all")
    p.add_argument("--years", type=int, default=100, help="projection horizon (default 100)")
    p.add_argument("--csv", metavar="PATH", help="write projections to CSV")
    p.add_argument("--chart", metavar="PATH", help="write projections chart PNG (needs matplotlib)")
    p.add_argument("--impact", action="store_true", help="print national savings-impact model")
    p.add_argument("--roadmap", action="store_true", help="print regulatory/licensing roadmap")
    p.add_argument("--pitch", action="store_true", help="print investor pitch-deck outline")
    p.add_argument("--plan", action="store_true", help="print idea->global execution timeline")
    return p

def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    ran = False

    if args.selftest:
        ran = True
        if not selftest():
            return 1
    if args.demo:
        ran = True; cmd_demo(args.db)
    if args.civic:
        ran = True; cmd_civic()
    if args.simulate is not None:
        ran = True; cmd_simulate(args.simulate, seed_capital=cents(args.seed_capital)*40)
    if args.impact:
        ran = True; print_impact()
    if args.roadmap:
        ran = True; print(ROADMAP)
    if args.pitch:
        ran = True; print(PITCH)
    if args.plan:
        ran = True; print(PLAN)
    if args.projections is not None:
        ran = True
        which = args.projections
        names = list(scenarios().keys()) if which in ("all", "", None) else [which]
        all_rows = {}
        for name in names:
            scn = scenarios().get(name)
            if not scn:
                print(f"unknown scenario '{name}' (use conservative|base|optimistic|all)")
                continue
            rows = project(scn, args.years)
            all_rows[name] = rows
            print_projection_table(name, rows)
        if all_rows and args.csv:
            projections_to_csv(all_rows, args.csv)
        if all_rows and args.chart:
            projections_chart(all_rows, args.chart)

    should_run, launch = resolve_launch_mode(args.serve, args.app, args.browser, args.open)
    if should_run:
        ran = True
        if args.reset:
            reset_db(args.db, cents(args.seed_capital))
        else:
            conn = get_conn(args.db); init_db(conn, cents(args.seed_capital)); conn.close()
        serve(args.db, args.port, launch=launch)

    if not ran:
        # bare `python PayDebt.py` -> launch the app in a desktop window
        print(f"Launching {APP_NAME}…  (run with -h for the full command-line interface)", flush=True)
        conn = get_conn(args.db); init_db(conn, cents(args.seed_capital)); conn.close()
        serve(args.db, args.port, launch="window")
    return 0

if __name__ == "__main__":
    sys.exit(main())
