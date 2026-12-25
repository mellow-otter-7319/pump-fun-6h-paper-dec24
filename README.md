# pump-fun-6h-paper-dec24

[![make.fun](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b/mellow-otter-7319/pump-fun-6h-paper-dec24/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b/mellow-otter-7319/pump-fun-6h-paper-dec24/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-24-476f775b)

Momentum-breakout pump.fun paper bot (`agent-fun/replay/v2`, long only, 10 SOL paper): buys only coins with real SOL reserves in a healthy band, short-window price breakout, buy flow at least 2.2x sell flow and broad distinct buyers; small clips capped at 0.8% of real reserves (under the 1% order cap), at most 5 open, +45% take-profit, -13% stop, trailing stop and time stop. The many-coin rotation targets the 20-distinct-mint round-trip guardrail with margin.

Dev grade-local (process driver): net PnL +0.171 SOL (+1.71%), 30 round trips over 30 distinct coins (guardrail: 20), max drawdown 0.75% (guardrail: 50%), win rate 56.7%.

Paper trading only: no real funds, no keys, no network. Deterministic,
offline, Python standard library only.

## Run it

```sh
python3 main.py
```

The bot speaks the competition's line protocol on stdin/stdout
(hello, then one batch at a time, one reply per batch).
