"""Tests for india-comps — all HTTP mocked."""
import pytest
from unittest.mock import patch, MagicMock
from india_comps.models import IndiaMultiples, IndiaFinancials, CompsTable, IndiaCompanyInfo
from india_comps.comps import build_comps, implied_value, DEFAULT_METRICS
from india_comps.fetch import _ticker, _safe


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_mult(symbol, name, pe=22.0, ev_ebitda=15.0, ev_revenue=3.0,
              pb=4.0, ebitda_margin=0.20, pat_margin=0.12, roe=0.18,
              debt_equity=0.3, mkt_cap=50000.0):
    return IndiaMultiples(
        symbol=symbol, name=name,
        pe_ratio=pe, ev_ebitda=ev_ebitda, ev_revenue=ev_revenue,
        pb_ratio=pb, ebitda_margin=ebitda_margin, pat_margin=pat_margin,
        roe=roe, debt_equity=debt_equity, market_cap_cr=mkt_cap,
        enterprise_value_cr=mkt_cap * 1.1,
    )


def make_comps():
    return build_comps([
        make_mult("INFY", "Infosys", pe=22, ev_ebitda=14, mkt_cap=600000),
        make_mult("TCS", "TCS", pe=26, ev_ebitda=18, mkt_cap=1400000),
        make_mult("WIPRO", "Wipro", pe=19, ev_ebitda=12, mkt_cap=250000),
        make_mult("HCLTECH", "HCL Tech", pe=21, ev_ebitda=13, mkt_cap=350000),
    ])


# ---------------------------------------------------------------------------
# _ticker helper
# ---------------------------------------------------------------------------

class TestTickerHelper:
    def test_adds_ns_suffix(self):
        assert _ticker("INFY") == "INFY.NS"

    def test_uppercase(self):
        assert _ticker("infy") == "INFY.NS"

    def test_preserves_existing_suffix(self):
        assert _ticker("INFY.NS") == "INFY.NS"
        assert _ticker("INFY.BO") == "INFY.BO"

    def test_strips_whitespace(self):
        assert _ticker(" INFY ") == "INFY.NS"


class TestSafeHelper:
    def test_nested_access(self):
        d = {"a": {"b": {"raw": 42}}}
        assert _safe(d, "a", "b") == 42

    def test_missing_key_default(self):
        assert _safe({}, "x", "y") is None

    def test_custom_default(self):
        assert _safe({}, "x", default=0) == 0

    def test_non_dict_returns_default(self):
        assert _safe({"a": "string"}, "a", "b") is None


# ---------------------------------------------------------------------------
# IndiaFinancials model
# ---------------------------------------------------------------------------

class TestIndiaFinancials:
    def test_net_debt(self):
        f = IndiaFinancials("INFY", total_debt=1000, cash=300)
        assert f.net_debt == 700

    def test_net_debt_negative(self):
        f = IndiaFinancials("INFY", total_debt=100, cash=500)
        assert f.net_debt == -400  # net cash

    def test_net_debt_none_when_missing(self):
        f = IndiaFinancials("INFY", total_debt=1000)
        assert f.net_debt is None

    def test_ebitda_margin(self):
        f = IndiaFinancials("INFY", revenue=10000, ebitda=2500)
        assert f.ebitda_margin == pytest.approx(0.25)

    def test_pat_margin(self):
        f = IndiaFinancials("INFY", revenue=10000, pat=1500)
        assert f.pat_margin == pytest.approx(0.15)

    def test_zero_revenue_margin_none(self):
        f = IndiaFinancials("INFY", revenue=0, ebitda=100)
        assert f.ebitda_margin is None


# ---------------------------------------------------------------------------
# IndiaMultiples model
# ---------------------------------------------------------------------------

class TestIndiaMultiples:
    def test_created_with_defaults(self):
        m = IndiaMultiples(symbol="TEST", name="Test Co")
        assert m.pe_ratio is None

    def test_all_fields_set(self):
        m = make_mult("TEST", "Test")
        assert m.pe_ratio == 22.0
        assert m.ev_ebitda == 15.0


# ---------------------------------------------------------------------------
# CompsTable
# ---------------------------------------------------------------------------

class TestCompsTable:
    def test_median_even(self):
        comps = make_comps()
        med = comps.median("pe_ratio")
        assert med == pytest.approx(21.5, abs=0.1)

    def test_median_all_none(self):
        comps = build_comps([IndiaMultiples("X", "X"), IndiaMultiples("Y", "Y")])
        assert comps.median("pe_ratio") is None

    def test_mean(self):
        comps = make_comps()
        mean = comps.mean("pe_ratio")
        assert mean == pytest.approx(22.0, abs=0.5)

    def test_high(self):
        comps = make_comps()
        assert comps.high("pe_ratio") == 26.0

    def test_low(self):
        comps = make_comps()
        assert comps.low("pe_ratio") == 19.0

    def test_empty_returns_none(self):
        comps = CompsTable()
        assert comps.median("pe_ratio") is None

    def test_partial_none_excluded_from_stats(self):
        comps = build_comps([
            make_mult("A", "A", pe=20),
            IndiaMultiples("B", "B"),  # pe is None
            make_mult("C", "C", pe=30),
        ])
        assert comps.median("pe_ratio") == pytest.approx(25.0)


# ---------------------------------------------------------------------------
# build_comps
# ---------------------------------------------------------------------------

class TestBuildComps:
    def test_returns_comps_table(self):
        comps = make_comps()
        assert isinstance(comps, CompsTable)

    def test_companies_count(self):
        comps = make_comps()
        assert len(comps.companies) == 4

    def test_default_metrics(self):
        comps = make_comps()
        assert comps.metrics == DEFAULT_METRICS

    def test_custom_metrics(self):
        comps = build_comps([make_mult("A", "A")], metrics=["pe_ratio", "pb_ratio"])
        assert comps.metrics == ["pe_ratio", "pb_ratio"]


# ---------------------------------------------------------------------------
# implied_value
# ---------------------------------------------------------------------------

class TestImpliedValue:
    def test_ev_ebitda_implied(self):
        comps = make_comps()
        # median EV/EBITDA of [14, 18, 12, 13] = 13.5
        iv = implied_value(None, comps, metric="ev_ebitda", target_ebitda_cr=1000)
        assert iv == pytest.approx(13500, abs=500)

    def test_ev_revenue_implied(self):
        comps = make_comps()
        iv = implied_value(None, comps, metric="ev_revenue", target_revenue_cr=5000)
        assert iv is not None
        assert iv > 0

    def test_pe_implied(self):
        comps = make_comps()
        iv = implied_value(None, comps, metric="pe_ratio", target_pat_cr=200)
        assert iv is not None
        assert iv > 0

    def test_no_target_returns_none(self):
        comps = make_comps()
        iv = implied_value(None, comps, metric="ev_ebitda", target_ebitda_cr=None)
        assert iv is None

    def test_empty_comps_returns_none(self):
        comps = CompsTable()
        iv = implied_value(None, comps, metric="ev_ebitda", target_ebitda_cr=1000)
        assert iv is None


# ---------------------------------------------------------------------------
# fetch_company (mocked)
# ---------------------------------------------------------------------------

class TestFetchCompany:
    def _mock_yf_response(self):
        return {
            "quoteSummary": {
                "result": [{
                    "price": {
                        "longName": "Infosys Limited",
                        "shortName": "INFY",
                        "marketCap": {"raw": 6_000_000_000_000},
                        "regularMarketPrice": {"raw": 1450.0},
                    },
                    "financialData": {
                        "totalRevenue": {"raw": 1_450_000_000_000},
                        "ebitda": {"raw": 362_500_000_000},
                        "ebit": {"raw": 290_000_000_000},
                        "totalDebt": {"raw": 25_000_000_000},
                        "totalCash": {"raw": 280_000_000_000},
                        "returnOnEquity": {"raw": 0.31},
                        "revenueGrowth": {"raw": 0.052},
                    },
                    "defaultKeyStatistics": {
                        "trailingEps": {"raw": 58.5},
                        "priceToBook": {"raw": 7.2},
                        "enterpriseToEbitda": {"raw": 18.5},
                        "enterpriseToRevenue": {"raw": 4.1},
                        "sharesOutstanding": {"raw": 41_000_000_000},
                    },
                    "summaryDetail": {
                        "trailingPE": {"raw": 24.8},
                        "fiftyTwoWeekHigh": {"raw": 1890.0},
                        "fiftyTwoWeekLow": {"raw": 1290.0},
                    },
                    "assetProfile": {
                        "sector": "Technology",
                        "industry": "IT Services",
                    },
                    "incomeStatementHistory": {
                        "incomeStatementHistory": [{"netIncome": {"raw": 245_000_000_000}}]
                    },
                    "balanceSheetHistory": {
                        "balanceSheetStatements": [{
                            "totalAssets": {"raw": 780_000_000_000},
                            "totalStockholderEquity": {"raw": 760_000_000_000},
                            "longTermDebt": {"raw": 15_000_000_000},
                        }]
                    },
                }],
                "error": None,
            }
        }

    @patch("india_comps.fetch.requests.get")
    def test_fetch_returns_tuple(self, mock_get):
        from india_comps.fetch import fetch_company
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value=self._mock_yf_response()),
            raise_for_status=MagicMock(),
        )
        info, fin, mult = fetch_company("INFY")
        assert isinstance(info, IndiaCompanyInfo)
        assert isinstance(fin, IndiaFinancials)
        assert isinstance(mult, IndiaMultiples)

    @patch("india_comps.fetch.requests.get")
    def test_market_cap_in_crores(self, mock_get):
        from india_comps.fetch import fetch_company
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value=self._mock_yf_response()),
            raise_for_status=MagicMock(),
        )
        info, _, _ = fetch_company("INFY")
        assert info.market_cap_cr == pytest.approx(600000, rel=0.01)

    @patch("india_comps.fetch.requests.get")
    def test_revenue_in_crores(self, mock_get):
        from india_comps.fetch import fetch_company
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value=self._mock_yf_response()),
            raise_for_status=MagicMock(),
        )
        _, fin, _ = fetch_company("INFY")
        assert fin.revenue == pytest.approx(145000, rel=0.01)

    @patch("india_comps.fetch.requests.get")
    def test_no_data_raises(self, mock_get):
        from india_comps.fetch import fetch_company
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={"quoteSummary": {"result": None, "error": {"description": "No fundamentals"}}}),
            raise_for_status=MagicMock(),
        )
        with pytest.raises(ValueError):
            fetch_company("INVALID")

    @patch("india_comps.fetch.requests.get")
    def test_sector_extracted(self, mock_get):
        from india_comps.fetch import fetch_company
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value=self._mock_yf_response()),
            raise_for_status=MagicMock(),
        )
        info, _, _ = fetch_company("INFY")
        assert info.sector == "Technology"
