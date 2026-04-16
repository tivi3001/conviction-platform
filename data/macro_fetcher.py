"""Fetches macro market data via yfinance for the daily report."""

import concurrent.futures
from datetime import datetime, timedelta
from typing import Dict, Optional

import yfinance as yf

# ── Macro universe ──────────────────────────────────────────────────────────
MACRO_TICKERS: Dict[str, Dict[str, str]] = {
    "commodities": {
        "GLD":  "Gold",
        "SLV":  "Silver",
        "USO":  "Crude Oil",
        "PDBC": "Commodities Broad",
    },
    "currencies": {
        "EURUSD=X":  "EUR/USD",
        "GBPUSD=X":  "GBP/USD",
        "JPY=X":     "USD/JPY",
        "DX-Y.NYB":  "US Dollar Index",
    },
    "bonds": {
        "^TNX": "10-Yr Yield",
        "^TYX": "30-Yr Yield",
        "TLT":  "20+ Yr Treasury ETF",
        "SHY":  "1-3 Yr Treasury ETF",
    },
    "equities": {
        "^GSPC": "S&P 500",
        "^NDX":  "Nasdaq 100",
        "^DJIA": "Dow Jones",
        "^VIX":  "VIX (Fear Index)",
    },
}

_ALL_TICKERS = {
    ticker: label
    for category in MACRO_TICKERS.values()
    for ticker, label in category.items()
}


def _safe_pct(series, periods: int) -> Optional[float]:
    """Percentage change over N periods, or None on failure."""
    try:
        if len(series) < periods + 1:
            return None
        old = float(series.iloc[-(periods + 1)])
        new = float(series.iloc[-1])
        if old == 0:
            return None
        return round((new - old) / old * 100, 2)
    except Exception:
        return None


def _fetch_one(ticker: str, label: str) -> Dict:
    """Fetch 35-day history for a single ticker and compute change metrics."""
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="35d")

        if hist.empty:
            return {"ticker": ticker, "label": label, "error": "no data"}

        close = hist["Close"]
        price = round(float(close.iloc[-1]), 4)

        return {
            "ticker": ticker,
            "label": label,
            "price": price,
            "pct_1d":  _safe_pct(close, 1),
            "pct_5d":  _safe_pct(close, 5),
            "pct_30d": _safe_pct(close, 30),
        }
    except Exception as e:
        return {"ticker": ticker, "label": label, "error": str(e)}


def fetch_macro_data() -> Dict[str, Dict[str, Dict]]:
    """
    Fetch all macro tickers in parallel.

    Returns a nested dict keyed by category → ticker → metric dict:
        {
          "commodities": {
            "GLD": {"ticker": "GLD", "label": "Gold", "price": 2350.1,
                    "pct_1d": 0.3, "pct_5d": -0.8, "pct_30d": 2.1},
            ...
          },
          ...
        }
    """
    flat_items = list(_ALL_TICKERS.items())   # [(ticker, label), ...]

    results_flat: Dict[str, Dict] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_map = {
            executor.submit(_fetch_one, ticker, label): ticker
            for ticker, label in flat_items
        }
        for future in concurrent.futures.as_completed(future_map):
            ticker = future_map[future]
            results_flat[ticker] = future.result()

    # Re-nest by category
    nested: Dict[str, Dict[str, Dict]] = {}
    for category, tickers in MACRO_TICKERS.items():
        nested[category] = {
            ticker: results_flat[ticker]
            for ticker in tickers
        }

    return nested


def macro_summary_lines(macro_data: Dict[str, Dict[str, Dict]]) -> str:
    """
    Render macro_data as a compact plain-text block suitable for LLM prompts.

    Example output:
        COMMODITIES
          GLD  (Gold)              $2350.10   1d:+0.3%  5d:-0.8%  30d:+2.1%
          ...
    """
    lines = []
    for category, tickers in macro_data.items():
        lines.append(category.upper())
        for ticker, d in tickers.items():
            if "error" in d:
                lines.append(f"  {ticker:<12} ERROR: {d['error']}")
                continue
            price  = f"${d['price']:.4g}"
            d1     = f"{d['pct_1d']:+.2f}%" if d["pct_1d"] is not None else "N/A"
            d5     = f"{d['pct_5d']:+.2f}%" if d["pct_5d"] is not None else "N/A"
            d30    = f"{d['pct_30d']:+.2f}%" if d["pct_30d"] is not None else "N/A"
            label  = d["label"]
            lines.append(
                f"  {ticker:<12} ({label:<22}) {price:<12} 1d:{d1:<8} 5d:{d5:<8} 30d:{d30}"
            )
        lines.append("")
    return "\n".join(lines)
