# Options position rules

## Snapshot schema

Required: `underlying` (string), `option_type`
(`call`|`put`), `side` (`long`|`short`), `strike`,
`spot`, `entry_premium`, `current_premium` (per
contract, same currency units as strike/spot),
`contracts`, `days_to_expiry`, `horizon_days` (how
long you plan to keep holding), `expected_spot_change_pct`
(signed, e.g. `5` = spot rises 5%), `account_equity_usd`.

Optional: `multiplier` (default 1; use 100 for standard
equity contracts), `implied_volatility_pct`,
`iv_percentile` (0–100 vs the option's own history),
`theta_per_contract_per_day` (signed as quoted: negative
for a typical long), `delta` (signed), `bid`, `ask`,
`american_style` (bool), `event_before_expiry` (bool),
`collateral_usd` (for short positions).

Missing optional facts score no deduction and are
listed under `unknown_facts`. Never invent a premium,
Greek, or IV; read them from the venue.

## Formulas

- Intrinsic (call) = max(spot − strike, 0);
  intrinsic (put) = max(strike − spot, 0).
- Extrinsic = current premium − intrinsic. This is the
  time/IV value that decays to zero at expiry.
- Moneyness %: call = spot/strike − 1; put =
  strike/spot − 1. Positive = in the money.
- Breakeven at expiry: call = strike + entry premium;
  put = strike − entry premium. Required move is the
  favourable spot move still needed to reach it.
- Current PnL: long = (current − entry) × contracts ×
  multiplier; short is the mirror.
- Max loss: long = entry premium × units; short put =
  (strike − entry) × units; short call = unlimited
  (reported as null). Max profit mirrors this.
- Theta over horizon: quoted theta × units × horizon
  days. Without a quoted theta, a labelled linear
  estimate decays extrinsic value evenly to expiry —
  real decay accelerates near expiry, so treat the
  estimate as a floor, not a model price.
- Expiry PnL at expected spot uses intrinsic value at
  spot × (1 + expected change) only; it ignores any
  extrinsic value remaining if you exit before expiry.
- Spread % = (ask − bid) / mid × 100.

## Hard blockers (any one → CLOSE NOW)

- `days_to_expiry <= 0`.
- Maximum loss exceeds account equity.
- Short call with collateral below spot × units
  (naked; theoretically unlimited loss).
- Long option with bid 0, or current premium 0 while
  time remains.

## Deductions

Score starts at 100; see the table in `README.md`.
Thresholds are deliberately plain: a long option that
needs a double-digit spot move to break even, bleeds
a quarter of its value in theta over the horizon, or
was bought at the 90th IV percentile is a position to
manage or close, not to hope on.

## Verdict bands

- 90–100 **HOLD** — time, room, and an exit all exist.
- 60–89 **MANAGE** — trim, roll out/up, or hedge; do
  not simply wait.
- 0–59 or any hard blocker **CLOSE NOW** — close (or
  cover, if short) before anything else.

## Limits

One contract series at a time; spreads/condors must be
checked leg by leg and as a whole by the agent. No
pricing model, no Greeks computed, no network. Fees,
funding of collateral, taxes, and venue exercise/
settlement rules are not modelled — confirm them on
the venue before acting.
