"""
Backtest: Funding rate contrarian strategy.

Strategy:
  - SHORT when annualized funding rate > +entry_threshold
  - LONG  when annualized funding rate < -entry_threshold
  - Exit  when funding rate normalizes below exit_threshold

PnL includes:
  - Price return (entry → exit)
  - Funding income/cost accumulated while position is open
  - Round-trip taker fees

Output (results/ directory):
  - backtest_summary.csv : metrics for each (coin, threshold) combination
  - trades.csv           : individual trade log

Usage:
  python backtest.py                     # sweep all thresholds, all coins
  python backtest.py --coin BTC          # single coin
  python backtest.py --threshold 100     # single threshold (annualized %)
  python backtest.py --coin ETH --threshold 50 --exit-threshold 10
"""

import argparse
import bisect
import csv
import os
import statistics

FUNDING_CSV = "funding_rates.csv"
OHLCV_CSV = "ohlcv.csv"
RESULTS_DIR = "results"

COINS = ["BTC", "ETH", "SOL"]

# Threshold sweep range (annualized %)
ENTRY_THRESHOLDS = [10, 20, 30, 50, 75, 100, 150, 200, 300]

# Default exit threshold: exit when FR falls below this level (annualized %)
# Using a buffer (not 0) to avoid whipsaw around zero
DEFAULT_EXIT_THRESHOLD = 10.0

# Hyperliquid taker fee per side: 0.035%
DEFAULT_FEE = 0.00035

ONE_HOUR_MS = 3_600_000


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_funding(coins: list) -> dict:
    """Returns {coin: sorted list of (timestamp_ms, fr_raw, fr_ann)}"""
    data = {c: {} for c in coins}
    with open(FUNDING_CSV, newline="") as f:
        for row in csv.DictReader(f):
            if row["coin"] in data:
                ts = int(row["timestamp_ms"])
                data[row["coin"]][ts] = {
                    "fr_raw": float(row["funding_rate_raw"]),
                    "fr_ann": float(row["funding_rate_annualized"]),
                }
    # Sort by timestamp
    return {c: dict(sorted(v.items())) for c, v in data.items()}


def load_ohlcv(coins: list) -> dict:
    """Returns {coin: {timestamp_ms: open_price}}"""
    data = {c: {} for c in coins}
    with open(OHLCV_CSV, newline="") as f:
        for row in csv.DictReader(f):
            if row["coin"] in data:
                data[row["coin"]][int(row["timestamp_ms"])] = float(row["open"])
    return data


def build_timeline(funding: dict, ohlcv: dict, coin: str) -> list:
    """
    Merge funding and OHLCV into a sorted list of bars.

    Timing convention:
      - Funding rate at timestamp T is observed at end of hour T.
      - We execute at the open of the first OHLCV candle strictly after T.
      - While in position, we collect funding income each bar.

    Uses bisect matching so minor timestamp offsets between the two
    datasets don't cause bars to be silently dropped.
    """
    fr_data = funding[coin]
    oc_data = ohlcv[coin]

    from datetime import datetime, timezone
    def _ms(t): return datetime.fromtimestamp(t/1000, tz=timezone.utc).strftime("%Y-%m-%d")

    ohlcv_ts = sorted(oc_data.keys())
    funding_ts_sorted = sorted(fr_data.keys())

    print(f"  Funding records: {len(fr_data)},  OHLCV records: {len(oc_data)}")
    if ohlcv_ts:
        print(f"  OHLCV range:   {_ms(ohlcv_ts[0])}  →  {_ms(ohlcv_ts[-1])}")
    if funding_ts_sorted:
        print(f"  Funding range: {_ms(funding_ts_sorted[0])}  →  {_ms(funding_ts_sorted[-1])}")

    bars = []
    skipped = 0
    for ts in sorted(fr_data.keys()):
        # Find first OHLCV candle strictly after this funding timestamp
        idx = bisect.bisect_right(ohlcv_ts, ts)
        if idx >= len(ohlcv_ts):
            continue
        exec_ts = ohlcv_ts[idx]
        # Guard against look-ahead: if the nearest OHLCV candle is more than
        # 4 hours away, the funding and OHLCV windows don't overlap — skip.
        if exec_ts - ts > 4 * ONE_HOUR_MS:
            skipped += 1
            continue
        bars.append({
            "ts": ts,
            "fr_raw": fr_data[ts]["fr_raw"],
            "fr_ann": fr_data[ts]["fr_ann"],
            "next_ts": exec_ts,
            "next_open": oc_data[exec_ts],
        })
    if skipped:
        print(f"  WARNING: {skipped} funding bars skipped — no OHLCV candle within 4h "
              f"(OHLCV history too short; delete {OHLCV_CSV} and re-run fetch_data.py)")
    return bars


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

def simulate(timeline: list, entry_thr: float, exit_thr: float, fee: float, coin: str) -> list:
    """
    Simulate trades on the timeline.

    Returns list of completed trade dicts.
    """
    trades = []
    pos = None  # open position

    for bar in timeline:
        fr_ann = bar["fr_ann"]
        fr_raw = bar["fr_raw"]

        if pos is None:
            # --- Check entry ---
            if fr_ann > entry_thr:
                pos = {
                    "coin": coin,
                    "direction": "short",
                    "entry_ts": bar["next_ts"],
                    "entry_price": bar["next_open"],
                    "entry_fr_ann": fr_ann,
                    "funding_pnl": 0.0,  # accumulated funding income (as fraction)
                    "hours_held": 0,
                }
            elif fr_ann < -entry_thr:
                pos = {
                    "coin": coin,
                    "direction": "long",
                    "entry_ts": bar["next_ts"],
                    "entry_price": bar["next_open"],
                    "entry_fr_ann": fr_ann,
                    "funding_pnl": 0.0,
                    "hours_held": 0,
                }
        else:
            # --- Accumulate funding while in position ---
            # We are holding through the current hour; collect its funding.
            if pos["direction"] == "short":
                # Shorts receive when FR > 0, pay when FR < 0
                pos["funding_pnl"] += fr_raw
            else:
                # Longs pay when FR > 0, receive when FR < 0
                pos["funding_pnl"] -= fr_raw
            pos["hours_held"] += 1

            # --- Check exit ---
            should_exit = False
            if pos["direction"] == "short" and fr_ann <= exit_thr:
                should_exit = True
            elif pos["direction"] == "long" and fr_ann >= -exit_thr:
                should_exit = True

            if should_exit:
                trades.append(_close(pos, bar["next_ts"], bar["next_open"], fee))
                pos = None

    # Force-close open position at end of data
    if pos is not None and timeline:
        last = timeline[-1]
        pos["hours_held"] += 1
        if pos["direction"] == "short":
            pos["funding_pnl"] += last["fr_raw"]
        else:
            pos["funding_pnl"] -= last["fr_raw"]
        trades.append(_close(pos, last["next_ts"], last["next_open"], fee, forced=True))

    return trades


def _close(pos: dict, exit_ts: int, exit_price: float, fee: float, forced: bool = False) -> dict:
    entry_price = pos["entry_price"]

    if pos["direction"] == "short":
        price_pnl = (entry_price - exit_price) / entry_price
    else:
        price_pnl = (exit_price - entry_price) / entry_price

    total_pnl = price_pnl + pos["funding_pnl"] - 2 * fee

    return {
        "coin": pos["coin"],
        "direction": pos["direction"],
        "entry_ts": pos["entry_ts"],
        "entry_price": round(entry_price, 4),
        "exit_ts": exit_ts,
        "exit_price": round(exit_price, 4),
        "hours_held": pos["hours_held"],
        "entry_fr_ann": round(pos["entry_fr_ann"], 4),
        "price_pnl_pct": round(price_pnl * 100, 4),
        "funding_pnl_pct": round(pos["funding_pnl"] * 100, 4),
        "total_pnl_pct": round(total_pnl * 100, 4),
        "forced_close": forced,
    }


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def calc_metrics(trades: list, entry_thr: float, exit_thr: float, coin: str) -> dict:
    base = {
        "coin": coin,
        "entry_threshold_pct": entry_thr,
        "exit_threshold_pct": exit_thr,
    }

    if not trades:
        return {**base, "num_trades": 0, "win_rate_pct": 0, "total_return_pct": 0,
                "avg_pnl_pct": 0, "avg_hold_hours": 0, "max_drawdown_pct": 0, "sharpe": 0}

    pnls = [t["total_pnl_pct"] for t in trades]
    wins = sum(1 for p in pnls if p > 0)
    total = sum(pnls)
    avg_pnl = total / len(pnls)
    avg_hold = sum(t["hours_held"] for t in trades) / len(trades)

    # Max drawdown (sum of sequential PnLs)
    cumul = 0.0
    peak = 0.0
    max_dd = 0.0
    for p in pnls:
        cumul += p
        if cumul > peak:
            peak = cumul
        dd = peak - cumul
        if dd > max_dd:
            max_dd = dd

    # Annualized Sharpe (per-trade)
    std = statistics.stdev(pnls) if len(pnls) > 1 else 0
    if std > 0 and avg_hold > 0:
        # Scale: each trade is ~avg_hold hours; trades per year ≈ 8760/avg_hold
        sharpe = avg_pnl / std * (8760 / avg_hold) ** 0.5
    else:
        sharpe = 0.0

    return {
        **base,
        "num_trades": len(trades),
        "win_rate_pct": round(wins / len(trades) * 100, 1),
        "total_return_pct": round(total, 2),
        "avg_pnl_pct": round(avg_pnl, 4),
        "avg_hold_hours": round(avg_hold, 1),
        "max_drawdown_pct": round(max_dd, 2),
        "sharpe": round(sharpe, 2),
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

TRADE_FIELDS = [
    "coin", "direction", "entry_ts", "entry_price", "exit_ts", "exit_price",
    "hours_held", "entry_fr_ann", "price_pnl_pct", "funding_pnl_pct",
    "total_pnl_pct", "forced_close",
]

SUMMARY_FIELDS = [
    "coin", "entry_threshold_pct", "exit_threshold_pct",
    "num_trades", "win_rate_pct", "total_return_pct",
    "avg_pnl_pct", "avg_hold_hours", "max_drawdown_pct", "sharpe",
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Funding rate contrarian backtest")
    parser.add_argument("--coins", nargs="+", default=COINS, metavar="COIN")
    parser.add_argument("--threshold", type=float, default=None,
                        help="Single entry threshold, annualized %% (default: sweep)")
    parser.add_argument("--exit-threshold", type=float, default=DEFAULT_EXIT_THRESHOLD,
                        help=f"Exit threshold, annualized %% (default: {DEFAULT_EXIT_THRESHOLD})")
    parser.add_argument("--fee", type=float, default=DEFAULT_FEE,
                        help=f"Taker fee per side (default: {DEFAULT_FEE})")
    args = parser.parse_args()

    thresholds = [args.threshold] if args.threshold is not None else ENTRY_THRESHOLDS

    os.makedirs(RESULTS_DIR, exist_ok=True)

    print("Loading data ...")
    funding = load_funding(args.coins)
    ohlcv = load_ohlcv(args.coins)

    all_trades = []
    all_metrics = []

    for coin in args.coins:
        timeline = build_timeline(funding, ohlcv, coin)
        print(f"\n{coin}: {len(timeline)} bars")
        print(f"  {'Thr%':>6} {'Trades':>7} {'Win%':>6} {'TotalRet%':>10} {'AvgHld(h)':>10} {'MaxDD%':>7} {'Sharpe':>7}")
        print(f"  {'-'*6} {'-'*7} {'-'*6} {'-'*10} {'-'*10} {'-'*7} {'-'*7}")

        for thr in thresholds:
            trades = simulate(timeline, thr, args.exit_threshold, args.fee, coin)
            m = calc_metrics(trades, thr, args.exit_threshold, coin)
            all_trades.extend(trades)
            all_metrics.append(m)

            print(
                f"  {thr:>5}% "
                f"{m['num_trades']:>7} "
                f"{m['win_rate_pct']:>5}% "
                f"{m['total_return_pct']:>9}% "
                f"{m['avg_hold_hours']:>9}h "
                f"{m['max_drawdown_pct']:>6}% "
                f"{m['sharpe']:>7}"
            )

    # Save trades (only for single-threshold run to keep file manageable)
    trades_path = os.path.join(RESULTS_DIR, "trades.csv")
    with open(trades_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=TRADE_FIELDS)
        w.writeheader()
        w.writerows(all_trades)

    # Save summary
    summary_path = os.path.join(RESULTS_DIR, "backtest_summary.csv")
    with open(summary_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
        w.writeheader()
        w.writerows(all_metrics)

    print(f"\nSaved: {trades_path}  ({len(all_trades)} trades)")
    print(f"Saved: {summary_path}")

    # Print best threshold per coin
    if len(thresholds) > 1:
        print("\n--- Best threshold by Sharpe ratio ---")
        for coin in args.coins:
            coin_metrics = [m for m in all_metrics if m["coin"] == coin and m["num_trades"] > 0]
            if coin_metrics:
                best = max(coin_metrics, key=lambda m: m["sharpe"])
                print(
                    f"  {coin}: threshold={best['entry_threshold_pct']}%  "
                    f"sharpe={best['sharpe']}  "
                    f"total_return={best['total_return_pct']}%  "
                    f"trades={best['num_trades']}"
                )


if __name__ == "__main__":
    main()
