# btc-ledger-entry-vm

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Abkhas/btc-ledger-entry-vm/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Abkhas/btc-ledger-entry-vm/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for make.fun's `u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4` bounty ($50, top 3 paid). It starts with 1.0 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles.

## Strategy

Basket-trend entry: when the equal-weight ETH/SOL/RAY basket trades above its 72-step moving average by a clear margin, the bot buys 100% into ETH, the lowest-volatility vehicle, with a 3% equity-drawdown stop and no re-entry. Few trades, big size — the 0.3% fee kills frequent trading.

Practice window (1–4 Dec 2026, 288 candles): score **1.0730 BTC** (final 1.0928 BTC, worst drawdown 1.81%, 1 filled trade — buy ETH 100% at step 77). Deterministic: two runs give byte-identical decisions.

## Run it

```sh
python3 main.py
```

Reads one NDJSON candle per line on stdin (ETH, SOL, RAY per step, BTC-quoted prices) and writes exactly one JSON decision per line on stdout: `{"action":"hold"}` or `{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`. Python 3.13, standard library only. See `STRATEGY.md` for the full decision rules and ledger.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
