"""
Macro Analyst Agent  (claude-opus-4-6 with adaptive thinking)

Receives structured macro market data and produces a four-section
narrative covering commodities, currencies, bonds, and equities.
Opus is used here because interpreting cross-asset macro conditions
is the most intellectually demanding step in the pipeline.
"""

import anthropic

from data.macro_fetcher import macro_summary_lines


SYSTEM_PROMPT = """You are a senior macro strategist at a multi-asset hedge fund.
Your job is to synthesise raw market data into clear, actionable intelligence
for a private investor who actively manages their own equity portfolio.

Rules:
- Be direct and opinionated — no "on the other hand" hedging without a conclusion
- Cite the specific data points (prices, % moves) that support your view
- Keep each section to 3-4 sentences
- End with a one-sentence overall regime verdict (risk-on / risk-off / transitional)
"""


def analyse_macro(macro_data: dict) -> dict:
    """
    Ask Opus to interpret the macro data across four categories.

    Returns:
        {
          "commodities": "...",
          "currencies": "...",
          "bonds": "...",
          "equities": "...",
          "regime_verdict": "...",
          "raw_data_summary": "...",
        }
    """
    data_block = macro_summary_lines(macro_data)

    prompt = f"""Here is today's macro market snapshot:

{data_block}

Write a four-section macro analysis. Use exactly these headers
(no extra text before the first header):

## Commodities
<your analysis>

## Currencies
<your analysis>

## Bonds
<your analysis>

## Equities
<your analysis>

## Regime Verdict
<one sentence>
"""

    client = anthropic.Anthropic()

    with client.messages.stream(
        model="claude-opus-4-6",
        max_tokens=1500,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        full_message = stream.get_final_message()

    # Extract text block (thinking blocks are separate)
    text = next(
        (b.text for b in full_message.content if b.type == "text"), ""
    )

    sections = _parse_sections(text)
    sections["raw_data_summary"] = data_block

    return sections


def _parse_sections(text: str) -> dict:
    """Split the markdown-headed response into individual section strings."""
    keys = ["commodities", "currencies", "bonds", "equities", "regime_verdict"]
    headers = {
        "## Commodities":     "commodities",
        "## Currencies":      "currencies",
        "## Bonds":           "bonds",
        "## Equities":        "equities",
        "## Regime Verdict":  "regime_verdict",
    }

    result = {k: "" for k in keys}
    current_key = None

    for line in text.splitlines():
        stripped = line.strip()
        if stripped in headers:
            current_key = headers[stripped]
        elif current_key:
            result[current_key] += line + "\n"

    # Strip leading/trailing whitespace from each section
    return {k: v.strip() for k, v in result.items()}
