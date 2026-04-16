"""
Candidate Screener Agent  (claude-sonnet-4-6)

No pre-defined watchlist. Sonnet proposes 5 new investment candidates
derived purely from:
  - The macro regime identified by the Macro Analyst
  - The current portfolio's composition (to favour diversification)
  - Its own market knowledge up to its training cutoff

The output is a structured JSON list so the HTML renderer can
display each candidate as a card with consistent fields.
"""

import json
from typing import Dict, List

import anthropic


SYSTEM_PROMPT = """You are a senior equity analyst at a long-only fund.
Your role is to identify high-conviction investment ideas that complement
an existing portfolio and align with the current macroeconomic regime.

You must respond with ONLY valid JSON — no preamble, no explanation, no markdown fences.
"""


def screen_candidates(
    portfolio_data: Dict,
    macro_analysis: Dict,
) -> List[Dict]:
    """
    Ask Sonnet to propose 5 new investment candidates.

    Args:
        portfolio_data: Output from portfolio_analyst.analyse_portfolio()
        macro_analysis: Output from macro_analyst.analyse_macro()

    Returns:
        List of 5 candidate dicts, each with:
          ticker, company_name, thesis (2-3 sentences),
          macro_tailwind, key_risk, suggested_position_pct,
          conviction_label (High / Medium / Speculative)
    """
    # Build context blocks
    held_symbols = [
        p["symbol"] for p in portfolio_data.get("positions", []) if "error" not in p
    ]
    held_str = ", ".join(held_symbols) if held_symbols else "none"

    regime = macro_analysis.get("regime_verdict", "unknown")
    commodities_view = macro_analysis.get("commodities", "")
    currencies_view = macro_analysis.get("currencies", "")
    bonds_view = macro_analysis.get("bonds", "")
    equities_view = macro_analysis.get("equities", "")

    prompt = f"""CURRENT PORTFOLIO (already held — do NOT recommend these):
{held_str}

MACRO REGIME:
{regime}

MACRO DETAIL:
Commodities: {commodities_view}
Currencies:  {currencies_view}
Bonds:       {bonds_view}
Equities:    {equities_view}

TASK:
Propose exactly 5 new investment candidates that:
1. Are NOT already in the portfolio above
2. Exploit the current macro regime and sector opportunities
3. Diversify away from the existing holdings where possible
4. Are publicly traded US equities (NYSE / NASDAQ)

Return a JSON array with exactly 5 objects. Each object must have:
- "ticker": string (exchange ticker symbol)
- "company_name": string
- "thesis": string (2-3 sentences on why to buy NOW)
- "macro_tailwind": string (one sentence linking this pick to the macro regime)
- "key_risk": string (the single most important risk to this thesis)
- "suggested_position_pct": number (suggested % of portfolio, 1-10)
- "conviction_label": string (one of: "High", "Medium", "Speculative")

Respond with ONLY the JSON array, nothing else."""

    client = anthropic.Anthropic()

    with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=1200,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        raw = stream.get_final_message().content[0].text.strip()

    # Strip accidental markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    candidates: List[Dict] = json.loads(raw)
    return candidates
