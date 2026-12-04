# STRATEGY.md — BTC Ledger (VM entry)

## What the bot does

One deployment, one trade. It watches the whole basket for a trend, buys ETH with
everything when the trend confirms, holds to the end, and cuts everything if the
equity drawdown gets too deep.

- **Signal (the basket):** each asset's BTC price is normalised to its first close;
  the basket is the equal-weight average of the three. The entry trigger is the
  basket's latest-known level above its 72-step (18-hour) simple moving average by
  0.5%. The basket — not any single asset — decides *when* to enter, so one asset's
  noise cannot trigger a buy.
- **Vehicle (ETH):** the 100% deployment goes into ETH alone. On the practice
  window ETH is the least volatile asset vs BTC (15-min log-return sd 31bp, vs SOL
  37bp and RAY 46bp) while rallying as much as the others (+9.5% on day 3, vs SOL
  +9.4% and RAY +11.7%). Lowest volatility for the same rally means the lowest
  drawdown — and the score is final BTC times (1 − worst drawdown), so drawdown is
  half the score. The three assets move together (one synchronous day-3 rally), so
  rotating between them adds drawdown without adding return.
- **Stop (the governor):** whenever total equity falls more than 3.0% below its
  peak, the bot sells 100% of every position it holds (each asset on its own line)
  and never re-enters. The stop never fires on the practice window (worst drawdown
  1.81%); it is insurance for the unseen final window if a rally reverses.
- **Size:** 100% of total holdings, one buy. The 0.3% fee punishes frequent trading
  (the kit's momentum baseline makes 440 trades and scores 0.621); the leaders on
  the live board make only 2–5 trades.

## What was tested and rejected (same replay, exact integer engine)

- **Equal basket (33/33/33):** 1.055 — SOL/RAY chop drags the drawdown to 2.45%.
- **Volatility-weighted basket:** 1.058 — still carries too much SOL/RAY.
- **Top-1 / top-2 by 24-step momentum:** top-2 blew up to 0.933 — it picked
  SOL+RAY on a chop blip, the drawdown stop fired, and it sold at a loss. Short
  momentum chases the choppiest assets.
- **Breakout above the 48-step high:** 1.036 — fires at step 230, after most of
  the rally is over.
- **Loose triggers (SMA-48/72/96, thresholds 0.2–1.0%):** the whole family scores
  1.063–1.074; the chosen point (SMA-72, 0.5%) sits in the middle of the cluster,
  not at its max. Entry timing barely matters for ETH — buying it at any step of
  the practice window scores 1.062–1.074 — so the parameters are not tuned to one
  lucky step.
- **Split halves:** first half (flat days 1–2) 0.991 — that is the 0.6% round-trip
  fee and nothing else; the position is flat there, the rule bleeds nothing to bad
  calls. Second half (the rally) 1.063 — the rally is captured. The rule wins the
  half that has a move and holds the half that does not.

## Practice-window result (1–4 Dec, 288 steps)

Score **1.0730 BTC** (final 1.0928 BTC, worst drawdown 1.81%, 1 filled trade —
buy ETH 100% at step 77). Live board at build time: rank 1 "Dip-Buy Basket Bot"
1.0702, rank 2 "Slow SMA-192 Trend Bot" 1.0641, rank 3 "Trend Ledger Bot" 1.0615.
This entry leads rank 1 by 0.0028 on the practice window.

## Ledger (how the bot knows its balance)

The replay never tells the bot its balance. The bot maintains its own exact integer
ledger — BTC balance in pBTC, positions in 10^-12 units, pending orders, latest
closes — and recomputes total holdings E = balance + positions at latest closes
before every decision, using the replay's exact floor rules. A pending order
decided on step k fills at step k+1's open (observed when that asset's next line
arrives); an asset with no line at the next step rejects it. A non-hold decision
is issued only on a line where no pending fill from an earlier step is still
unobserved, so the ledger is exact at every decision (verified: zero mismatches
against the replay engine on every line of the practice window).

## Risks

- Single-asset bet: if the final window's rally is Solana-specific (SOL/RAY surge
  while ETH lags), ETH-only captures less than a basket. Accepted: the three assets
  are highly correlated, and ETH's drawdown advantage is structural (deepest
  liquidity), not a one-window artefact.
- The entry fires during a flat stretch (it did, at step 77, before the day-3
  rally). That is by design — ETH's chop costs almost nothing, and being in early
  means never missing the rally. The cost is the 0.6% round-trip fee if no rally
  comes.
- The stop is a one-way door: after it fires the bot sits in BTC. A whipsaw (dip
  past −3%, then a rally) would be missed. Accepted for simplicity and to avoid
  re-entry whipsaws; the final window is only three days.
