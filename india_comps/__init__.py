"""india-comps — comparable company analysis for Indian listed stocks."""
from .models import IndiaMultiples, CompsTable, IndiaFinancials
from .comps import build_comps, implied_value

__version__ = "1.0.0"
__all__ = ["build_comps", "implied_value", "IndiaMultiples", "CompsTable"]
