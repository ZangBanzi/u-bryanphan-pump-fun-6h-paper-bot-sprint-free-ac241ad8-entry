"""Pump.fun 6H Paper Bot Sprint entry: momentum entries, disciplined exits.

Built on the house Python SDK (vendor/makefun_bot.py, copied from the kit's
sdk/python/). The bot trades the replay with 10 SOL of paper money.

Entry (all conditions, evaluated per batch on curves we do not hold):
  - the coin is young but past its first seconds: created 30..30000 slots ago;
  - it has real liquidity: 5..70 SOL of real quote reserves (past the noise,
    short of graduation);
  - it is actually traded: at least 15 trades on the curve;
  - it has momentum: the current price (virtual quote / virtual token) is at
    least 25% above the first price we sampled and above its last 3 samples'
    average — we buy strength that is still rising, not a first spike.
Stake is 0.25 SOL, capped by the harness size cap and free cash; at most one
buy per mint ever, so the book keeps rotating into fresh coins (the sprint's
guardrails ask for at least 20 distinct mints traded).

Exits (positions we hold):
  - take half off at 2x the entry price;
  - trailing stop: sell everything at 25% under the peak price since entry;
  - hard stop: sell everything at 30% under the entry price;
  - time stop: sell everything after 20000 slots if it never reached 1.5x.
A completed curve is closed by the harness itself.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402

# Strategy constants, tuned against the kit's synthetic-session smoke
# run: the stake is small enough to rotate across twenty-plus mints in
# six hours, while the reserve and trade-count floors keep the bot out
# of curves that only look alive for a few slots.
SOL = makefun_bot.LAMPORTS_PER_SOL
STAKE_LAMPORTS = SOL // 4                    # 0.25 SOL
MIN_BUY_LAMPORTS = SOL // 100                # 0.01 SOL (guardrail round-trip floor)
MAX_SLIPPAGE_BPS = 10_000
MIN_AGE_SLOTS = 30
MAX_AGE_SLOTS = 30_000
MIN_REAL_QUOTE = 5 * SOL
MAX_REAL_QUOTE = 70 * SOL
MIN_TRADES = 15
MIN_RUNUP = 1.25
TIME_STOP_SLOTS = 20_000

# Per-mint bookkeeping. "first" and "samples" feed the momentum test,
# "peak" feeds the trailing stop, and "halved" remembers that the 2x
# take-profit already fired so it cannot fire twice on one position.
# mint -> {"first": float, "samples": [float], "entry": float|None,
#          "peak": float, "entry_slot": int, "halved": bool}
track = {}
bought_once = set()


def price_of(curve):
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def on_batch(state, batch):
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    slots = caps["max_open_positions"] - state.committed_position_count()
    orders = []
    slot = batch["slot"]

    def room(amount):
        return len(orders) < caps["max_orders_per_batch"] and free >= amount + tx

    # --- exits first: freeing a slot and cash serves the whole book ---
    for mint, holding in list(state.positions.items()):
        info = track.get(mint)
        curve = state.curves.get(mint)
        if info is None or curve is None or curve.complete:
            continue
        p = price_of(curve)
        if p <= 0:
            continue
        info["peak"] = max(info["peak"], p)
        entry = info["entry"] or p
        sell_all = (
            p <= info["peak"] * 0.75
            or p <= entry * 0.70
            or (slot - info["entry_slot"] > TIME_STOP_SLOTS and info["peak"] < entry * 1.5)
        )
        if sell_all and room(0):
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            free -= tx
            info["entry"] = None
        elif not info["halved"] and p >= entry * 2.0 and room(0):
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount // 2,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            free -= tx
            info["halved"] = True

    # --- entries ---
    for e in batch["events"]:
        mint = e["mint"]
        curve = state.curves.get(mint)
        if curve is None:
            continue
        p = price_of(curve)
        if p <= 0:
            continue
        info = track.setdefault(mint, {"first": p, "samples": [], "entry": None,
                                       "peak": 0.0, "entry_slot": 0, "halved": False})
        info["samples"].append(p)
        if len(info["samples"]) > 6:
            info["samples"].pop(0)
        if mint in bought_once or mint in state.positions or curve.complete:
            continue
        age = slot - curve.created_slot
        if not (MIN_AGE_SLOTS <= age <= MAX_AGE_SLOTS):
            continue
        if not (MIN_REAL_QUOTE <= curve.real_quote_reserves <= MAX_REAL_QUOTE):
            continue
        if curve.trades < MIN_TRADES:
            continue
        if p < info["first"] * MIN_RUNUP:
            continue
        recent = info["samples"][-3:]
        if p < sum(recent) / len(recent):
            continue
        cap = state.max_buy_lamports(mint)
        amount = min(STAKE_LAMPORTS, cap)
        if amount < MIN_BUY_LAMPORTS or slots <= 0 or not room(amount):
            continue
        orders.append({"side": "buy", "mint": mint, "quote_lamports": amount,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
        free -= amount + tx
        slots -= 1
        bought_once.add(mint)
        info["entry"] = p
        info["peak"] = p
        info["entry_slot"] = slot
        info["halved"] = False

    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
