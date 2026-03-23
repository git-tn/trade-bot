"""
Hyperliquid data fetcher for funding rate contrarian strategy backtesting.

Fetches:
  - Funding rate history -> funding_rates.csv
  - OHLCV candle data   -> ohlcv.csv

Usage:
  pip install requests
  python fetch_data.py
"""

import csv
import os
import time
from datetime import datetime, timezone

import requests

API_URL = "https://api.hyperliquid.xyz/info"
COINS = ["BTC", "ETH", "SOL"]

# 2023-10-01 00:00:00 UTC in milliseconds
START_TIME_MS = int(datetime(2023, 10, 1, tzinfo=timezone.utc).timestamp() * 1000)

FUNDING_CSV = "funding_rates.csv"
OHLCV_CSV = "ohlcv.csv"

# Seconds to sleep between API requests to avoid rate limiting
REQUEST_SLEEP = 0.3
ONE_HOUR_MS = 3_600_000

FUNDING_FIELDNAMES = ["coin", "timestamp_ms", "datetime", "funding_rate_raw", "funding_rate_annualized"]
OHLCV_FIELDNAMES = ["coin", "timestamp_ms", "datetime", "open", "high", "low", "close", "volume"]


def post(body: dict) -> list:
    resp = requests.post(API_URL, json=body, timeout=30)
    resp.raise_for_status()
    return resp.json()


def ms_to_dt(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# Resume helpers: load already-saved timestamps so we can skip them
# ---------------------------------------------------------------------------

def load_existing_timestamps(filepath: str, coin: str, ts_col: str) -> set:
    """Return set of timestamp_ms (int) already saved for the given coin."""
    if not os.path.exists(filepath):
        return set()
    existing = set()
    with open(filepath, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["coin"] == coin:
                existing.add(int(row[ts_col]))
    return existing


def last_timestamp(filepath: str, coin: str, ts_col: str) -> int | None:
    """Return the largest timestamp_ms already saved for the given coin."""
    existing = load_existing_timestamps(filepath, coin, ts_col)
    return max(existing) if existing else None


# ---------------------------------------------------------------------------
# Funding rates
# ---------------------------------------------------------------------------

def fetch_funding_page(coin: str, start_ms: int) -> list:
    body = {"type": "fundingHistory", "coin": coin, "startTime": start_ms}
    return post(body)


def fetch_and_save_funding(coin: str, writer: csv.DictWriter, existing_ts: set):
    print(f"  [funding] {coin}: fetching from {ms_to_dt(START_TIME_MS)} ...")

    # Resume from the last saved timestamp + 1 ms to avoid re-fetching
    last_ts = max(existing_ts) if existing_ts else None
    start_ms = (last_ts + 1) if last_ts is not None else START_TIME_MS

    if last_ts is not None:
        print(f"  [funding] {coin}: resuming after {ms_to_dt(last_ts)}")

    total_new = 0
    while True:
        page = fetch_funding_page(coin, start_ms)
        if not page:
            break

        new_rows = []
        for entry in page:
            ts = int(entry["time"])
            if ts in existing_ts:
                continue
            rate_raw = float(entry["fundingRate"])
            new_rows.append({
                "coin": coin,
                "timestamp_ms": ts,
                "datetime": ms_to_dt(ts),
                "funding_rate_raw": rate_raw,
                "funding_rate_annualized": round(rate_raw * 100 * 8760, 6),
            })
            existing_ts.add(ts)

        for row in new_rows:
            writer.writerow(row)
        total_new += len(new_rows)

        # Advance cursor: last timestamp in this page + 1 ms
        last_in_page = int(page[-1]["time"])
        if len(page) < 500:
            # Fewer than max records returned -> no more pages
            break
        start_ms = last_in_page + 1
        time.sleep(REQUEST_SLEEP)

    print(f"  [funding] {coin}: {total_new} new records saved")


# ---------------------------------------------------------------------------
# OHLCV candles
# ---------------------------------------------------------------------------

OHLCV_PAGE_SIZE = 500  # assumed max candles per API request


def fetch_candle_page(coin: str, start_ms: int, end_ms: int) -> list:
    body = {
        "type": "candleSnapshot",
        "req": {
            "coin": coin,
            "interval": "1h",
            "startTime": start_ms,
            "endTime": end_ms,
        },
    }
    return post(body)


def fetch_and_save_ohlcv(coin: str, writer: csv.DictWriter, existing_ts: set):
    now_ms = int(datetime.now(tz=timezone.utc).timestamp() * 1000)
    print(f"  [ohlcv]   {coin}: fetching from {ms_to_dt(START_TIME_MS)} to {ms_to_dt(now_ms)} ...")

    last_ts = max(existing_ts) if existing_ts else None
    start_ms = (last_ts + ONE_HOUR_MS) if last_ts is not None else START_TIME_MS

    if last_ts is not None:
        print(f"  [ohlcv]   {coin}: resuming after {ms_to_dt(last_ts)}")

    total_new = 0
    while start_ms < now_ms:
        # Request from start_ms to now; API caps the response at OHLCV_PAGE_SIZE candles
        page = fetch_candle_page(coin, start_ms, now_ms)
        if not page:
            break

        new_rows = []
        for c in page:
            ts = int(c["t"])
            if ts in existing_ts:
                continue
            new_rows.append({
                "coin": coin,
                "timestamp_ms": ts,
                "datetime": ms_to_dt(ts),
                "open": c["o"],
                "high": c["h"],
                "low": c["l"],
                "close": c["c"],
                "volume": c["v"],
            })
            existing_ts.add(ts)

        for row in new_rows:
            writer.writerow(row)
        total_new += len(new_rows)

        last_in_page = int(page[-1]["t"])
        if len(page) < OHLCV_PAGE_SIZE:
            # Fewer than max returned → no more pages
            break
        # Advance to the next hour after the last returned candle
        start_ms = last_in_page + ONE_HOUR_MS
        time.sleep(REQUEST_SLEEP)

    print(f"  [ohlcv]   {coin}: {total_new} new records saved")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def open_csv_append(filepath: str, fieldnames: list):
    """Open CSV in append mode, writing header only when file is new/empty."""
    write_header = not os.path.exists(filepath) or os.path.getsize(filepath) == 0
    f = open(filepath, "a", newline="")
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    if write_header:
        writer.writeheader()
    return f, writer


def main():
    print("=== Hyperliquid Data Fetcher ===")
    print(f"Coins : {COINS}")
    print(f"Start : {ms_to_dt(START_TIME_MS)}")
    print()

    # --- Funding rates ---
    print("[1/2] Fetching funding rates ...")
    f_fund, writer_fund = open_csv_append(FUNDING_CSV, FUNDING_FIELDNAMES)
    try:
        for coin in COINS:
            existing = load_existing_timestamps(FUNDING_CSV, coin, "timestamp_ms")
            fetch_and_save_funding(coin, writer_fund, existing)
            f_fund.flush()
    finally:
        f_fund.close()
    print(f"Saved -> {FUNDING_CSV}\n")

    # --- OHLCV ---
    print("[2/2] Fetching OHLCV candles ...")
    f_ohlcv, writer_ohlcv = open_csv_append(OHLCV_CSV, OHLCV_FIELDNAMES)
    try:
        for coin in COINS:
            existing = load_existing_timestamps(OHLCV_CSV, coin, "timestamp_ms")
            fetch_and_save_ohlcv(coin, writer_ohlcv, existing)
            f_ohlcv.flush()
    finally:
        f_ohlcv.close()
    print(f"Saved -> {OHLCV_CSV}\n")

    print("Done.")


if __name__ == "__main__":
    main()
