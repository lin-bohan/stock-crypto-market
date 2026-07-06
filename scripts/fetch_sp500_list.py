"""Fetch the current S&P 500 constituent list and write data/sp500.json.

Run this occasionally (not on every app start): the running app never
depends on this remote source being reachable.

    python scripts/fetch_sp500_list.py
"""

import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

CSV_URL = (
    "https://raw.githubusercontent.com/datasets/s-and-p-500-companies"
    "/master/data/constituents.csv"
)

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "sp500.json"

# Fallback list used only if the remote CSV is unreachable, so the output
# file is never left empty.
FALLBACK_TICKERS = [
    ("AAPL", "Apple Inc."),
    ("MSFT", "Microsoft Corporation"),
    ("NVDA", "NVIDIA Corporation"),
    ("GOOGL", "Alphabet Inc."),
    ("AMZN", "Amazon.com Inc."),
    ("META", "Meta Platforms Inc."),
    ("BRK.B", "Berkshire Hathaway Inc."),
    ("TSLA", "Tesla Inc."),
    ("AVGO", "Broadcom Inc."),
    ("LLY", "Eli Lilly and Company"),
    ("JPM", "JPMorgan Chase & Co."),
    ("V", "Visa Inc."),
    ("UNH", "UnitedHealth Group Incorporated"),
    ("XOM", "Exxon Mobil Corporation"),
    ("MA", "Mastercard Incorporated"),
    ("JNJ", "Johnson & Johnson"),
    ("PG", "Procter & Gamble Company"),
    ("HD", "Home Depot Inc."),
    ("COST", "Costco Wholesale Corporation"),
    ("MRK", "Merck & Co. Inc."),
]


def fetch_from_github() -> list[dict]:
    with urllib.request.urlopen(CSV_URL, timeout=15) as resp:
        text = resp.read().decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))
    tickers = []
    for row in reader:
        symbol = (row.get("Symbol") or "").strip()
        name = (row.get("Security") or "").strip()
        sector = (row.get("GICS Sector") or "").strip()
        if not symbol:
            continue
        tickers.append({"symbol": symbol, "name": name, "sector": sector})
    if not tickers:
        raise ValueError("Parsed zero tickers from remote CSV")
    return tickers


def main() -> None:
    try:
        tickers = fetch_from_github()
        source = "github"
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: failed to fetch remote S&P 500 list ({exc}); using fallback list", file=sys.stderr)
        tickers = [
            {"symbol": symbol, "name": name, "sector": ""}
            for symbol, name in FALLBACK_TICKERS
        ]
        source = "fallback"

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(tickers, indent=2), encoding="utf-8")
    print(f"Wrote {len(tickers)} tickers to {OUTPUT_PATH} (source: {source})")


if __name__ == "__main__":
    main()
