"""Data structures for Indian company financials and comps."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class IndiaCompanyInfo:
    symbol: str
    name: str
    sector: str = ""
    industry: str = ""
    exchange: str = "NSE"    # NSE or BSE
    isin: str = ""
    market_cap_cr: Optional[float] = None      # Market Cap in Crores
    current_price: Optional[float] = None
    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    shares_outstanding: Optional[float] = None  # in Crores


@dataclass
class IndiaFinancials:
    """LTM (Last Twelve Months) or annual financial metrics — all in ₹ Crore."""
    symbol: str
    period: str = "LTM"

    revenue: Optional[float] = None
    ebitda: Optional[float] = None
    ebit: Optional[float] = None
    pat: Optional[float] = None          # Profit After Tax
    total_debt: Optional[float] = None
    cash: Optional[float] = None
    total_assets: Optional[float] = None
    book_value: Optional[float] = None   # Net Worth / Equity

    @property
    def net_debt(self) -> Optional[float]:
        if self.total_debt is not None and self.cash is not None:
            return self.total_debt - self.cash
        return None

    @property
    def ebitda_margin(self) -> Optional[float]:
        if self.ebitda and self.revenue:
            return self.ebitda / self.revenue
        return None

    @property
    def pat_margin(self) -> Optional[float]:
        if self.pat and self.revenue:
            return self.pat / self.revenue
        return None


@dataclass
class IndiaMultiples:
    """Valuation multiples — standard IB comps metrics."""
    symbol: str
    name: str

    market_cap_cr: Optional[float] = None
    enterprise_value_cr: Optional[float] = None

    # Multiples
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ev_ebitda: Optional[float] = None
    ev_revenue: Optional[float] = None
    ev_ebit: Optional[float] = None
    price_to_sales: Optional[float] = None

    # Per share
    eps: Optional[float] = None
    book_value_per_share: Optional[float] = None

    # Profitability
    ebitda_margin: Optional[float] = None
    pat_margin: Optional[float] = None
    roe: Optional[float] = None          # Return on Equity
    roce: Optional[float] = None         # Return on Capital Employed

    # Growth
    revenue_growth_yoy: Optional[float] = None
    pat_growth_yoy: Optional[float] = None

    # Leverage
    debt_equity: Optional[float] = None


@dataclass
class CompsTable:
    companies: List[IndiaMultiples] = field(default_factory=list)
    metrics: List[str] = field(default_factory=list)

    def median(self, metric: str) -> Optional[float]:
        vals = sorted([
            getattr(c, metric) for c in self.companies
            if getattr(c, metric) is not None
        ])
        if not vals:
            return None
        mid = len(vals) // 2
        if len(vals) % 2 == 0:
            return (vals[mid - 1] + vals[mid]) / 2
        return vals[mid]

    def mean(self, metric: str) -> Optional[float]:
        vals = [getattr(c, metric) for c in self.companies if getattr(c, metric) is not None]
        return sum(vals) / len(vals) if vals else None

    def high(self, metric: str) -> Optional[float]:
        vals = [getattr(c, metric) for c in self.companies if getattr(c, metric) is not None]
        return max(vals) if vals else None

    def low(self, metric: str) -> Optional[float]:
        vals = [getattr(c, metric) for c in self.companies if getattr(c, metric) is not None]
        return min(vals) if vals else None
