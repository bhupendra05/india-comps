"""CLI for india-comps."""
from __future__ import annotations
import sys
import click
from .fetch import fetch_company
from .comps import build_comps, DEFAULT_METRICS, METRIC_LABELS
from .report import print_comps, console


@click.group()
def cli():
    """india-comps — comparable company analysis for Indian listed stocks (NSE/BSE)."""


@cli.command("comps")
@click.argument("symbols", nargs=-1, required=True)
@click.option("--metrics", default=None, help="Comma-separated metrics (e.g. pe_ratio,ev_ebitda)")
@click.option("--exchange", default="NSE", type=click.Choice(["NSE", "BSE"]))
def comps_cmd(symbols, metrics, exchange):
    """Build a comparable company analysis table.

    Example: india-comps comps INFY TCS WIPRO HCLTECH
    """
    metric_list = metrics.split(",") if metrics else DEFAULT_METRICS
    multiples_list = []

    for sym in symbols:
        if console:
            console.print(f"[dim]Fetching {sym}...[/]", end=" ")
        try:
            suffix = ".NS" if exchange == "NSE" else ".BO"
            ticker = sym if "." in sym else sym + suffix
            _, _, m = fetch_company(ticker.replace(suffix, ""))
            multiples_list.append(m)
            if console:
                console.print("[green]✓[/]")
        except Exception as e:
            if console:
                console.print(f"[red]✗ {e}[/]")
            else:
                click.echo(f"  ✗ {sym}: {e}", err=True)

    if not multiples_list:
        click.echo("No data fetched.", err=True)
        sys.exit(1)

    comps = build_comps(multiples_list, metric_list)
    print_comps(comps, title=f"Comps — {', '.join(symbols)}")


@cli.command("quote")
@click.argument("symbol")
def quote_cmd(symbol):
    """Show quick financial snapshot for a single company.

    Example: india-comps quote RELIANCE
    """
    try:
        info, fin, mult = fetch_company(symbol)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    if console:
        from rich.panel import Panel
        from rich.table import Table
        from rich import box
        console.print(Panel(
            f"[bold cyan]{info.name}[/]  ({info.symbol})\n"
            f"{info.sector} · {info.industry} · {info.exchange}\n"
            f"Price: ₹{info.current_price:,.2f}  |  Mkt Cap: ₹{info.market_cap_cr:,.0f} Cr"
            if info.current_price and info.market_cap_cr else f"[bold cyan]{info.name}[/]",
            title="Company Snapshot",
        ))
        t = Table(box=box.SIMPLE_HEAVY)
        t.add_column("Metric")
        t.add_column("Value", justify="right")
        pairs = [
            ("Revenue", f"₹{fin.revenue:,.0f} Cr" if fin.revenue else "N/A"),
            ("EBITDA", f"₹{fin.ebitda:,.0f} Cr" if fin.ebitda else "N/A"),
            ("EBITDA Margin", f"{fin.ebitda_margin*100:.1f}%" if fin.ebitda_margin else "N/A"),
            ("PAT", f"₹{fin.pat:,.0f} Cr" if fin.pat else "N/A"),
            ("Net Debt", f"₹{fin.net_debt:,.0f} Cr" if fin.net_debt else "N/A"),
            ("P/E", f"{mult.pe_ratio:.1f}x" if mult.pe_ratio else "N/A"),
            ("EV/EBITDA", f"{mult.ev_ebitda:.1f}x" if mult.ev_ebitda else "N/A"),
            ("ROE", f"{mult.roe*100:.1f}%" if mult.roe else "N/A"),
        ]
        for k, v in pairs:
            t.add_row(k, v)
        console.print(t)


@cli.command("metrics")
def metrics_cmd():
    """List all available metrics."""
    click.echo("\nAvailable metrics:\n")
    for key, label in METRIC_LABELS.items():
        click.echo(f"  {key:<30} {label}")
    click.echo()


def main():
    cli()


if __name__ == "__main__":
    main()
