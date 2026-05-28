"""Rich terminal report for india-comps."""
from __future__ import annotations
from typing import List, Optional
from .models import CompsTable, IndiaMultiples
from .comps import METRIC_LABELS, PCT_METRICS

try:
    from rich.console import Console
    from rich.table import Table
    from rich import box
    _RICH = True
except ImportError:
    _RICH = False

console = Console() if _RICH else None


def _fmt(v, metric: str) -> str:
    if v is None:
        return "—"
    if metric in PCT_METRICS:
        return f"{v * 100:.1f}%"
    if metric in ("market_cap_cr", "enterprise_value_cr"):
        if abs(v) >= 100000:
            return f"₹{v/100000:.1f}L Cr"
        return f"₹{v:,.0f} Cr"
    return f"{v:.1f}x" if "ratio" in metric or metric in ("ev_ebitda", "ev_revenue", "pb_ratio") else f"{v:.2f}"


def print_comps(comps: CompsTable, title: str = "Comparable Company Analysis") -> None:
    metrics = comps.metrics or []
    if not _RICH:
        _plain(comps, metrics)
        return

    t = Table(title=title, box=box.SIMPLE_HEAVY, show_lines=True)
    t.add_column("Company", style="bold", min_width=20)
    t.add_column("Mkt Cap (₹ Cr)", justify="right")
    for m in metrics:
        t.add_column(METRIC_LABELS.get(m, m), justify="right")

    for c in comps.companies:
        row = [
            c.name[:28],
            _fmt(c.market_cap_cr, "market_cap_cr"),
        ]
        for m in metrics:
            row.append(_fmt(getattr(c, m, None), m))
        t.add_row(*row)

    # Stats rows
    t.add_section()
    for label, fn in [("Median", comps.median), ("Mean", comps.mean),
                       ("High", comps.high), ("Low", comps.low)]:
        row = [f"[dim]{label}[/]", ""]
        for m in metrics:
            row.append(f"[dim]{_fmt(fn(m), m)}[/]")
        t.add_row(*row)

    console.print(t)


def _plain(comps: CompsTable, metrics: list) -> None:
    header = f"{'Company':<25}" + "".join(f"{METRIC_LABELS.get(m, m):>12}" for m in metrics)
    print(header)
    print("-" * len(header))
    for c in comps.companies:
        row = f"{c.name[:24]:<25}"
        for m in metrics:
            row += f"{_fmt(getattr(c, m, None), m):>12}"
        print(row)
