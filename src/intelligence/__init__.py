"""Market Intelligence package."""
from .market import MarketIntelligence
from .negotiation import SalaryNegotiator
from .trends import SkillTrends

__all__ = ["MarketIntelligence", "SalaryNegotiator", "SkillTrends"]
