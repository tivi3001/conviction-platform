"""
Portfolio Analyst Agent  (claude-sonnet-4-6)

Scores each current holding with the existing conviction engines,
computes live P&L, and asks Claude to write a narrative summary
of the portfolio's overall health.
"""

import concurrent.futures
import json
import os
import sys
from typing import Dict, List

import anthropic

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.holdings_reader import Holding
from data.yahoo_fetcher import YahooFinanceFetcher
from engines.valuation_engine import ValuationEngine
from engines.growth_engine import GrowthEngine
from engines.sentiment_engine import SentimentEngine
from engines.confluence_engine import ConfluenceEngine

_fetcher = YahooFinanceFetcher()
_valuation = ValuationEngine()
_growth = GrowthEngine()
_sentiment = SentimentEngine()
_confluence = ConfluenceEngine()


def _score_holding(holding: Holding) -> Dict:
    """Run conviction scoring for one holding and attach P&L data."""
    symbol = holding.symbol
    try:
        val = _valuation.analyze_stock(symbol)
        gro = _growth.analyze_stock(symbol)
        sen = _sentiment.analyze_stock(symbol)
        con = _confluence.calculate_conviction(val, gro, sen)

        current_price = _fetcher.fetch_current_price(symbol) or holding.avg_cost
        market_value = current_price * holding.shares
        cost_basis = holding.avg_cost * holding.shares
        pnl_pct = round((current_price - holding.avg_cost) / holding.avg_cost * 100, 2)
        pnl_abs = round(market_value - cost_basis, 2)

        return {
            "symbol": symbol,
            "shares": holding.shares,
            "avg_cost": holding.avg_cost,
            "current_price": round(current_price, 2),
            "market_value": round(market_value, 2),
            "pnl_pct": pnl_pct,
            "pnl_abs": pnl_abs,
            "date_added": holding.date_added.strftime("%Y-%m-%d"),
            "conviction_score": round(con.conviction_score, 1),
            "conviction_level": con.conviction_level.value,
            "valuation_score": round(val.valuation_score, 1),
            "growth_score": round(gro.growth_score, 1),
            "sentiment_score": round(sen.sentiment_score, 1),
            "thesis": con.thesis,
            "what_could_break": con.what_could_break,
            "recommended_position_size": con.recommended_position_size,
        }
    except Exception as e:
        return {
            "symbol": symbol,
            "shares": holding.shares,
            "avg_cost": holding.avg_cost,
            "error": str(e),
        }


def analyse_portfolio(holdings: List[Holding]) -> Dict:
    """
    Score all holdings in parallel, then ask Sonnet to write
    a brief narrative of the portfolio's overall health.

    Returns:
        {
          "positions": [ {...}, ... ],
          "narrative": "...",
          "total_market_value": float,
          "total_pnl_abs": float,
          "total_pnl_pct": float,
        }
    """
    # ── Score holdings in parallel ─────────────────────────────────────────
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futures = {ex.submit(_score_holding, h): h for h in holdings}
        positions = [f.result() for f in concurrent.futures.as_completed(futures)]

    positions.sort(key=lambda x: x.get("conviction_score", 0), reverse=True)

    total_market_value = sum(p.get("market_value", 0) for p in positions)
    total_cost = sum(
        p.get("avg_cost", 0) * p.get("shares", 0)
        for p in positions
        if "error" not in p
    )
    total_pnl_abs = round(total_market_value - total_cost, 2)
    total_pnl_pct = (
        round(total_pnl_abs / total_cost * 100, 2) if total_cost else 0.0
    )

    # ── Sonnet narrative ───────────────────────────────────────────────────
    client = anthropic.Anthropic()

    positions_json = json.dumps(
        [p for p in positions if "error" not in p], indent=2
    )

    prompt = f"""You are a portfolio analyst reviewing a private investor's current holdings.

Here are today's scored positions (conviction scored 0-100, higher = stronger buy signal):

{positions_json}

Portfolio summary:
- Total market value: ${total_market_value:,.2f}
- Total P&L: ${total_pnl_abs:,.2f} ({total_pnl_pct:+.2f}%)

Write a concise (3-5 sentence) narrative that covers:
1. Overall portfolio health (conviction levels, diversification)
2. Any positions that are flashing warning signs (low conviction, large losses)
3. Any positions that look particularly strong right now
4. One specific action the investor should consider today

Be direct and specific. Do not add headers or bullet points — plain prose only."""

    with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=512,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        narrative = stream.get_final_message().content[0].text

    return {
        "positions": positions,
        "narrative": narrative,
        "total_market_value": total_market_value,
        "total_pnl_abs": total_pnl_abs,
        "total_pnl_pct": total_pnl_pct,
    }
