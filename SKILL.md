---
name: options-position-checker
description: Check an options position before expiry eats it — moneyness, intrinsic vs extrinsic value, breakeven and the spot move still needed, theta bleed over your horizon, IV percentile, bid/ask spread, delta, max loss/profit, and early-assignment risk on short American options — with a HOLD, MANAGE, or CLOSE NOW verdict. No network, no API key.
summary: Read an options position snapshot against expiry, breakeven distance, theta, IV, and liquidity, score it 0 to 100, and say plainly whether to hold, manage (trim/roll/hedge), or close now.
version: 1.0.0
tags: [options, calls, puts, theta, implied-volatility, expiry, greeks, crypto, trading]
keywords: [should I hold my call, option breakeven, theta decay cost, option expiring worthless, assignment risk]
use_cases:
  - Decide whether to hold, manage, or close an options position
  - See how far spot must move just to break even at expiry
  - Catch theta bleed and IV crush before they erase the premium
  - Flag naked short calls and early-assignment risk
docs_url: https://github.com/mrsaepudin40/options-position-checker
---

# Options Position Checker

Check an options position before expiry does:
moneyness, intrinsic vs extrinsic value, breakeven
and the spot move still needed, theta bleed over
your horizon, IV percentile, bid/ask spread, delta,
max loss/profit, and early-assignment risk — scored
0 to 100, verdict **HOLD**, **MANAGE**, or
**CLOSE NOW**.

Use when the user asks whether a call/put is worth
holding, how far spot must move to break even, or
what time decay will cost. Do NOT use it for a perp
position (perp-position-checker), a lending position
(lending-health-checker), or a spot trade plan
(trade-plan-auditor). This answers one question:
does *this option* still have time, room, and an exit?

## What this skill does NOT do

It never buys, sells, rolls, exercises, or hedges
anything. Every state-changing action needs the
user's explicit instruction for that exact venue,
contract, size, and time. It never fetches quotes,
Greeks, or IV itself; the agent gathers facts from
the venue page and the checker only scores the
snapshot. Theta without a quoted value is a labelled
linear extrinsic-decay estimate, not a pricing model.
A verdict is not a promise spot or IV will hold.

## Requirements

Python 3, terminal, read/write access. No network, no
API key, nothing to install. `scripts/check.py` is
standard library only.

## Workflow

### 1. Gather the position snapshot
Build one JSON object per `reference/options-rules.md`:
`underlying`, `option_type` (`call`/`put`), `side`
(`long`/`short`), `strike`, `spot`, `entry_premium`,
`current_premium`, `contracts`, `days_to_expiry`,
`horizon_days`, `expected_spot_change_pct`,
`account_equity_usd`, and optionally `multiplier`,
`implied_volatility_pct`, `iv_percentile`,
`theta_per_contract_per_day` (signed, as quoted),
`delta`, `bid`, `ask`, `american_style`,
`event_before_expiry`, `collateral_usd`.

Missing optional facts score no deduction and are
listed under `unknown_facts`. Refuse non-JSON or
snapshots missing required fields. Never invent a
premium, Greek, or IV — read them from the venue, and
ask the user for their expected move or test scenarios
labelled as such. Offer `examples/sample-hold.json`
as an invented test first when there is no real snapshot.

### 2. Run the checker
```bash
python3 scripts/check.py --input snapshot.json --output report.json
```
It reads only the input file, makes no network calls.
On error, report it exactly; do not hand-write a report.

### 3. Present and get the go-ahead
Report verdict + score, every hard blocker, every flag
with deduction, green flags, unknown facts, and the
math: moneyness, intrinsic/extrinsic, breakeven and
required move, current PnL, max loss/profit, theta
over the horizon, expiry PnL at the expected spot,
spread, capital at risk. CLOSE NOW means close (or
cover, if short) before anything else — do not wait
for expiry to decide. Re-check live quotes right
before acting. Get explicit go-ahead first.

### 4. Execute and verify
Only after explicit instruction, act only on the named
venue/contract/size, then read the position back and
confirm the fill. On rejection or partial fill, stop
and report; do not retry by changing inputs.

## Files
- `SKILL.md` — this workflow.
- `scripts/check.py` — checker, `--input` / `--output`.
- `reference/options-rules.md` — schema, formulas,
  weights, hard blockers, verdict bands.
- `examples/sample-hold.json` — invented BTC long call,
  in the money, 60 days left → **96/100 HOLD**.
- `examples/sample-manage.json` — invented ETH long call,
  out of the money, 12 days left → **64/100 MANAGE**.
- `examples/sample-close-now.json` — invented MOON lottery
  call, 1 day left, no bid → **0/100 CLOSE NOW**.
Each has its verified `sample-report-*.json`.

## Provenance
From real options practice: a long option can be right
on direction and still lose to theta and an IV crush;
breakeven, not the strike, is the number spot must
beat; a bid of 0 means the exit you assumed does not
exist; a naked short call's loss has no ceiling.
Closing early is cheap, expiry is final.
