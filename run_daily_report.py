"""
Entry point for the daily portfolio report.

Usage:
  python run_daily_report.py               # generate + email immediately
  python run_daily_report.py --dry-run     # generate only, open in browser
  python run_daily_report.py --schedule    # block and fire every weekday at 08:00
"""

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, date

from dotenv import load_dotenv

load_dotenv()  # pick up ANTHROPIC_API_KEY from .env if present


def _check_api_key() -> None:
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY environment variable is not set.")
        print("       Export it or add it to a .env file in this directory.")
        sys.exit(1)


def _run_now(dry_run: bool) -> None:
    from agents.daily_report_orchestrator import run
    result = run(dry_run=dry_run)

    if dry_run:
        # Save to temp file and open in browser
        tmp_path = "/tmp/daily_brief_preview.html"
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"[preview] Saved to {tmp_path}")
        try:
            subprocess.Popen(["xdg-open", tmp_path])   # Linux
        except FileNotFoundError:
            try:
                subprocess.Popen(["open", tmp_path])   # macOS
            except FileNotFoundError:
                print(f"[preview] Open manually: {tmp_path}")
    else:
        print(f"[done] Report saved to {result}")


def _schedule_loop() -> None:
    """Block forever, firing the report once per weekday at 08:00 local time."""
    import schedule

    def _job():
        today = datetime.now()
        if today.weekday() >= 5:          # Saturday=5, Sunday=6
            print(f"[scheduler] Weekend — skipping ({today.strftime('%A')})")
            return
        print(f"[scheduler] Firing daily report — {today.strftime('%Y-%m-%d %H:%M')}")
        try:
            _run_now(dry_run=False)
        except Exception as e:
            print(f"[scheduler] Report failed: {e}")

    schedule.every().day.at("08:00").do(_job)
    print("[scheduler] Waiting for 08:00 … (Ctrl-C to stop)")

    while True:
        schedule.run_pending()
        time.sleep(30)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Daily portfolio intelligence report"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate the HTML but skip emailing; open in browser instead",
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Block and run automatically every weekday at 08:00",
    )
    args = parser.parse_args()

    _check_api_key()

    if args.schedule:
        _schedule_loop()
    else:
        _run_now(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
