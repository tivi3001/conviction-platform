"""
Daily Report Orchestrator  (no LLM — pure coordination)

Execution order:
  1. [parallel]  portfolio_analyst  +  macro_fetcher
  2. [parallel]  macro_analyst(macro_data)  +  candidate_screener(portfolio_data, macro_data)
     Note: macro_analyst needs macro_data; screener needs both portfolio + macro_data
     so step 2 runs after step 1.
  3. [sequential] html_renderer
  4. [sequential] email_sender + disk save
"""

import concurrent.futures
import os
import sys
from datetime import datetime

# Allow imports from project root when called directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.holdings_reader import read_holdings
from data.macro_fetcher import fetch_macro_data
from agents.portfolio_analyst import analyse_portfolio
from agents.macro_analyst import analyse_macro
from agents.candidate_screener import screen_candidates
from agents.html_renderer import render_html
from email_sender import EmailSender


def run(dry_run: bool = False) -> str:
    """
    Run the full daily report pipeline.

    Args:
        dry_run: If True, skip emailing and return the HTML string instead.

    Returns:
        Path to the saved HTML report (or the HTML string on dry_run).
    """
    print("[orchestrator] Starting daily report …")

    holdings = read_holdings()
    if not holdings:
        raise RuntimeError("holdings.csv is empty — add at least one position.")

    # ── Step 1: portfolio scoring + macro data fetch (parallel) ──────────────
    print("[orchestrator] Step 1 — scoring portfolio & fetching macro data …")

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        portfolio_future = ex.submit(analyse_portfolio, holdings)
        macro_data_future = ex.submit(fetch_macro_data)

        portfolio_data = portfolio_future.result()
        macro_data = macro_data_future.result()

    print(f"[orchestrator] Portfolio scored ({len(portfolio_data['positions'])} positions). "
          f"Macro data fetched.")

    # ── Step 2: macro narrative + candidate screening (parallel) ─────────────
    print("[orchestrator] Step 2 — macro analysis (Opus) + candidate screening (Sonnet) …")

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        macro_future = ex.submit(analyse_macro, macro_data)
        # Pass portfolio_data + macro_data (raw) to screener — it only needs the
        # portfolio positions and the macro narrative is built inside screener from macro_data.
        # We pass macro_data directly so screener can reference it before Opus finishes.
        screener_future = ex.submit(
            _screener_with_raw_macro, portfolio_data, macro_data
        )

        macro_analysis = macro_future.result()
        candidates = screener_future.result()

    print(f"[orchestrator] Macro analysis done. {len(candidates)} candidates identified.")

    # ── Step 3: render HTML ───────────────────────────────────────────────────
    print("[orchestrator] Step 3 — rendering HTML (Haiku) …")
    html = render_html(portfolio_data, macro_analysis, candidates)

    # ── Step 4: save to disk ──────────────────────────────────────────────────
    report_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports"
    )
    os.makedirs(report_dir, exist_ok=True)
    filename = datetime.now().strftime("%Y-%m-%d") + ".html"
    report_path = os.path.join(report_dir, filename)

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[orchestrator] Report saved → {report_path}")

    if dry_run:
        print("[orchestrator] Dry-run mode — skipping email.")
        return html

    # ── Step 5: email ─────────────────────────────────────────────────────────
    print("[orchestrator] Step 5 — sending email …")
    sender = EmailSender()
    subject = f"Daily Brief — {datetime.now().strftime('%d %b %Y')}"
    sent = sender.send_digest(subject, html)
    if sent:
        print("[orchestrator] Email sent.")
    else:
        print("[orchestrator] Email send failed — report still saved to disk.")

    return report_path


def _screener_with_raw_macro(portfolio_data: dict, macro_data: dict) -> list:
    """
    Wrapper that builds a minimal macro_analysis dict from raw macro_data
    so the candidate screener can run in parallel with the Opus macro analyst.
    The screener receives the same raw data summary; it does not need the
    full Opus narrative — Sonnet generates its own view from the numbers.
    """
    from data.macro_fetcher import macro_summary_lines

    # Build a lightweight macro context for the screener
    raw_summary = macro_summary_lines(macro_data)
    pseudo_macro = {
        "regime_verdict": "See raw data below",
        "commodities": raw_summary,
        "currencies":  "",
        "bonds":       "",
        "equities":    "",
    }
    return screen_candidates(portfolio_data, pseudo_macro)
