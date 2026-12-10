# Options Position Checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py)
[![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/options-rules.md)

Check an options position before expiry eats it — moneyness, intrinsic vs extrinsic value, breakeven and the spot move still needed, theta bleed over your horizon, IV percentile, bid/ask spread, delta, max loss/profit, and early-assignment risk on short American options — scored 0 to 100, with a **HOLD**, **MANAGE**, or **CLOSE NOW** verdict.

No network calls. No API key. Python 3 standard library only.

## Quick start

```bash
python3 scripts/check.py --input snapshot.json --output report.json
```

Example output:

```
MOON long call strike 150: 0/100 — CLOSE NOW
Moneyness -33.3%, breakeven 152.00 (needs +52.0%), PnL $-150.00, theta 1d $-40.00
HARD BLOCKER: Bid is 0 — there is no exit liquidity at any price right now.
-35 [expiry_otm_critical] Out of the money with 1 day(s) to expiry — needs a 33.3% move just to reach the strike.
```

## How it works

1. Gather position facts (call/put, long/short, strike, spot, entry/current premium, contracts, days to expiry, horizon, expected spot move, equity, and optionally multiplier, IV, IV percentile, theta, delta, bid/ask, American style, event flag, collateral) into one JSON snapshot — see `reference/options-rules.md`.
2. Run `scripts/check.py`; it computes moneyness, intrinsic/extrinsic value, breakeven, required move, PnL, max loss/profit, theta over the horizon, and expiry PnL at your expected spot, scores the position, and writes a JSON report.
3. Read the verdict before acting: **HOLD** (90–100), **MANAGE** (60–89 — trim, roll, or hedge), or **CLOSE NOW** (0–59, or any hard blocker).

Hard blockers — any one ends the check at CLOSE NOW:
- At/past expiry
- Maximum loss exceeds account equity
- Naked short call (collateral below underlying notional)
- Long option with bid 0 (no exit liquidity) or premium 0 with time remaining

Deductions — score starts at 100:

| Deduction | Flag |
| --- | --- |
| −35 / −20 / −10 | Long, out of the money, ≤2 / ≤7 / ≤14 days to expiry |
| −25 / −10 / −5 | Spot must move >10% / >5% / >2% just to break even |
| −8 | >80% of premium is extrinsic value with ≤14 days left |
| −20 / −8 / −4 | Theta over horizon >25% / >10% / >5% of position value |
| −15 / −5 | Bid/ask spread >20% / >10% of mid |
| −15 / −5 | Long with IV percentile ≥90 / ≥75 (short: −10 if ≤10) |
| −20 / −10 / −5 | Capital at risk >10% / >5% / >2% of equity |
| −15 / −8 | Long \|delta\| <0.10 / <0.20 (short deep ITM: −15 if >0.80) |
| −20 | Short American ITM with little extrinsic value (early assignment) |
| −10 | Expected move held to expiry still loses money |
| −5 | Known event before expiry with elevated IV (crush risk) |

## Examples

- `examples/sample-hold.json` — BTC long call, in the money, 60 days left → **96/100, HOLD**.
- `examples/sample-manage.json` — ETH long call, out of the money, 12 days left, theta eating 25% of value over 5 days → **64/100, MANAGE**.
- `examples/sample-close-now.json` — MOON lottery call, 1 day left, needs +52% to break even, no bid → **0/100, CLOSE NOW**.

Each example's verified report is `examples/sample-report-*.json`. Sample data is invented, not a real position.

## License

MIT — see [LICENSE](LICENSE).
