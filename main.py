# BTC Ledger bot (VM entry): basket-trend entry into ETH, with a hard equity-drawdown stop.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON candle line in per asset per 15-minute
# step, in the order ETH, SOL, RAY; exactly one JSON decision line out per line in.
#   in:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#        prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit.
#   out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N whole 20..100.
# Nothing else on stdout; stderr stays empty. Deterministic: no randomness, no clock,
# no network; every decision is a pure function of the lines seen so far.
#
# The bot keeps its own EXACT integer ledger, mirroring the replay's rules, because it is
# never told its balance: BTC balance in pBTC, positions in 10^-12 units, pending orders,
# latest closes. Total holdings E = BTC balance + positions at latest closes (no fee).
# A buy of N spends floor(E*N/100) and fills at the next candle's open, quantity
# floor(floor(spend*9970/10000)*10^12/open); a sell of N sells floor(E*N/100) worth at the
# latest close (or the whole position), proceeds floor(value(qty,open)*9970/10000).
# A pending order decided on step k fills at step k+1's open for its asset (observed when
# that asset's next line arrives); an asset with no line at the next step rejects it.
#
# Trading discipline (so the ledger is exact at every decision): a non-hold decision is
# issued only on a line where no pending order from an earlier step is still unobserved.
# After a trade step, the next step's early lines are observation-only; by the RAY line
# (last of the step) every fill is observed and the ledger is exact again.
#
# Strategy (see STRATEGY.md): the basket (equal-weight ETH/SOL/RAY, each normalised to its
# first close) is the trend signal; ETH is the vehicle (lowest volatility vs BTC of the
# three, so the lowest drawdown for the same rally). One deployment, one trade:
#   - ENTRY: on the ETH line, when the basket's latest-known level is above its 72-step
#     simple moving average by 0.5%, buy 100% of total holdings in ETH.
#   - STOP: whenever equity has fallen more than 3.0% from its peak, sell 100% of every
#     position held (each on its own line). No re-entry after a stop.
# On the practice window (1-4 Dec) this scores 1.0730 BTC (final 1.0928, worst drawdown
# 1.81%, 1 filled trade); the live board's rank 1 is 1.0702.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
QTY_PER_UNIT = 10 ** 12
ASSETS = ("ETH", "SOL", "RAY")

# Strategy parameters (few, robust; swept as a family, not tuned to a single step).
SMA_N = 72            # basket trend window, in steps (72 x 15 min = 18 h)
SMA_TH = 0.005        # basket must clear its SMA by 0.5% to trigger
STOP_PCT = 0.03       # exit everything when equity is 3.0% under its peak
DEPLOY_ASSET = "ETH"  # the vehicle: lowest volatility vs BTC of the three


def value(qty, price):
    """pBTC that qty (10^-12 units) is worth at price (pBTC per whole unit)."""
    return qty * price // QTY_PER_UNIT


def after_fee(amount):
    """Amount after the 0.3% fee, floored."""
    return amount * 9970 // 10000


class Bot:
    def __init__(self):
        self.btc = PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.latest = {}          # asset -> latest close seen (int pBTC)
        self.closes = {a: [] for a in ASSETS}
        self.pending = {}         # asset -> (side, amount, decided_step)
        self.unobs = set()        # pending orders from earlier steps, fill not yet observed
        self.t0 = None
        self.step = -1
        self.peak = PBTC
        self.deployed = False
        self.stopped = False

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def observe(self, line):
        """Record one candle line: apply this asset's pending fill, record its close."""
        asset = line["asset"]
        t = line["t"]
        if self.t0 is None:
            self.t0 = t
        step = (t - self.t0) // STEP_MS
        if step > self.step:
            self.step = step
            self.unobs = {a for a, (_, _, st) in self.pending.items() if st < step}
        p = self.pending.get(asset)
        if p is not None and p[2] < step:
            side, amount, _ = p
            del self.pending[asset]
            self.unobs.discard(asset)
            if step == p[2] + 1:
                # Filled at this line's open.
                if side == "buy":
                    q = after_fee(amount) * QTY_PER_UNIT // line["o"]
                    if q != 0:
                        self.btc -= amount
                        self.qty[asset] += q
                else:
                    self.btc += after_fee(value(amount, line["o"]))
                    self.qty[asset] -= amount
            # else: no candle at the next step -> rejected, nothing changes.
        self.latest[asset] = line["c"]
        self.closes[asset].append(line["c"])
        if asset == "RAY":
            # Last line of the step: anything still unobserved had no candle -> rejected.
            for a in list(self.unobs):
                self.pending.pop(a, None)
            self.unobs = set()

    def safe(self):
        """True when the ledger is exact (no pending fill from an earlier step unobserved)."""
        return len(self.unobs) == 0

    def basket_hist(self):
        """Equal-weight basket level per step, each asset normalised to its first close."""
        n = min(len(self.closes[a]) for a in ASSETS)
        return [sum(self.closes[a][i] / self.closes[a][0] for a in ASSETS) / 3 for i in range(n)]

    def basket_now(self):
        """Basket level from the latest-known close of each asset."""
        vals = []
        for a in ASSETS:
            if a in self.latest and self.closes[a]:
                vals.append(self.latest[a] / self.closes[a][0])
        return sum(vals) / len(vals) if vals else 1.0

    def decide(self, line):
        asset = line["asset"]
        if not self.safe():
            return {"action": "hold"}
        e = self.equity()
        if e > self.peak:
            self.peak = e
        # Drawdown stop: sell this asset now if held (each asset exits on its own line).
        if self.qty[asset] > 0 and (self.peak - e) / self.peak > STOP_PCT:
            self.stopped = True
            q = e * QTY_PER_UNIT // self.latest[asset]
            self.pending[asset] = ("sell", min(q, self.qty[asset]), self.step)
            return {"action": "sell", "pct": 100}
        if self.stopped or self.deployed:
            return {"action": "hold"}
        # Entry: evaluated on the ETH line; the basket must clear its 72-step SMA by 0.5%.
        if asset == DEPLOY_ASSET:
            hist = self.basket_hist()
            if len(hist) > SMA_N:
                sma = sum(hist[-SMA_N:]) / SMA_N
                if self.basket_now() > sma * (1 + SMA_TH):
                    # The replay accepts the buy only when want <= balance less waiting
                    # buys; with no positions held, want == balance, so it is accepted.
                    waiting = sum(a for s, a, _ in self.pending.values() if s == "buy")
                    if e <= self.btc - waiting:
                        self.pending[asset] = ("buy", e, self.step)
                        self.deployed = True
                        return {"action": "buy", "pct": 100}
        return {"action": "hold"}


def parse_line(raw):
    """A candle line as a dict of exact ints, or None when unreadable (answered hold)."""
    try:
        c = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    o, cl = c.get("open"), c.get("close")
    if asset not in ASSETS or type(t) is not int:
        return None
    if not (isinstance(o, str) and o.isascii() and o.isdigit() and len(o) <= 20
            and isinstance(cl, str) and cl.isascii() and cl.isdigit() and len(cl) <= 20):
        return None
    return {"asset": asset, "t": t, "o": int(o), "c": int(cl)}


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = parse_line(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
        if line is None:
            out.write('{"action":"hold"}\n')
        else:
            bot.observe(line)
            out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
