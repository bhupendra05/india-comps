"""Comparable company analysis engine."""
from __future__ import annotations
from typing import List, Optional
from .models import IndiaMultiples, CompsTable

DEFAULT_METRICS = [
    "pe_ratio", "ev_ebitda", "ev_revenue", "pb_ratio",
    "ebitda_margin", "pat_margin", "roe", "debt_equity",
    "revenue_growth_yoy",
]

METRIC_LABELS = {
    "pe_ratio": "P/E",
    "ev_ebitda": "EV/EBITDA",
    "ev_revenue": "EV/Revenue",
    "pb_ratio": "P/B",
    "price_to_sales": "P/S",
    "ebitda_margin": "EBITDA Margin",
    "pat_margin": "PAT Margin",
    "roe": "ROE",
    "roce": "ROCE",
    "debt_equity": "D/E",
    "revenue_growth_yoy": "Rev Growth YoY",
    "market_cap_cr": "Mkt Cap (₹ Cr)",
    "enterprise_value_cr": "EV (₹ Cr)",
}

PCT_METRICS = {"ebitda_margin", "pat_margin", "roe", "roce", "revenue_growth_yoy"}


def build_comps(multiples_list: List[IndiaMultiples], metrics: Optional[List[str]] = None) -> CompsTable:
    """Assemble a CompsTable from a list of IndiaMultiples."""
    return CompsTable(
        companies=multiples_list,
        metrics=metrics or DEFAULT_METRICS,
    )


def implied_value(
    target: IndiaMultiples,
    comps: CompsTable,
    metric: str = "ev_ebitda",
    target_ebitda_cr: Optional[float] = None,
    target_revenue_cr: Optional[float] = None,
    target_pat_cr: Optional[float] = None,
) -> Optional[float]:
    """
    Implied EV for a target company using comps median multiple.

    Returns implied Enterprise Value in ₹ Crore.
    """
    median = comps.median(metric)
    if median is None:
        return None

    if metric in ("ev_ebitda", "EV/EBITDA") and target_ebitda_cr:
        return median * target_ebitda_cr
    if metric in ("ev_revenue", "EV/Revenue") and target_revenue_cr:
        return median * target_revenue_cr
    if metric in ("pe_ratio", "P/E") and target_pat_cr:
        return median * target_pat_cr
    return None
