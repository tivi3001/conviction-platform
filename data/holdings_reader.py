"""Reads the user's portfolio from holdings.csv."""

import csv
import os
from dataclasses import dataclass
from datetime import datetime
from typing import List


@dataclass
class Holding:
    symbol: str
    shares: float
    avg_cost: float
    date_added: datetime


def read_holdings(csv_path: str = None) -> List[Holding]:
    """
    Parse holdings.csv and return a list of Holding objects.

    Expected columns: symbol, shares, avg_cost, date_added
    date_added format: YYYY-MM-DD
    """
    if csv_path is None:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        csv_path = os.path.join(base, "holdings.csv")

    holdings: List[Holding] = []

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            symbol = row["symbol"].strip().upper()
            if not symbol:
                continue
            holdings.append(
                Holding(
                    symbol=symbol,
                    shares=float(row["shares"]),
                    avg_cost=float(row["avg_cost"]),
                    date_added=datetime.strptime(row["date_added"].strip(), "%Y-%m-%d"),
                )
            )

    return holdings
