"""
Data fetcher for Indian listed companies.

Uses Yahoo Finance API with .NS (NSE) and .BO (BSE) suffixes.
No API key required. Covers 5,000+ Indian listed companies.
"""
from __future__ import annotations
import requests
from typing import Optional, Tuple
from .models import IndiaCompanyInfo, IndiaFinancials, IndiaMultiples

_YF_BASE = "https://query1.finance.yahoo.com/v10/finance/quoteSummary"
_HEADERS = {
    "User-Agent": "india-comps/1.0 open-source@github.com",
    "Accept": "application/json",
}
_MODULES = (
    "price,financialData,defaultKeyStatistics,"
    "incomeStatementHistory,balanceSheetHistory,"
    "summaryDetail,assetProfile"
)

_CRORE = 1e7  # 1 Crore = 10 million


def _ticker(symbol: str) -> str:
    """Append .NS for NSE if no suffix given."""
    sym = symbol.upper().strip()
    if "." not in sym:
        return f"{sym}.NS"
    return sym


def _safe(d: dict, *keys, default=None):
    """Safe nested dict access."""
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k, default)
        if cur is None:
            return default
    if isinstance(cur, dict) and "raw" in cur:
        return cur["raw"]
    return cur


def fetch_company(
    symbol: str,
    session: Optional[requests.Session] = None,
) -> Tuple[IndiaCompanyInfo, IndiaFinancials, IndiaMultiples]:
    """
    Fetch company info, financials, and valuation multiples.

    Parameters
    ----------
    symbol : NSE symbol (e.g. "INFY", "RELIANCE") or with suffix ("INFY.NS")

    Returns
    -------
    (IndiaCompanyInfo, IndiaFinancials, IndiaMultiples)
    """
    ticker = _ticker(symbol)
    url = f"{_YF_BASE}/{ticker}?modules={_MODULES}"
    getter = session or requests
    resp = getter.get(url, headers=_HEADERS, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    result = data.get("quoteSummary", {}).get("result") or []
    if not result:
        error = data.get("quoteSummary", {}).get("error", {})
        raise ValueError(f"No data for '{symbol}': {error}")
    q = result[0]

    price_data = q.get("price", {})
    fin_data = q.get("financialData", {})
    key_stats = q.get("defaultKeyStatistics", {})
    summary = q.get("summaryDetail", {})
    profile = q.get("assetProfile", {})
    income_hist = (q.get("incomeStatementHistory", {}).get("incomeStatementHistory") or [{}])[0]
    balance_hist = (q.get("balanceSheetHistory", {}).get("balanceSheetStatements") or [{}])[0]

    name = _safe(price_data, "longName") or _safe(price_data, "shortName") or symbol
    market_cap = _safe(price_data, "marketCap")
    market_cap_cr = market_cap / _CRORE if market_cap else None
    shares = _safe(key_stats, "sharesOutstanding")
    shares_cr = shares / _CRORE if shares else None
    current_price = _safe(price_data, "regularMarketPrice")

    info = IndiaCompanyInfo(
        symbol=symbol.upper(),
        name=name,
        sector=_safe(profile, "sector") or "",
        industry=_safe(profile, "industry") or "",
        exchange="NSE" if ".NS" in ticker else "BSE",
        market_cap_cr=market_cap_cr,
        current_price=current_price,
        week_52_high=_safe(summary, "fiftyTwoWeekHigh"),
        week_52_low=_safe(summary, "fiftyTwoWeekLow"),
        shares_outstanding=shares_cr,
    )

    # Financials (convert to Crores)
    def to_cr(v):
        return v / _CRORE if v else None

    revenue = _safe(fin_data, "totalRevenue") or _safe(income_hist, "totalRevenue")
    ebitda = _safe(fin_data, "ebitda")
    ebit = _safe(fin_data, "ebit")
    pat = _safe(income_hist, "netIncome") or _safe(fin_data, "netIncomeToCommon")
    total_debt = _safe(fin_data, "totalDebt") or _safe(balance_hist, "longTermDebt")
    cash = _safe(fin_data, "totalCash") or _safe(balance_hist, "cash")
    total_assets = _safe(balance_hist, "totalAssets")
    book_value = _safe(balance_hist, "totalStockholderEquity")

    financials = IndiaFinancials(
        symbol=symbol.upper(),
        revenue=to_cr(revenue),
        ebitda=to_cr(ebitda),
        ebit=to_cr(ebit),
        pat=to_cr(pat),
        total_debt=to_cr(total_debt),
        cash=to_cr(cash),
        total_assets=to_cr(total_assets),
        book_value=to_cr(book_value),
    )

    # Enterprise Value = Market Cap + Net Debt
    ev = None
    if market_cap_cr is not None and financials.net_debt is not None:
        ev = market_cap_cr + financials.net_debt

    def _ratio(num, den):
        if num is not None and den and den != 0:
            return round(num / den, 2)
        return None

    multiples = IndiaMultiples(
        symbol=symbol.upper(),
        name=name,
        market_cap_cr=market_cap_cr,
        enterprise_value_cr=ev,
        pe_ratio=_safe(summary, "trailingPE") or _safe(key_stats, "trailingPE"),
        pb_ratio=_safe(key_stats, "priceToBook"),
        ev_ebitda=_safe(key_stats, "enterpriseToEbitda"),
        ev_revenue=_safe(key_stats, "enterpriseToRevenue"),
        price_to_sales=_safe(summary, "priceToSalesTrailing12Months"),
        eps=_safe(key_stats, "trailingEps"),
        ebitda_margin=financials.ebitda_margin,
        pat_margin=financials.pat_margin,
        roe=_safe(fin_data, "returnOnEquity"),
        roce=None,
        revenue_growth_yoy=_safe(fin_data, "revenueGrowth"),
        debt_equity=_ratio(to_cr(total_debt), to_cr(book_value)),
    )
    if ev and financials.ebitda and financials.ebitda > 0:
        multiples.ev_ebitda = multiples.ev_ebitda or _ratio(ev, financials.ebitda)

    return info, financials, multiples
