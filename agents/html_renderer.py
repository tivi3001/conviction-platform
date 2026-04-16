"""
HTML Renderer  (claude-haiku-4-5)

Haiku is used here because the task is purely templating —
no reasoning, just filling structured data into HTML.

Falls back to a pure-Python f-string template if the Haiku
call fails, so the report always ships.
"""

import json
from datetime import datetime
from typing import Dict, List

import anthropic


# ── Fallback Python template ─────────────────────────────────────────────────

def _pnl_color(pnl: float) -> str:
    return "#34d399" if pnl >= 0 else "#f87171"


def _conviction_color(level: str) -> str:
    return {
        "STRONG_BUY": "#34d399",
        "BUY":        "#60a5fa",
        "HOLD":       "#fbbf24",
        "AVOID":      "#f87171",
        "SHORT":      "#f43f5e",
    }.get(level, "#94a3b8")


def _position_rows(positions: List[Dict]) -> str:
    rows = []
    for p in positions:
        if "error" in p:
            rows.append(
                f'<tr><td>{p["symbol"]}</td>'
                f'<td colspan="8" style="color:#f87171">Error: {p["error"]}</td></tr>'
            )
            continue
        pnl_col = _pnl_color(p.get("pnl_pct", 0))
        con_col = _conviction_color(p.get("conviction_level", ""))
        rows.append(f"""
<tr>
  <td><strong>{p['symbol']}</strong></td>
  <td>{p.get('shares', '')}</td>
  <td>${p.get('avg_cost', 0):.2f}</td>
  <td>${p.get('current_price', 0):.2f}</td>
  <td style="color:{pnl_col}">{p.get('pnl_pct', 0):+.2f}%</td>
  <td style="color:{pnl_col}">${p.get('pnl_abs', 0):+,.2f}</td>
  <td>{p.get('conviction_score', 0):.1f}</td>
  <td><span style="color:{con_col}">{p.get('conviction_level', '')}</span></td>
  <td style="font-size:0.75rem;max-width:260px">{p.get('thesis','')}</td>
</tr>""")
    return "".join(rows)


def _candidate_cards(candidates: List[Dict]) -> str:
    cards = []
    label_color = {"High": "#34d399", "Medium": "#60a5fa", "Speculative": "#fbbf24"}
    for c in candidates:
        col = label_color.get(c.get("conviction_label", ""), "#94a3b8")
        cards.append(f"""
<div class="card">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <h3 style="margin:0">{c.get('ticker','')}
      <span style="font-size:0.85rem;color:#94a3b8"> — {c.get('company_name','')}</span>
    </h3>
    <span style="color:{col};font-weight:700">{c.get('conviction_label','')}</span>
  </div>
  <p style="margin:0.6rem 0 0.3rem">{c.get('thesis','')}</p>
  <p style="margin:0;font-size:0.85rem;color:#60a5fa">
    ✦ Macro tailwind: {c.get('macro_tailwind','')}
  </p>
  <p style="margin:0.3rem 0 0;font-size:0.85rem;color:#f87171">
    ⚠ Key risk: {c.get('key_risk','')}
  </p>
  <p style="margin:0.5rem 0 0;font-size:0.85rem">
    Suggested position: <strong>{c.get('suggested_position_pct','')}%</strong>
  </p>
</div>""")
    return "".join(cards)


def _macro_cards(macro_analysis: Dict) -> str:
    sections = [
        ("Commodities", macro_analysis.get("commodities", "")),
        ("Currencies",  macro_analysis.get("currencies", "")),
        ("Bonds",       macro_analysis.get("bonds", "")),
        ("Equities",    macro_analysis.get("equities", "")),
    ]
    cards = []
    for title, body in sections:
        cards.append(f"""
<div class="card">
  <h3 style="margin:0 0 0.5rem">{title}</h3>
  <p style="margin:0;line-height:1.6">{body}</p>
</div>""")
    return "".join(cards)


def _python_fallback(
    report_date: str,
    portfolio_data: Dict,
    macro_analysis: Dict,
    candidates: List[Dict],
) -> str:
    regime = macro_analysis.get("regime_verdict", "")
    total_val = portfolio_data.get("total_market_value", 0)
    total_pnl = portfolio_data.get("total_pnl_abs", 0)
    total_pnl_pct = portfolio_data.get("total_pnl_pct", 0)
    narrative = portfolio_data.get("narrative", "")

    pnl_col = _pnl_color(total_pnl)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily Brief — {report_date}</title>
<style>
  :root {{
    --bg: #0f172a; --surface: #1e293b; --border: rgba(255,255,255,0.08);
    --text: #e2e8f0; --muted: #94a3b8; --accent: #60a5fa;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    padding: 2rem; line-height: 1.5;
  }}
  h1, h2 {{ color: #f1f5f9; }}
  h1 {{ font-size: 1.75rem; }}
  h2 {{ font-size: 1.2rem; margin: 2rem 0 1rem; border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.25rem;
    margin-bottom: 1rem;
    backdrop-filter: blur(8px);
  }}
  .meta {{ color: var(--muted); font-size: 0.85rem; margin-top: 0.25rem; }}
  .stats {{ display: flex; gap: 1.5rem; flex-wrap: wrap; margin: 1rem 0; }}
  .stat {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 0.75rem 1.25rem; }}
  .stat-label {{ font-size: 0.75rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
  .stat-value {{ font-size: 1.4rem; font-weight: 700; margin-top: 0.2rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
  th {{ text-align: left; padding: 0.5rem 0.6rem; color: var(--muted); font-weight: 600;
       font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em;
       border-bottom: 1px solid var(--border); }}
  td {{ padding: 0.5rem 0.6rem; border-bottom: 1px solid var(--border); vertical-align: top; }}
  tr:last-child td {{ border-bottom: none; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }}
  @media (max-width: 700px) {{ .grid2 {{ grid-template-columns: 1fr; }} }}
  .regime-badge {{
    display: inline-block;
    background: #1e3a5f; color: #93c5fd;
    border: 1px solid #2563eb;
    border-radius: 999px; padding: 0.2rem 0.9rem;
    font-size: 0.8rem; font-weight: 600; margin-left: 0.75rem;
  }}
</style>
</head>
<body>

<h1>Daily Portfolio Brief
  <span class="regime-badge">{regime}</span>
</h1>
<p class="meta">Generated {report_date}</p>

<div class="stats">
  <div class="stat">
    <div class="stat-label">Portfolio Value</div>
    <div class="stat-value">${total_val:,.2f}</div>
  </div>
  <div class="stat">
    <div class="stat-label">Total P&amp;L</div>
    <div class="stat-value" style="color:{pnl_col}">{total_pnl:+,.2f} ({total_pnl_pct:+.2f}%)</div>
  </div>
</div>

<h2>Your Portfolio</h2>
<div class="card" style="padding:0.5rem;overflow-x:auto">
<table>
<thead>
<tr>
  <th>Symbol</th><th>Shares</th><th>Avg Cost</th><th>Price</th>
  <th>P&amp;L %</th><th>P&amp;L $</th><th>Conviction</th><th>Level</th><th>Thesis</th>
</tr>
</thead>
<tbody>
{_position_rows(portfolio_data.get('positions', []))}
</tbody>
</table>
</div>

<div class="card">
  <p style="line-height:1.7">{narrative}</p>
</div>

<h2>Macro Environment</h2>
<div class="grid2">
{_macro_cards(macro_analysis)}
</div>

<h2>New Candidates</h2>
{_candidate_cards(candidates)}

</body>
</html>"""


# ── Haiku renderer ───────────────────────────────────────────────────────────

def render_html(
    portfolio_data: Dict,
    macro_analysis: Dict,
    candidates: List[Dict],
) -> str:
    """
    Ask Haiku to assemble the final HTML from structured data.
    Falls back to the Python template on any error.
    """
    report_date = datetime.now().strftime("%A, %d %B %Y  %H:%M")

    # Prepare a compact JSON payload for Haiku
    payload = {
        "report_date": report_date,
        "regime_verdict": macro_analysis.get("regime_verdict", ""),
        "portfolio": {
            "total_market_value": portfolio_data.get("total_market_value", 0),
            "total_pnl_abs":      portfolio_data.get("total_pnl_abs", 0),
            "total_pnl_pct":      portfolio_data.get("total_pnl_pct", 0),
            "narrative":          portfolio_data.get("narrative", ""),
            "positions":          portfolio_data.get("positions", []),
        },
        "macro": {
            "commodities": macro_analysis.get("commodities", ""),
            "currencies":  macro_analysis.get("currencies", ""),
            "bonds":       macro_analysis.get("bonds", ""),
            "equities":    macro_analysis.get("equities", ""),
        },
        "candidates": candidates,
    }

    prompt = f"""Generate a complete, self-contained HTML file for a daily investment brief.

Use a dark Apple Glass aesthetic:
- Background: #0f172a
- Cards: #1e293b with 1px rgba(255,255,255,0.08) borders, 12px border-radius
- Text: #e2e8f0, muted text: #94a3b8, accent: #60a5fa
- Positive P&L in #34d399, negative in #f87171
- Font: system-ui / -apple-system

The HTML must include these sections in order:
1. Header with title "Daily Portfolio Brief", date, and regime verdict badge
2. Portfolio stats bar (total value, total P&L)
3. Holdings table (all positions) with columns: Symbol, Shares, Avg Cost, Current Price, P&L%, P&L$, Conviction Score, Level, Thesis
4. Portfolio narrative paragraph
5. Macro Environment — four cards in a 2-column grid (Commodities, Currencies, Bonds, Equities)
6. New Candidates — five cards, each showing ticker, company name, thesis, macro tailwind, key risk, suggested position %, conviction label

Data (JSON):
{json.dumps(payload, indent=2)}

Return ONLY the complete HTML document, starting with <!DOCTYPE html>. No explanation."""

    try:
        client = anthropic.Anthropic()
        with client.messages.stream(
            model="claude-haiku-4-5",
            max_tokens=8000,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            html = stream.get_final_message().content[0].text.strip()

        # Sanity check — must look like HTML
        if "<!DOCTYPE" in html or "<html" in html:
            return html
    except Exception:
        pass

    # Fall back to the Python template
    return _python_fallback(report_date, portfolio_data, macro_analysis, candidates)
